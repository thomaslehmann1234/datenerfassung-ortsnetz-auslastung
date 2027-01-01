#!/usr/bin/env python3
"""Minimal example client for the Ortsnetz-Auslastung measurement API.

Prints the payload. The measurement is only sent with --send.
"""

from __future__ import annotations

from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import json
import sys

API_URL = "https://www.ortsnetz-auslastung.de/v1/measurements"
LATITUDE = None  # Set to your measurement location in decimal degrees.
LONGITUDE = None  # Set to your measurement location in decimal degrees.


def is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def build_payload(
    l1_v: float,
    l2_v: float,
    l3_v: float,
    frequency_hz: float | None = None,
    *,
    plant_capacity_kwp: float | None = None,
    pv_forecast_kwh: float | None = None,
) -> dict:
    """Build a measurement, optionally with plant size and today's total PV forecast in kWh."""
    if not (is_number(LATITUDE) and -90 <= LATITUDE <= 90
            and is_number(LONGITUDE) and -180 <= LONGITUDE <= 180):
        raise ValueError("Set numeric LATITUDE (-90 to 90) and LONGITUDE (-180 to 180) first.")
    payload = {
        "observed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "l1_v": l1_v,
        "l2_v": l2_v,
        "l3_v": l3_v,
        "smartmeter_model": "Example smart meter",
        "integration_version": "python-example-0.2.1",
    }
    if frequency_hz is not None:
        payload["grid_frequency_hz"] = frequency_hz
    if is_number(plant_capacity_kwp) and 0 < plant_capacity_kwp <= 1000:
        payload["plant_capacity_kwp"] = plant_capacity_kwp
        if (is_number(pv_forecast_kwh) and 0 <= pv_forecast_kwh <= 100000
                and pv_forecast_kwh / plant_capacity_kwp <= 10):
            payload["pv_forecast_kwh"] = pv_forecast_kwh
    return payload


def send_measurement(payload: dict) -> dict:
    """Send the measurement and return the API response."""
    request = Request(
        API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=10) as response:
        return json.load(response)


if __name__ == "__main__":
    try:
        # Example values: replace them with your own measured values before using --send.
        payload = build_payload(229.8, 230.1, 230.0, 50.01)
        print(json.dumps(payload, indent=2))
        if "--send" in sys.argv[1:]:
            print(json.dumps(send_measurement(payload), indent=2))
    except ValueError as error:
        sys.exit(str(error))
    except HTTPError as error:
        sys.exit(f"API responded with HTTP {error.code}: {error.read().decode('utf-8')}")
    except URLError as error:
        sys.exit(f"Could not reach API: {error.reason}")
