from pathlib import Path
import shutil
import subprocess
import unittest
from unittest.mock import patch

import example


ROOT = Path(__file__).resolve().parent


class ExamplePayloadTests(unittest.TestCase):
    def test_invalid_coordinates_are_rejected(self):
        for latitude, longitude in ((None, 13.4), ("", 13.4), ("52.52", 13.4),
                                    (91, 13.4), (52.52, -181), (True, 13.4), (0, float("nan"))):
            with self.subTest(latitude=latitude, longitude=longitude), patch.multiple(
                example, LATITUDE=latitude, LONGITUDE=longitude
            ):
                with self.assertRaisesRegex(ValueError, "LATITUDE.*LONGITUDE"):
                    example.build_payload(230, 230, 230)

    def test_optional_pv_fields_do_not_invalidate_the_measurement(self):
        cases = (
            (None, 20, {}),
            (0, 0, {}),
            (1001, 20, {}),
            ("10", 20, {}),
            (True, 0, {}),
            (10, -1, {"plant_capacity_kwp": 10}),
            (10, 100.01, {"plant_capacity_kwp": 10}),
            (10, 0, {"plant_capacity_kwp": 10, "pv_forecast_kwh": 0}),
            (10, 100, {"plant_capacity_kwp": 10, "pv_forecast_kwh": 100}),
        )
        with patch.multiple(example, LATITUDE=0, LONGITUDE=-180):
            for capacity, forecast, expected in cases:
                with self.subTest(capacity=capacity, forecast=forecast):
                    payload = example.build_payload(
                        230, 231, 232, plant_capacity_kwp=capacity, pv_forecast_kwh=forecast
                    )
                    self.assertEqual((payload["latitude"], payload["longitude"]), (0, -180))
                    self.assertEqual(
                        {key: payload[key] for key in ("plant_capacity_kwp", "pv_forecast_kwh")
                         if key in payload}, expected
                    )


@unittest.skipUnless(shutil.which("perl"), "Perl is required to exercise the FHEM definition")
class FhemCoordinateTests(unittest.TestCase):
    def test_invalid_coordinates_do_not_post_or_coerce_to_zero(self):
        _, definition = (ROOT / "fhem-ortsnetz-auslastung" / "at_ortsnetz.txt").read_text(
            encoding="utf-8"
        ).split(" ", 1)
        harness = r"""
use strict;
use warnings;
use POSIX ();
use JSON::PP ();
our $SELF = 'test_at';
our %defs = (test_at => {});
sub readingsBeginUpdate {}
sub readingsEndUpdate {}
sub readingsBulkUpdate { print "invalid\n" if $_[1] eq 'gueltig' && !$_[2]; }
sub readingsSingleUpdate {}
sub ReadingsNum { return $_[1] eq 'frequency' ? 50 : 230; }
sub ReadingsAge { return 1; }
sub ReadingsVal { return ''; }
sub Log3 {}
sub HttpUtils_NonblockingGet {
    my $payload = JSON::PP::decode_json($_[0]->{data});
    print "POST $payload->{latitude},$payload->{longitude}\n";
}
"""
        for latitude, longitude, expected in (
            ("undef", "13.4", "invalid"),
            ('""', '""', "invalid"),
            ('"foo"', "13.4", "invalid"),
            ("91", "13.4", "invalid"),
            ("52.52", "-181", "invalid"),
            ("0", "0", "POST 0,0"),
        ):
            with self.subTest(latitude=latitude, longitude=longitude):
                configured = definition.replace("my $lat   = undef;", f"my $lat   = {latitude};")
                configured = configured.replace("my $lon   = undef;", f"my $lon   = {longitude};")
                result = subprocess.run(
                    ["perl"], input=harness + "sub run " + configured + "\nrun();\n",
                    text=True, capture_output=True, check=True, timeout=5,
                )
                self.assertEqual(result.stdout.strip(), expected)


if __name__ == "__main__":
    unittest.main()
