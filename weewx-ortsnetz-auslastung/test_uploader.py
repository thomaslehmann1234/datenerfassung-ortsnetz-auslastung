"""Regression tests using the installed WeeWX RESTThread; no network calls.

Run: python -m unittest discover -s weewx-ortsnetz-auslastung -p 'test_*.py'
"""

import importlib.util
import json
import queue
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

import weewx.restx

spec = importlib.util.spec_from_file_location(
    "ortsnetz_uploader",
    Path(__file__).parent / "bin/user/ortsnetzauslastunguploader.py",
)
uploader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(uploader)


def make_thread(**overrides):
    options = dict(
        longitude=13.404954, latitude=52.520008,
        l1_v="supplyVoltage", l2_v="none", l3_v="none",
        grid_frequency_hz=None, plant_capacity_kwp=None,
        pv_forecast_kwh=None, smartmeter_model="Test meter",
        integration_version="weewx-test",
    )
    options.update(overrides)
    return uploader.RESTThread(queue.Queue(), **options)


class UploaderTest(unittest.TestCase):
    def setUp(self):
        # The payload is built by the real uploader using WeeWX unit conversion.
        self.record = {"dateTime": 1791540000, "usUnits": weewx.METRIC, "supplyVoltage": 230.1}

    def test_dry_run_never_reaches_upload(self):
        for value in (True, "true", "1"):
            with self.subTest(skip_upload=value):
                thread = make_thread(skip_upload=value)
                with patch.object(thread, "post_with_retries") as post:
                    with self.assertRaises(weewx.restx.AbortedPost):
                        thread.process_record(self.record, None)
                    post.assert_not_called()

    def test_false_dry_run_allows_upload(self):
        for value in (False, "false", "0"):
            with self.subTest(skip_upload=value):
                thread = make_thread(skip_upload=value)
                with patch.object(thread, "post_with_retries") as post:
                    thread.process_record(self.record, None)
                    post.assert_called_once()

    def test_archive_records_within_five_minutes_are_skipped(self):
        thread = make_thread()
        start = self.record["dateTime"]
        self.assertFalse(thread.skip_this_post(start))
        for delta in (1, 60, 120, 299):
            self.assertTrue(thread.skip_this_post(start + delta))
        self.assertFalse(thread.skip_this_post(start + 300))

    def test_short_or_disabled_intervals_cannot_increase_upload_rate(self):
        for interval in (None, 0, -1, 1, 60, "60", "300"):
            with self.subTest(interval=interval):
                thread = make_thread(post_interval=interval)
                self.assertFalse(thread.skip_this_post(1000))
                self.assertTrue(thread.skip_this_post(1299))
                self.assertFalse(thread.skip_this_post(1300))

    def test_longer_interval_is_preserved(self):
        thread = make_thread(post_interval="600")
        self.assertFalse(thread.skip_this_post(1000))
        self.assertTrue(thread.skip_this_post(1599))
        self.assertFalse(thread.skip_this_post(1600))

    def body(self, options=None, **readings):
        thread = make_thread(**(options or {}))
        with patch.object(uploader.log, "warning") as self.warning:
            return json.loads(thread.get_post_body(dict(self.record, **readings))[0])

    def test_phase_without_valid_voltage_is_sent_as_minus_one(self):
        for volt in (0, 0.0, 0.04, -5.0, 501.0, None, float("nan"), float("inf")):
            with self.subTest(volt=volt):
                body = self.body({"l2_v": "referenceVoltage"}, referenceVoltage=volt)
                self.assertEqual((body["l1_v"], body["l2_v"], body["l3_v"]), (230.1, -1, -1))
                self.warning.assert_called_once()

    def test_emergency_power_is_sent_without_any_voltage(self):
        options = {"l2_v": "referenceVoltage", "emergency_power_active": "island"}
        for island, expected in ((0.08, True), (0.0, False)):
            body = self.body(options, supplyVoltage=0.0, referenceVoltage=0.0, island=island)
            self.assertEqual((body["l1_v"], body["l2_v"], body["l3_v"]), (-1, -1, -1))
            self.assertIs(body["emergency_power_active"], expected)
        with self.assertRaises(weewx.restx.FailedPost):
            self.body(options, supplyVoltage=0.0, referenceVoltage=0.0, island=None)

    def test_forecast_needs_plant_size_and_is_limited(self):
        # WeeWX stores energy in Wh.
        weewx.units.obs_group_dict["forecast"] = "group_energy"
        for kwp, watt_hours, expected in (
                (None, 8000, None), (0.8, 8000, 8.0), (0.8, 8100, None), (0, 0, None),
                (2000, 8000, None), (9.8, 0, 0.0), (9.8, None, None)):
            with self.subTest(kwp=kwp, watt_hours=watt_hours):
                body = self.body({"plant_capacity_kwp": kwp, "pv_forecast_kwh": "forecast"}, forecast=watt_hours)
                self.assertEqual(body.get("pv_forecast_kwh"), expected)

    def test_battery_capacity_limits(self):
        for kwh, expected in ((10.2, 10.2), (150, 150.0), (0, None), (150.1, None), (10200, None)):
            with self.subTest(kwh=kwh):
                self.assertEqual(self.body({"battery_capacity": kwh}).get("battery_capacity"), expected)
        # A reading of 0 is valid for the API. Only 0 in weewx.conf means "not set".
        weewx.units.obs_group_dict["capacity"] = "group_energy"
        self.assertEqual(self.body({"battery_capacity": "capacity"}, capacity=0.0)["battery_capacity"], 0)

    def test_optional_values_out_of_range_are_left_out(self):
        for field, name, value, expected in (
                ("power_factor", "factor", 0.9444, 0.944), ("power_factor", "factor", -0.94, None),
                ("power_factor", "factor", 1.01, None), ("l1_a", "batteryCurrent", 3.24, 3.2),
                ("l1_a", "batteryCurrent", -3.2, None), ("battery_soc_percent", "soc", 100, 100),
                ("battery_soc_percent", "soc", 100.4, None), ("grid_power_w", "power", -1200.0, -1200.0),
                ("grid_power_w", "power", float("nan"), None), ("apparent_power_va", "power", -1.0, None),
                ("grid_frequency_hz", "frequency", 49.9876, 49.988), ("grid_frequency_hz", "frequency", 0.0, None)):
            with self.subTest(field=field, value=value):
                weewx.units.obs_group_dict.update(
                    soc="group_percent", power="group_power", frequency="group_frequency", batteryCurrent="group_amp")
                body = self.body({field: name}, **{name: value})
                self.assertEqual(body.get(field), expected)
                self.assertEqual(body["l1_v"], 230.1)
                self.assertEqual(self.warning.called, expected is None)

    def test_power_factor_is_left_out_without_apparent_power(self):
        weewx.units.obs_group_dict["power"] = "group_power"
        options = {"power_factor": "factor", "apparent_power_va": "power"}
        self.assertEqual(self.body(options, factor=0.94, power=500)["power_factor"], 0.94)
        self.assertNotIn("power_factor", self.body(options, factor=0.94, power=0))

    def test_smartmeter_model_placeholder_is_not_sent(self):
        self.assertNotIn("smartmeter_model", self.body({"smartmeter_model": "replace_me"}))
        self.assertEqual(self.body()["smartmeter_model"], "Test meter")

    def test_rejected_uploads_are_not_repeated(self):
        for code, tries in ((422, 1), (403, 1), (500, 3)):
            with self.subTest(code=code):
                thread = make_thread(retry_wait=0)
                error = HTTPError(thread.server_url, code, "rejected", None, None)
                with patch.object(uploader.random, "random", return_value=0), \
                        patch.object(thread, "post_request", side_effect=error) as post:
                    with self.assertRaises(weewx.restx.FailedPost):
                        thread.process_record(self.record, None)
                    self.assertEqual(post.call_count, tries)


if __name__ == "__main__":
    unittest.main()
