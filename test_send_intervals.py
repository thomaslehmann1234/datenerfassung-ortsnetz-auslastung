import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parent
COLLECTORS = (
    ("alphaess", "ortsnetz_alphaess.py", "wait_before_send", "MAX_SEND_DELAY_S", 60),
    ("evcc", "ortsnetz_evcc.py", "wait_before_send", "MAX_SEND_DELAY_S", 60),
    ("fronius", "ortsnetz_fronius.py", "sendeverzoegern", "SENDEZUFALL_S", 60),
    ("goodwe", "ortsnetz_goodwe.py", "sendeverzoegern", "SENDEZUFALL_S", 60),
    ("smartwb", "ortsnetz_smartwb.py", "sendeverzoegern", "SENDEZUFALL_S", 30),
    ("volkszaehler", "ortsnetz_auslastung.py", "sendeverzoegern", "SENDEZUFALL_S", 60),
)


class SendIntervalTests(unittest.TestCase):
    def test_python_collectors_keep_their_offset_across_runs(self):
        for name, file, function, setting, maximum in COLLECTORS:
            path = ROOT / f"{name}-ortsnetz-auslastung" / file
            spec = importlib.util.spec_from_file_location(name, path)
            collector = importlib.util.module_from_spec(spec)
            with self.subTest(collector=name), patch.dict(sys.modules, {name: collector}):
                spec.loader.exec_module(collector)

                def delay(latitude):
                    with patch.object(collector.time, "sleep") as sleep, patch("builtins.print"):
                        if setting == "MAX_SEND_DELAY_S":
                            getattr(collector, function)(latitude, 13.4)
                        else:
                            with patch.multiple(collector, LATITUDE=latitude, LONGITUDE=13.4):
                                getattr(collector, function)()
                    return sleep.call_args.args[0] if sleep.called else 0

                sends = [slot + delay(52.52) for slot in (0, 300, 600)]
                self.assertEqual([sends[1] - sends[0], sends[2] - sends[1]], [300, 300])
                self.assertTrue(0 <= sends[0] <= maximum)
                self.assertGreater(len({delay(lat) for lat in (48.1, 50.1, 52.52, 53.0)}), 1)
                with patch.object(collector, setting, 0):
                    self.assertEqual(delay(52.52), 0)

    def test_ups_keeps_its_offset_across_shell_processes(self):
        source = (ROOT / "ups-ortsnetz-auslastung" / "ortsnetz-ups.sh").read_text()
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for name, script in {
                "upsc": 'case "$2" in input.voltage) echo 230;; ups.status) echo OL;; esac',
                "sleep": 'echo "sleep:$1" >> "$TRACE"',
                "curl": 'echo curl >> "$TRACE"; while [ "$#" -gt 0 ]; do '
                        'if [ "$1" = -d ]; then printf "%s" "$2" > "$BODY"; fi; shift; done; printf 202',
            }.items():
                stub = root / name
                stub.write_text(f"#!/bin/sh\n{script}\n")
                stub.chmod(0o755)
            source = source.replace("PATH=/bin:", f"PATH={root}:/bin:", 1)
            source = source.replace("/share/Public/ortsnetz-ups.log", str(root / "ups.log"))
            source = source.replace("/tmp/ortsnetz-response.", str(root / "response."))
            source = source.replace(
                "https://www.ortsnetz-auslastung.de/v1/measurements",
                "http://127.0.0.1:1/unused",
            )
            shell_script = root / "ups.sh"
            trace = root / "trace"
            body = root / "body.json"
            environment = dict(os.environ, TRACE=str(trace), BODY=str(body))

            def invoke(script, expected_status=0):
                shell_script.write_text(script)
                trace.write_text("")
                result = subprocess.run(
                    ["sh", str(shell_script)], env=environment, capture_output=True, timeout=5
                )
                self.assertEqual(result.returncode, expected_status, result.stderr)
                return trace.read_text().splitlines()

            for latitude, longitude in (("", "13.4"), ("51..2", "13.4"), ("05", "13.4"),
                                        ("91", "13.4"), ("52.52", "-181"), ("52.52", "")):
                with self.subTest(latitude=latitude, longitude=longitude):
                    invalid = source.replace('LATITUDE="XX.XXX"', f'LATITUDE="{latitude}"').replace(
                        'LONGITUDE="X.XXX"', f'LONGITUDE="{longitude}"'
                    )
                    self.assertEqual(invoke(invalid, expected_status=1), [])
                    self.assertFalse(body.exists())

            valid = source.replace('LATITUDE="XX.XXX"', 'LATITUDE="0"').replace(
                'LONGITUDE="X.XXX"', 'LONGITUDE="-180"'
            )
            first = invoke(valid)
            self.assertEqual(first, invoke(valid))
            self.assertEqual(len(first), 2)
            self.assertTrue(first[0].startswith("sleep:"))
            self.assertTrue(0 <= int(first[0].split(":")[1]) <= 60)
            self.assertEqual(first[1], "curl")
            self.assertEqual(invoke(valid.replace("SENDEZUFALL_S=60", "SENDEZUFALL_S=0")), ["curl"])
            payload = json.loads(body.read_text())
            self.assertEqual((payload["latitude"], payload["longitude"]), (0, -180))
            self.assertEqual(payload["integration_version"], "nut-shell-0.4")


if __name__ == "__main__":
    unittest.main()
