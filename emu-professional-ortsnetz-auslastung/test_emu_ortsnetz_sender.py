import contextlib
import io
import json
import struct
import sys
import types
import unittest
from unittest.mock import Mock, call, patch


pymodbus = types.ModuleType("pymodbus")
pymodbus_client = types.ModuleType("pymodbus.client")
pymodbus_exceptions = types.ModuleType("pymodbus.exceptions")
pymodbus_client.ModbusTcpClient = types.SimpleNamespace(DATATYPE=types.SimpleNamespace(INT16=16, INT32=32))
pymodbus_exceptions.ModbusException = type("ModbusException", (Exception,), {})
with patch.dict(sys.modules, {
    "pymodbus": pymodbus,
    "pymodbus.client": pymodbus_client,
    "pymodbus.exceptions": pymodbus_exceptions,
}):
    import emu_ortsnetz_sender as sender


REGISTER = {
    4567: [2301], 4568: [2299], 4569: [2310],
    4591: [0, 1000], 4593: [0, 2000], 4595: [0, 3000],
    4527: [0xFFFF, 0xFE0C], 4626: [499],
}
MESSWERTE = ({1: 230.1, 2: 229.9, 3: 231.0}, {1: 1.0, 2: 2.0, 3: 3.0}, -500, 49.9)


def modbus_client(register):
    def lesen(adresse, *, count, device_id):
        assert device_id == 1
        werte = register[adresse]
        assert len(werte) == count
        return Mock(registers=werte, **{"isError.return_value": False})

    def dekodieren(werte, datatype, *, word_order):
        assert word_order == "big"
        daten = struct.pack(f">{len(werte)}H", *werte)
        return struct.unpack({16: ">h", 32: ">i"}[datatype], daten)[0]

    return Mock(**{
        "connect.return_value": True,
        "read_holding_registers.side_effect": lesen,
        "convert_from_registers.side_effect": dekodieren,
    })


class EmuSenderTests(unittest.TestCase):
    def setUp(self):
        konfiguration = patch.multiple(
            sender, EMU_HOST="192.0.2.10", LATITUDE=0, LONGITUDE=-180, PLANT_CAPACITY_KWP=None
        )
        konfiguration.start()
        self.addCleanup(konfiguration.stop)

    def test_ungueltiger_standort_verhindert_abfrage_und_upload(self):
        for latitude, longitude, feld in (
            (None, 13.4, "LATITUDE"), (52.52, None, "LONGITUDE"), ("52.52", 13.4, "LATITUDE"),
            (True, 13.4, "LATITUDE"), (91, 13.4, "LATITUDE"), (52.52, -181, "LONGITUDE"),
            (float("nan"), 13.4, "LATITUDE"), (52.52, float("inf"), "LONGITUDE"),
        ):
            with self.subTest(latitude=latitude, longitude=longitude), patch.multiple(
                sender, LATITUDE=latitude, LONGITUDE=longitude
            ), patch.object(sys, "argv", ["emu_ortsnetz_sender.py"]), patch.object(
                sender, "messung_lesen"
            ) as lesen, patch.object(sender, "senden") as senden:
                with self.assertRaisesRegex(SystemExit, feld):
                    sender.main()
                lesen.assert_not_called()
                senden.assert_not_called()

    def test_pv_leistung_wird_nur_im_erlaubten_bereich_mitgesendet(self):
        for wert in (None, 0, -0.5, 1000.1, float("nan"), float("inf"), "10", True, 0.6, 1000):
            with self.subTest(wert=wert), patch.object(
                sender, "PLANT_CAPACITY_KWP", wert
            ), patch.object(sender, "messung_lesen", return_value=MESSWERTE), patch.object(sender, "log"):
                payload = sender.payload_erstellen()
                if wert in (0.6, 1000):
                    self.assertEqual(payload["plant_capacity_kwp"], wert)
                else:
                    self.assertNotIn("plant_capacity_kwp", payload)
                self.assertEqual((payload["latitude"], payload["longitude"]), (0, -180))

    def test_register_adressen_datentypen_und_skalen(self):
        client = modbus_client(REGISTER)
        with patch.object(sender, "ModbusTcpClient", return_value=client) as factory:
            payload = sender.payload_erstellen()
        factory.assert_called_once_with("192.0.2.10", port=502, timeout=5.0)
        self.assertEqual(
            client.read_holding_registers.call_args_list,
            [call(adresse, count=count, device_id=1) for adresse, count in
             ((4567, 1), (4568, 1), (4569, 1), (4591, 2), (4593, 2), (4595, 2), (4527, 2), (4626, 1))],
        )
        client.close.assert_called_once_with()
        self.assertEqual([payload[f"l{p}_v"] for p in (1, 2, 3)], [230.1, 229.9, 231.0])
        self.assertEqual([payload[f"l{p}_a"] for p in (1, 2, 3)], [1, 2, 3])
        self.assertEqual(payload["grid_power_w"], -500)
        self.assertEqual(payload["grid_frequency_hz"], 49.9)
        self.assertEqual(payload["apparent_power_va"], 1382.9)
        self.assertEqual(payload["power_factor"], 0.362)
        self.assertLessEqual(len(payload["integration_version"]), 32)

    def test_ersatzwerte_fuer_nicht_verfuegbare_register(self):
        register = dict(REGISTER)
        register.update({4591: [0x8000, 0], 4527: [0x8000, 0], 4626: [0x8000]})
        with patch.object(sender, "ModbusTcpClient", return_value=modbus_client(register)):
            payload = sender.payload_erstellen()
        for feld in ("l1_a", "grid_power_w", "grid_frequency_hz", "apparent_power_va", "power_factor"):
            self.assertNotIn(feld, payload)
        self.assertEqual(payload["l1_v"], 230.1)
        self.assertEqual(payload["l2_a"], 2)

        register[4567] = [0x8000]
        client = modbus_client(register)
        with patch.object(sender, "ModbusTcpClient", return_value=client):
            with self.assertRaisesRegex(sender.MesswertFehler, "Spannung L1"):
                sender.payload_erstellen()
        client.close.assert_called_once_with()

    def test_dry_run_gibt_payload_aus_ohne_upload(self):
        ausgabe = io.StringIO()
        with patch.object(sys, "argv", ["emu_ortsnetz_sender.py", "--dry-run"]), patch.object(
            sender, "logging_einrichten"
        ), patch.object(sender, "messung_lesen", return_value=MESSWERTE), patch.object(
            sender, "senden"
        ) as senden, contextlib.redirect_stdout(ausgabe):
            sender.main()
        senden.assert_not_called()
        self.assertEqual(json.loads(ausgabe.getvalue())["l1_v"], 230.1)

    def test_fehlgeschlagener_upload_wird_im_verlauf_protokolliert(self):
        with patch.object(sys, "argv", ["emu_ortsnetz_sender.py"]), patch.object(
            sender, "logging_einrichten"
        ), patch.object(sender, "messung_lesen", return_value=MESSWERTE), patch.object(
            sender.urllib.request, "urlopen", side_effect=sender.urllib.error.URLError("kein Netz")
        ), patch.object(sender, "verlauf_eintrag_schreiben") as verlauf, patch.object(sender, "log"):
            with self.assertRaisesRegex(SystemExit, "kein Netz"):
                sender.main()
        eintrag = verlauf.call_args.args[0]
        self.assertFalse(eintrag["erfolg"])
        self.assertIsNone(eintrag["http_status"])
        self.assertEqual(eintrag["payload"]["l1_v"], 230.1)


if __name__ == "__main__":
    unittest.main()
