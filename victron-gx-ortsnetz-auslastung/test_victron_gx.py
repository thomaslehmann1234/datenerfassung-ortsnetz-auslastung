import http.client
import importlib.util
import json
import pathlib
import sys
import types
import unittest
import urllib.error
from unittest.mock import patch

GRID = "com.victronenergy.grid.cgwacs_ttyUSB0"
VEBUS = "com.victronenergy.vebus.ttyS4"


class FakeBus:
    """Ersetzt den D-Bus; dienste: {Dienst: {Pfad: Wert}}, ungültige Werte sind leere Arrays."""

    def __init__(self):
        self.dienste = {}
        self.fehler = None

    def list_names(self):
        if self.fehler:
            raise self.fehler
        return ["org.freedesktop.DBus"] + list(self.dienste)

    def get_object(self, dienst, pfad):
        wert = self.dienste[dienst].get(pfad, dbus.Array())
        return types.SimpleNamespace(GetValue=lambda **_: wert)


BUS = FakeBus()
dbus = types.ModuleType("dbus")
dbus.Array = type("Array", (list,), {})
dbus.SystemBus = lambda: BUS
SCRIPT = pathlib.Path(__file__).with_name("ortsnetz-victron-gx.py")
SPEC = importlib.util.spec_from_file_location("ortsnetz_victron_gx", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
with patch.dict(sys.modules, {"dbus": dbus}):
    SPEC.loader.exec_module(MODULE)


class Antwort:
    def __init__(self, text=b'{"status": {"overall": "green"}}'):
        self.text = text

    def read(self):
        if isinstance(self.text, Exception):
            raise self.text
        return self.text

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass


def http_fehler(code, text):
    return urllib.error.HTTPError(MODULE.API_URL, code, "", {}, Antwort(text))


def netz(l1=None, l2=None, l3=None):
    werte = {1: l1, 2: l2, 3: l3}
    return {f"/Ac/L{i}/Voltage": v for i, v in werte.items() if v is not None}


class Genug(Exception):
    """Beendet die Endlosschleife im Test."""


class VictronGxTest(unittest.TestCase):
    def setUp(self):
        BUS.dienste, BUS.fehler = {GRID: netz(230.12, 229.9, 230.4)}, None
        self.gesendet, self.logs, self.antworten = [], [], []
        for name, wert in (("LATITUDE", 50.0), ("LONGITUDE", 10.0), ("seen_phases", set()), ("log", self.logs.append)):
            patcher = patch.object(MODULE, name, wert)
            patcher.start()
            self.addCleanup(patcher.stop)

    def urlopen(self, req, timeout):
        self.gesendet.append(json.loads(req.data))
        antwort = self.antworten.pop(0) if self.antworten else Antwort()
        if isinstance(antwort, Exception):
            raise antwort
        return antwort

    def run_main(self, *argv, runden=1):
        self.pausen = []

        def sleep(sekunden):
            self.pausen.append(sekunden)
            if len(self.pausen) == runden:
                raise Genug

        with patch.object(sys, "argv", ["x", *argv]), patch.object(MODULE.time, "sleep", sleep), \
                patch.object(MODULE.urllib.request, "urlopen", self.urlopen):
            return MODULE.main()

    def phasen(self):
        p = self.gesendet[-1]
        return [p["l1_v"], p["l2_v"], p["l3_v"]]

    def test_dreiphasig(self):
        BUS.dienste[GRID]["/Ac/Frequency"] = 50.012
        self.assertEqual(self.run_main("--once"), 0)
        self.assertEqual(self.phasen(), [230.1, 229.9, 230.4])
        self.assertEqual(self.gesendet[0]["grid_frequency_hz"], 50.01)
        self.assertEqual(self.gesendet[0]["integration_version"], "venus-dbus-0.1.3")
        self.assertEqual(len(self.logs), 1)

    def test_ohne_koordinaten_kein_start(self):
        with patch.object(MODULE, "LONGITUDE", None):
            self.assertEqual(self.run_main(), 2)
        self.assertEqual(self.gesendet, [])
        self.assertIn("LONGITUDE", self.logs[0])

    def test_einphasig_ohne_warnung_auf_jeder_phase(self):
        for i in range(3):
            volt = [None] * 3
            volt[i] = 230.0
            BUS.dienste, MODULE.seen_phases = {GRID: netz(*volt)}, set()
            self.logs.clear()
            self.assertEqual(self.run_main("--once"), 0)
            self.assertEqual(self.phasen(), [v or -1 for v in volt])
            self.assertEqual(len(self.logs), 1)

    def test_ausgefallene_phase_wird_gemeldet(self):
        for l1 in (None, 0.0, 301.0):
            BUS.dienste = {GRID: netz(l1, 229.9, 230.4)}
            self.logs.clear()
            self.run_main("--once")
            self.assertEqual(self.phasen(), [-1, 229.9, 230.4])
            self.assertIn("Warnung: L1 ohne", self.logs[0])

    def test_vebus_wenn_netzzaehler_nichts_liefert(self):
        BUS.dienste = {GRID: {}, VEBUS: {"/Ac/ActiveIn/L1/V": 231.0}}
        self.run_main("--once")
        self.assertEqual(self.phasen(), [231.0, -1, -1])
        BUS.dienste = {GRID: {}}
        self.assertEqual(self.run_main("--once"), 1)
        self.assertEqual(len(self.gesendet), 1)

    def test_prognose_nur_passend_zur_anlagengroesse(self):
        for kwp, prognose, erwartet in ((None, 24.5, None), (0.8, 24.5, None), (9.8, 24.5, 24.5),
                                        ("9.8", 24.5, 24.5), (2, 20, 20), (5, 0, 0)):
            with patch.object(MODULE, "PLANT_KWP", kwp), patch.object(MODULE, "PV_FORECAST_KWH", prognose):
                self.run_main("--once")
            self.assertEqual(self.gesendet[-1].get("pv_forecast_kwh"), erwartet)
            self.assertEqual(self.phasen(), [230.1, 229.9, 230.4])

    def test_ungueltige_anlagengroesse_blockiert_messung_nicht(self):
        for capacity in ("9,8", -1, 0, 1001, float("nan"), float("inf"), True):
            with self.subTest(capacity=capacity), patch.object(
                MODULE, "PLANT_KWP", capacity
            ), patch.object(MODULE, "PV_FORECAST_KWH", 24.5):
                self.assertEqual(self.run_main("--once"), 0)
                self.assertNotIn("plant_capacity_kwp", self.gesendet[-1])
                self.assertNotIn("pv_forecast_kwh", self.gesendet[-1])
                self.assertEqual(self.phasen(), [230.1, 229.9, 230.4])

    def test_anlagengroesse_wird_als_zahl_uebertragen(self):
        with patch.object(MODULE, "PLANT_KWP", "9.8"), patch.object(
            MODULE, "PV_FORECAST_KWH", 98
        ):
            self.assertEqual(self.run_main("--once"), 0)
        self.assertEqual(self.gesendet[-1]["plant_capacity_kwp"], 9.8)
        self.assertEqual(self.gesendet[-1]["pv_forecast_kwh"], 98)

    def test_dienst_laeuft_nach_fehlern_weiter(self):
        abbruch = http.client.IncompleteRead(b"<html>")
        self.antworten = [http_fehler(502, abbruch), Antwort(abbruch), http_fehler(422, b"{}"), OSError("kein Netz")]
        with self.assertRaises(Genug):
            self.run_main(runden=5)
        self.assertEqual(len(self.gesendet), 5)
        BUS.fehler = RuntimeError("org.freedesktop.DBus.Error.NoReply")
        with self.assertRaises(Genug):
            self.run_main(runden=2)
        self.assertEqual(len(self.gesendet), 5)
        self.assertIn("NoReply", self.logs[-1])

    def test_once_meldet_fehler_als_exitcode(self):
        self.antworten = [http_fehler(422, b"{}")]
        self.assertEqual(self.run_main("--once"), 1)

    def test_intervall_mindestens_300_sekunden(self):
        for konfiguriert, erwartet in ((60, 300), (300, 300), (600, 600)):
            with patch.object(MODULE, "INTERVAL_S", konfiguriert), self.assertRaises(Genug):
                self.run_main()
            self.assertEqual(self.pausen, [erwartet])


if __name__ == "__main__":
    unittest.main()
