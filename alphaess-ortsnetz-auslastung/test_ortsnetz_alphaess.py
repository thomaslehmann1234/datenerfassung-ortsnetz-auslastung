"""Offline-Tests mit synthetischen Registern; keine Messdaten einer realen Anlage."""

import contextlib
import importlib.util
import io
import json
import os
import pathlib
import socket
import struct
import sys
import threading
import unittest
import urllib.error
from dataclasses import replace
from unittest.mock import patch


SPEC = importlib.util.spec_from_file_location(
    "ortsnetz_alphaess", pathlib.Path(__file__).with_name("ortsnetz_alphaess.py"))
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


def example_registers():
    return {
        0x0014: 245, 0x0015: 232, 0x0016: 230,
        0x001A: 5001, 0x0021: 0xFFFF, 0x0022: 0xFB50,  # -1200 W
        0x0100: 5120, 0x0101: 0, 0x0102: 625,
    }


class FakeMeter:
    def __init__(self, registers):
        self.registers = registers
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def read(self, address, count):
        self.calls.append((address, count))
        try:
            return tuple(self.registers[address + i] for i in range(count))
        except KeyError:
            raise MODULE.ModbusException("Modbus-Fehler 2")


class PayloadTests(unittest.TestCase):
    def setUp(self):
        self.config = MODULE.Config("192.0.2.10", 52.52, 13.40)
        self.registers = example_registers()

    def payload(self, **settings):
        self.meter = FakeMeter(self.registers)
        with patch.object(MODULE, "ModbusClient", return_value=self.meter):
            return MODULE.collect_payload(replace(self.config, **settings))

    def test_grid_voltages_and_frequency(self):
        payload = self.payload()
        self.assertEqual([payload[f"l{i}_v"] for i in (1, 2, 3)], [245, 232, 230])
        self.assertEqual(payload["grid_frequency_hz"], 50.01)
        self.assertEqual(self.meter.calls, [(0x0014, 3), (0x001A, 1)])
        for field in ("grid_power_w", "battery_soc_percent", "smartmeter_model"):
            self.assertNotIn(field, payload)
        self.assertRegex(payload["observed_at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

    def test_b3_scale_is_explicit(self):
        self.registers.update({0x0014: 2454, 0x0015: 2322, 0x0016: 2301})
        with self.assertRaisesRegex(MODULE.MeasurementError, "VOLTAGE_SCALE"):
            self.payload()
        payload = self.payload(voltage_scale=0.1)
        self.assertEqual([payload[f"l{i}_v"] for i in (1, 2, 3)], [245.4, 232.2, 230.1])

    def test_single_phase_can_be_l2(self):
        del self.registers[0x0014], self.registers[0x0016]
        payload = self.payload(phases=(2,))
        self.assertEqual([payload[f"l{i}_v"] for i in (1, 2, 3)], [-1, 232, -1])
        self.assertEqual(self.meter.calls[0], (0x0015, 1))

    def test_two_phases(self):
        self.registers[0x0015] = 0
        payload = self.payload(phases=(1, 3))
        self.assertEqual([payload[f"l{i}_v"] for i in (1, 2, 3)], [245, -1, 230])

    def test_invalid_configured_phase_aborts(self):
        for raw in (0, 0xFFFF, 149, 301, 2300):
            with self.subTest(raw=raw):
                self.registers[0x0015] = raw
                with self.assertRaisesRegex(MODULE.MeasurementError, "L2"):
                    self.payload()

    def test_missing_required_register_aborts(self):
        del self.registers[0x0016]
        with self.assertRaises(MODULE.MeasurementError):
            self.payload()

    def test_missing_or_invalid_frequency_is_omitted(self):
        for raw in (0, 0xFFFF, 4499, 5501, None):
            with self.subTest(raw=raw):
                if raw is None:
                    del self.registers[0x001A]
                else:
                    self.registers[0x001A] = raw
                with contextlib.redirect_stderr(io.StringIO()):
                    self.assertNotIn("grid_frequency_hz", self.payload())

    def test_disabled_frequency_is_not_queried(self):
        self.assertNotIn("grid_frequency_hz", self.payload(send_frequency=False))
        self.assertEqual(self.meter.calls, [(0x0014, 3)])

    def test_signed_total_grid_power_including_zero_and_minus_one(self):
        for value in (-1200, -1, 0, 1200):
            with self.subTest(value=value):
                raw = value & 0xFFFFFFFF
                self.registers[0x0021], self.registers[0x0022] = raw >> 16, raw & 0xFFFF
                self.assertEqual(self.payload(send_grid_power=True)["grid_power_w"], value)
        self.assertEqual(self.payload(send_grid_power=True, grid_power_sign=-1)["grid_power_w"], -1200)

    def test_power_sentinels_are_omitted(self):
        for raw in (0x80000000, 0x7FFFFFFF):
            self.registers[0x0021], self.registers[0x0022] = raw >> 16, raw & 0xFFFF
            self.assertNotIn("grid_power_w", self.payload(send_grid_power=True))

    def test_soc_zero_and_full(self):
        for raw, expected in ((0, 0), (625, 62.5), (1000, 100)):
            self.registers[0x0102] = raw
            self.assertEqual(self.payload(send_soc=True)["battery_soc_percent"], expected)

    def test_absent_battery_or_invalid_soc_is_omitted(self):
        for voltage, soc in ((0, 0), (0xFFFF, 625), (5120, 1001), (5120, 0xFFFF)):
            self.registers[0x0100], self.registers[0x0102] = voltage, soc
            self.assertNotIn("battery_soc_percent", self.payload(send_soc=True))

    def test_unsupported_optional_registers_preserve_voltage_upload(self):
        self.registers = {0x0014: 245, 0x0015: 232, 0x0016: 230}
        with contextlib.redirect_stderr(io.StringIO()):
            payload = self.payload(send_soc=True, send_grid_power=True)
        self.assertEqual(set(payload), {"observed_at", "latitude", "longitude", "l1_v",
                                        "l2_v", "l3_v", "integration_version"})

    def test_static_metadata_and_no_device_identifiers(self):
        payload = self.payload(plant_capacity_kwp=9.8, battery_capacity_kwh=0,
                               smartmeter_model="Beispiel Netzzähler")
        self.assertEqual(payload["plant_capacity_kwp"], 9.8)
        self.assertEqual(payload["battery_capacity"], 0)
        self.assertEqual(payload["smartmeter_model"], "Beispiel Netzzähler")
        self.assertNotIn(self.config.host, json.dumps(payload))
        self.assertEqual(set(payload), {"observed_at", "latitude", "longitude", "l1_v",
                                        "l2_v", "l3_v", "integration_version", "grid_frequency_hz",
                                        "plant_capacity_kwp", "battery_capacity", "smartmeter_model"})


class ConfigTests(unittest.TestCase):
    def config(self, **settings):
        environment = {"ALPHAESS_HOST": "192.0.2.10", "LATITUDE": "52.52", "LONGITUDE": "13.40"}
        environment.update(settings)
        with patch.dict(os.environ, environment, clear=True):
            return MODULE.load_config()

    def test_required_settings(self):
        for name in ("ALPHAESS_HOST", "LATITUDE", "LONGITUDE"):
            with self.subTest(name=name), self.assertRaisesRegex(MODULE.MeasurementError, name):
                self.config(**{name: ""})

    def test_numeric_ranges_and_finite_json(self):
        for name, value in (("LATITUDE", "nan"), ("LONGITUDE", "inf"), ("LATITUDE", "91"),
                            ("LONGITUDE", "-181"), ("ALPHAESS_PORT", "0"),
                            ("ALPHAESS_UNIT_ID", "256"), ("ALPHAESS_VOLTAGE_SCALE", "0.01"),
                            ("PLANT_CAPACITY_KWP", "0"), ("PLANT_CAPACITY_KWP", "1001"),
                            ("BATTERY_CAPACITY_KWH", "151"), ("BATTERY_CAPACITY_KWH", "nan"),
                            ("BATTERY_CAPACITY_KWH", "-1"), ("ALPHAESS_GRID_POWER_SIGN", "0"),
                            ("ALPHAESS_SEND_SOC", "maybe"), ("SMARTMETER_MODEL", "X" * 121)):
            with self.subTest(name=name, value=value), self.assertRaises(MODULE.MeasurementError):
                self.config(**{name: value})

    def test_valid_overrides_and_boundaries(self):
        config = self.config(ALPHAESS_PORT="1502", ALPHAESS_UNIT_ID="1", ALPHAESS_PHASES="2",
                             ALPHAESS_VOLTAGE_SCALE="0.1", ALPHAESS_SEND_GRID_POWER="true",
                             ALPHAESS_SEND_SOC="1", ALPHAESS_SEND_FREQUENCY="false",
                             BATTERY_CAPACITY_KWH="150", PLANT_CAPACITY_KWP="1000")
        self.assertEqual((config.port, config.unit_id, config.phases, config.voltage_scale),
                         (1502, 1, (2,), 0.1))
        self.assertTrue(config.send_soc and config.send_grid_power)
        self.assertFalse(config.send_frequency)
        self.assertEqual(self.config(BATTERY_CAPACITY_KWH="0").battery_capacity_kwh, 0)

    def test_phase_list_rejects_duplicates_or_invalid_phases(self):
        for phases in ("1,1", "0", "4", "1,,3", "L1"):
            with self.subTest(phases=phases), self.assertRaises(MODULE.MeasurementError):
                self.config(ALPHAESS_PHASES=phases)


class WireTests(unittest.TestCase):
    def server(self, build_reply):
        server = socket.socket()
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        server.settimeout(2)
        self.addCleanup(server.close)
        self.requests = []
        self.server_errors = []

        def serve():
            try:
                connection, _ = server.accept()
                with connection:
                    connection.settimeout(2)
                    while True:
                        request = b""
                        while len(request) < 12:
                            part = connection.recv(12 - len(request))
                            if not part:
                                return
                            request += part
                        fields = struct.unpack(">HHHBBHH", request)
                        self.requests.append(fields)
                        reply = build_reply(fields)
                        # Kleine Fragmente prüfen die Behandlung von TCP-Teilantworten.
                        for offset in range(0, len(reply), 2):
                            connection.sendall(reply[offset:offset + 2])
            except (OSError, AssertionError) as error:
                self.server_errors.append(error)

        thread = threading.Thread(target=serve, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        return server.getsockname()[1]

    @staticmethod
    def normal_reply(fields):
        transaction, _, _, unit, function, address, count = fields
        if function != 3:
            raise AssertionError("Es sind ausschließlich Lesezugriffe erlaubt.")
        data = struct.pack(f">{count}H", *(example_registers()[address + i] for i in range(count)))
        return struct.pack(">HHHBBB", transaction, 0, 3 + len(data), unit, 3, len(data)) + data

    def test_payload_through_real_tcp_client_uses_only_fc03(self):
        port = self.server(self.normal_reply)
        payload = MODULE.collect_payload(MODULE.Config("127.0.0.1", 52.52, 13.40,
                                                       port=port, send_grid_power=True, send_soc=True))
        self.assertEqual(payload["l2_v"], 232)
        self.assertEqual(payload["grid_power_w"], -1200)
        self.assertEqual(payload["battery_soc_percent"], 62.5)
        self.assertEqual([(f[3], f[4], f[5], f[6]) for f in self.requests],
                         [(85, 3, 0x0014, 3), (85, 3, 0x001A, 1),
                          (85, 3, 0x0021, 2), (85, 3, 0x0100, 3)])
        self.assertFalse(self.server_errors)

    def test_exception_response(self):
        port = self.server(lambda f: struct.pack(">HHHBBB", f[0], 0, 3, f[3], 0x83, 2))
        with MODULE.ModbusClient("127.0.0.1", port, 85) as client:
            with self.assertRaisesRegex(MODULE.ModbusException, "Fehler 2"):
                client.read(0x0014, 3)

    def test_invalid_headers_are_rejected(self):
        for index, value in ((0, 999), (1, 1), (2, 0), (2, 65535), (3, 1)):
            with self.subTest(index=index, value=value):
                def reply(fields):
                    header = [fields[0], 0, 3, fields[3]]
                    header[index] = value
                    return struct.pack(">HHHB", *header)
                port = self.server(reply)
                with MODULE.ModbusClient("127.0.0.1", port, 85) as client:
                    with self.assertRaisesRegex(MODULE.MeasurementError, "Antwortkopf"):
                        client.read(0x0014, 3)

    def test_wrong_function_or_register_count_is_rejected(self):
        for function, count in ((4, 6), (3, 4)):
            with self.subTest(function=function, count=count):
                port = self.server(lambda f: struct.pack(">HHHBBB", f[0], 0, 3 + count,
                                                        f[3], function, count) + b"\x00" * count)
                with MODULE.ModbusClient("127.0.0.1", port, 85) as client:
                    with self.assertRaises(MODULE.MeasurementError):
                        client.read(0x0014, 3)


class UploadTests(unittest.TestCase):
    def test_dry_run_never_uploads(self):
        with patch.object(MODULE, "load_config"), patch.object(MODULE, "collect_payload", return_value={}), \
                patch.object(MODULE.urllib.request, "urlopen") as upload, \
                patch.object(sys, "argv", ["script", "--dry-run"]), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(MODULE.main(), 0)
            upload.assert_not_called()

    def test_send_delay_after_measuring_and_not_on_dry_run(self):
        for arguments, expected in (([], ["measure", 20, "send"]), (["--dry-run"], ["measure"])):
            steps = []
            with self.subTest(arguments=arguments), patch.object(
                    MODULE, "load_config", return_value=MODULE.Config("test", 52.52, 13.4)), \
                    patch.object(MODULE, "collect_payload", side_effect=lambda config: steps.append("measure")), \
                    patch.object(MODULE, "send_payload", side_effect=lambda payload: steps.append("send")), \
                    patch.object(MODULE.zlib, "crc32", return_value=20), \
                    patch.object(MODULE.time, "sleep", side_effect=steps.append), \
                    patch.object(sys, "argv", ["script"] + arguments), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(MODULE.main(), 0)
                self.assertEqual(steps, expected)

    def test_failed_measurement_never_uploads(self):
        with patch.object(MODULE, "load_config"), \
                patch.object(MODULE, "collect_payload", side_effect=MODULE.MeasurementError("L2 fehlt")), \
                patch.object(MODULE.urllib.request, "urlopen") as upload, \
                patch.object(sys, "argv", ["script"]), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(MODULE.main(), 1)
            upload.assert_not_called()

    def test_http_202_and_request_json(self):
        payload = {"observed_at": "2026-11-29T10:00:00Z", "l1_v": 230, "l2_v": -1, "l3_v": -1}
        with patch.object(MODULE.urllib.request, "urlopen") as upload, contextlib.redirect_stdout(io.StringIO()):
            upload.return_value.__enter__.return_value.status = 202
            upload.return_value.__enter__.return_value.read.return_value = b'{"accepted":true}'
            MODULE.send_payload(payload)
        request = upload.call_args.args[0]
        self.assertEqual(request.full_url, "https://www.ortsnetz-auslastung.de/v1/measurements")
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(json.loads(request.data), payload)

    def test_http_errors_are_not_retried(self):
        for status in (403, 422, 500):
            with self.subTest(status=status):
                error = urllib.error.HTTPError(MODULE.API_URL, status, "test", {}, io.BytesIO(b"abgelehnt"))
                with patch.object(MODULE.urllib.request, "urlopen", side_effect=error) as upload:
                    with self.assertRaisesRegex(MODULE.MeasurementError, f"HTTP {status}"):
                        MODULE.send_payload({})
                    self.assertEqual(upload.call_count, 1)


if __name__ == "__main__":
    unittest.main()
