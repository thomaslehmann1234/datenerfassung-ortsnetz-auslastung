"""Offline-Tests: python3 tools/test_check_payload.py"""

import json
import re
import subprocess
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import check_payload

WURZEL = Path(__file__).resolve().parent.parent
BASIS = {
    "observed_at": "2020-09-15T08:00:00Z", "latitude": 52.520008, "longitude": 13.404954,
    "l1_v": 230.1, "l2_v": 229.9, "l3_v": -1,
}
JETZT = datetime(2026, 9, 15, 8, 0, tzinfo=timezone.utc)


class PayloadTest(unittest.TestCase):
    def pruefe(self, **felder):
        return check_payload.pruefe({**BASIS, **felder}, jetzt=JETZT)

    def test_beispiele_der_dokumentation(self):
        beispiele = []
        for datei in sorted(WURZEL.rglob("*.md")):
            for block in re.findall(r"```json\s(.*?)```", datei.read_text(encoding="utf-8"), re.S):
                if '"observed_at"' in block:
                    beispiele.append(datei)
                    with self.subTest(datei=str(datei.relative_to(WURZEL))):
                        self.assertEqual(
                            check_payload.pruefe(json.loads(block), jetzt=datetime(2100, 1, 1, tzinfo=timezone.utc)),
                            ([], []),
                        )
        self.assertIn(WURZEL / "API.md", beispiele)

    def test_gueltige_werte(self):
        for felder in (
            {"l1_v": 500}, {"battery_soc_percent": 0}, {"battery_capacity": 0}, {"battery_capacity": None},
            {"grid_power_w": -1}, {"grid_frequency_hz": None}, {"l1_a": -1}, {"l1_v_min": 229, "l1_v_max": -1},
            {"l1_v": -1, "l2_v": -1, "emergency_power_active": False},
            {"plant_capacity_kwp": 0.5, "pv_forecast_kwh": 5}, {"observed_at": "2026-09-15T10:00:00.123+02:00"},
        ):
            with self.subTest(felder):
                self.assertEqual(self.pruefe(**felder), ([], []))

    def test_fehler(self):
        for feld, felder in (
            ("l1_v", {"l1_v": 0}), ("l1_v", {"l1_v": 500.1}), ("l1_v", {"l1_v": None}), ("l1_v", {"l1_v": "230.1"}),
            ("l1_v", {"l1_v": True}), ("l1_v", {"l1_v": -1, "l2_v": -1}), ("l1_v", {"l1_v_min": 231, "l1_v_avg": 230}),
            ("l1_v", {"l1_v_min": 231, "l1_v_avg": -1, "l1_v_max": 230}), ("grid_frequency_hz", {"grid_frequency_hz": 0}),
            ("grid_frequency_hz", {"grid_frequency_hz_avg": 50.1, "grid_frequency_hz_max": 50}),
            ("grid_power_w", {"grid_power_w": float("inf")}), ("battery_capacity", {"battery_capacity": 200}),
            ("emergency_power_active", {"emergency_power_active": 1}), ("latitude", {"latitude": 91}),
            ("integration_version", {"integration_version": "x" * 33}), ("plant_capacity_kwp", {"plant_capacity_kwp": 0}),
            ("pv_forecast_kwh", {"plant_capacity_kwp": 5, "pv_forecast_kwh": 50.1}),
            ("pv_forecast_kwh", {"plant_capacity_kwp": None, "pv_forecast_kwh": 0}),
            ("power_factor", {"apparent_power_va": 0, "power_factor": 1}),
            ("observed_at", {"observed_at": "2026-09-15T08:00:00"}), ("observed_at", {"observed_at": 1789459200}),
        ):
            with self.subTest(felder):
                fehler, _ = self.pruefe(**felder)
                self.assertEqual([text.split(":")[0].split(",")[0] for text in fehler], [feld])

    def test_warnungen(self):
        for feld, tipp in (("soc", "battery_soc_percent"), ("capacity", "battery_capacity"),
                           ("meter_model", "smartmeter_model"), ("grid_frequenzy_hz", "grid_frequency_hz")):
            with self.subTest(feld):
                fehler, warnungen = self.pruefe(**{feld: 1})
                self.assertEqual((fehler, len(warnungen)), ([], 1))
                self.assertIn(f"vielleicht {tipp}.", warnungen[0])
        self.assertNotIn("vielleicht", self.pruefe(smartmeter_delivery_w=1)[1][0])
        self.assertEqual((len(self.pruefe(pv_forecast_kwh=5)[0]), len(self.pruefe(pv_forecast_kwh=5)[1])), (0, 1))

    def test_stromkennzahlen_pro_phase(self):
        for phase in ("l1_a", "l2_a", "l3_a"):
            minimum, mittel, maximum = (f"{phase}_{suffix}" for suffix in ("min", "avg", "max"))
            with self.subTest(phase):
                self.assertEqual(self.pruefe(**{minimum: 0, mittel: 1.5, maximum: 3}), ([], []))
                self.assertEqual(self.pruefe(**{minimum: 0, mittel: -1, maximum: None}), ([], []))
                for felder, erwartetes_feld in (
                    ({minimum: 7, mittel: 2}, phase),
                    ({minimum: 7, mittel: -1, maximum: 2}, phase),
                    ({minimum: -2}, minimum),
                ):
                    fehler, warnungen = self.pruefe(**felder)
                    self.assertEqual(warnungen, [])
                    self.assertEqual([text.split(":")[0] for text in fehler], [erwartetes_feld])

    def test_zeitstempel_prueft_kalender_zeitzone_und_zukunft(self):
        for zeit in ("2026-02-31T08:00:00Z", "2026-02-28T08:00:00+99:99",
                     "2026-02-28T08:00:00+01:99",
                     (JETZT + timedelta(minutes=15, seconds=1)).isoformat()):
            with self.subTest(zeit):
                fehler, warnungen = self.pruefe(observed_at=zeit)
                self.assertEqual([text.split(":")[0] for text in fehler], ["observed_at"])
                self.assertEqual(warnungen, [])
        for zeit in ("2024-02-29T08:00:00Z", "2024-02-29T08:00:00,1+01",
                     "2024-02-29T08:00:00.1234567+0130", "2026-09-15T10:15:00+02:00"):
            with self.subTest(zeit):
                self.assertEqual(self.pruefe(observed_at=zeit), ([], []))

    def test_forecast_grenze_entspricht_division_der_api(self):
        for kapazitaet, prognose in ((0.49, 4.9), (0.57, 5.7), (0.123456789, 1.234568)):
            with self.subTest(kapazitaet, prognose=prognose):
                fehler, warnungen = self.pruefe(plant_capacity_kwp=kapazitaet, pv_forecast_kwh=prognose)
                self.assertEqual([text.split(":")[0] for text in fehler], ["pv_forecast_kwh"])
                self.assertEqual(warnungen, [])
        self.assertEqual(self.pruefe(plant_capacity_kwp=0.5, pv_forecast_kwh=5), ([], []))
        fehler, warnungen = self.pruefe(plant_capacity_kwp=0, pv_forecast_kwh=1)
        self.assertEqual([text.split(":")[0] for text in fehler], ["plant_capacity_kwp"])
        self.assertEqual(warnungen, [])

    def test_exit_codes(self):
        for eingabe, code in ((json.dumps(BASIS), 0), ("{}", 1), ("[]", 1), ('{"l1_v": NaN}', 2), ("{", 2)):
            with self.subTest(eingabe):
                lauf = subprocess.run([sys.executable, check_payload.__file__], input=eingabe.encode(),
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                self.assertEqual(lauf.returncode, code)


if __name__ == "__main__":
    unittest.main()
