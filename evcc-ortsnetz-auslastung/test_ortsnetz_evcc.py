import importlib.util
import pathlib
import unittest
from unittest.mock import patch


SCRIPT = pathlib.Path(__file__).with_name("ortsnetz_evcc.py")
SPEC = importlib.util.spec_from_file_location("ortsnetz_evcc", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class ShellyTests(unittest.TestCase):
    def test_three_phase_payload(self):
        response = {
            "a_voltage": 230.1,
            "b_voltage": 229.9,
            "c_voltage": 231.2,
            "a_freq": 49.98,
        }
        with patch.object(MODULE, "get_json", return_value=response):
            self.assertEqual(MODULE.read_shelly(), (230.1, 229.9, 231.2, 49.98))

    def test_pro_em50_uses_em1(self):
        def get_json(url):
            if "/rpc/EM1.GetStatus?id=0" not in url:
                raise MODULE.MeasurementError("HTTP Error 404: Not Found")
            return {"id": 0, "voltage": 230.1, "freq": 50.0}

        with patch.object(MODULE, "get_json", side_effect=get_json):
            with self.assertRaises(MODULE.MeasurementError):
                MODULE.read_shelly()
            with patch.object(MODULE, "SHELLY_SINGLE_PHASE", True):
                self.assertEqual(MODULE.read_shelly(), (230.1, -1, -1, 50.0))

    def test_single_phase_marks_missing_phases(self):
        response = {"a_voltage": 230.1, "a_freq": 50.0}
        with patch.object(MODULE, "get_json", return_value=response), patch.object(
            MODULE, "SHELLY_SINGLE_PHASE", True
        ):
            self.assertEqual(MODULE.read_shelly(), (230.1, -1, -1, 50.0))


class DelayTests(unittest.TestCase):
    def test_send_delay_after_measuring_and_not_on_dry_run(self):
        for arguments, expected in (([], ["measure", 20, "send"]), (["--dry-run"], ["measure"])):
            steps = []
            with self.subTest(arguments=arguments), patch.object(
                MODULE, "payload", side_effect=lambda: steps.append("measure") or {
                    "latitude": 52.52, "longitude": 13.4,
                }
            ), patch.object(MODULE, "send", side_effect=lambda data: steps.append("send")), patch.object(
                MODULE.zlib, "crc32", return_value=20
            ), patch.object(MODULE.time, "sleep", side_effect=steps.append), patch.object(
                MODULE.sys, "argv", ["script"] + arguments
            ), patch("builtins.print"):
                MODULE.main()
                self.assertEqual(steps, expected)


class PayloadTests(unittest.TestCase):
    def setUp(self):
        for name, value in (("LATITUDE", 52.52), ("LONGITUDE", 13.4)):
            patcher = patch.object(MODULE, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_missing_coordinates_stop_before_reading(self):
        with patch.object(MODULE, "LATITUDE", None), patch.object(MODULE, "get_json") as get_json:
            with self.assertRaisesRegex(MODULE.MeasurementError, "LATITUDE"):
                MODULE.payload()
        get_json.assert_not_called()

    def test_forecast_needs_a_matching_plant_size(self):
        for capacity, forecast in ((None, None), (2.0, None), (9.8, 24.5)):
            with self.subTest(capacity=capacity), patch.object(
                MODULE, "read_shelly", return_value=(230.1, 229.9, 231.2, 49.98)
            ), patch.object(MODULE, "PLANT_CAPACITY_KWP", capacity), patch.object(
                MODULE, "PV_FORECAST_KWH", 24.5
            ), patch("builtins.print"):
                self.assertEqual(MODULE.payload().get("pv_forecast_kwh"), forecast)

    def test_forecast_limit_uses_the_capacity_in_the_payload(self):
        cases = (
            ("10", 40.0, 40.0),
            (10.004, 100.03, None),
            (10.004, 100.0, 100.0),
        )
        for capacity, forecast, expected_forecast in cases:
            with self.subTest(capacity=capacity, forecast=forecast), patch.object(
                MODULE, "read_shelly", return_value=(230.1, 229.9, 231.2, 49.98)
            ), patch.object(MODULE, "PLANT_CAPACITY_KWP", capacity), patch.object(
                MODULE, "PV_FORECAST_KWH", forecast
            ), patch("builtins.print"):
                data = MODULE.payload()
                self.assertEqual(data["plant_capacity_kwp"], 10.0)
                self.assertEqual(data.get("pv_forecast_kwh"), expected_forecast)

    def test_optional_attributes_are_added(self):
        with patch.object(MODULE, "SOURCE", "shelly"), patch.object(
            MODULE, "read_shelly", return_value=(230.1, 229.9, 231.2, 49.98)
        ), patch.object(MODULE, "PLANT_CAPACITY_KWP", 10.0), patch.object(
            MODULE, "PV_FORECAST_KWH", 24.5
        ), patch.object(MODULE, "SMARTMETER_MODEL", "Shelly Pro 3EM"):
            data = MODULE.payload()
        self.assertEqual(data["l1_v"], 230.1)
        self.assertEqual(data["grid_frequency_hz"], 49.98)
        self.assertEqual(data["plant_capacity_kwp"], 10.0)
        self.assertEqual(data["pv_forecast_kwh"], 24.5)
        self.assertEqual(data["smartmeter_model"], "Shelly Pro 3EM")


if __name__ == "__main__":
    unittest.main()
