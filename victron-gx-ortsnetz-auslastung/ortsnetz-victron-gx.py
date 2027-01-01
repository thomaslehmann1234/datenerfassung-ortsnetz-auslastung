#!/usr/bin/env python3
"""
Ortsnetz-Auslastung – läuft direkt auf dem Victron GX (Cerbo, Venus OS).
Kein Modbus, kein mbpoll: Liest die Werte lokal über D-Bus und sendet sie an
https://www.ortsnetz-auslastung.de/v1/measurements

Quelle KI Claude (automatisch gesucht, in dieser Reihenfolge):
  1. Netzzähler (grid)        /Ac/L{1,2,3}/Voltage     und  /Ac/Frequency
  2. VE.Bus (Multi/Quattro)   /Ac/ActiveIn/L{1,2,3}/V  und  /Ac/ActiveIn/L1/F

Installation (per SSH als root auf dem GX):
  mkdir -p /data/ortsnetz
  -> diese Datei nach /data/ortsnetz/ortsnetz-victron-gx.py kopieren, CONFIG anpassen
  python3 /data/ortsnetz/ortsnetz-victron-gx.py --once        # Test
  Autostart: siehe Kommentar am Ende der Datei
"""

import json
import sys
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone

import dbus

# ---------------- Konfiguration ----------------
LATITUDE = None             # Pflicht, z. B. 52.520008
LONGITUDE = None            # Pflicht, z. B. 13.404954
# Optional: Nur die tatsächliche installierte PV-Leistung in kWp eintragen.
# Bei unbekannter Anlagengröße oder ohne PV-Anlage None lassen; der Wert wird dann nicht übertragen.
PLANT_KWP = None
PV_FORECAST_KWH = None      # optional, z. B. 24.5; nur mit PLANT_KWP, täglich zu aktualisieren
SMARTMETER_MODEL = "Victron GX"
INTERVAL_S = 300            # alle 5 Minuten (Minimum 300)
# -----------------------------------------------

API_URL = "https://www.ortsnetz-auslastung.de/v1/measurements"
VERSION = "venus-dbus-0.1.3"

bus = dbus.SystemBus()
seen_phases = set()         # seit dem Start gemessene Phasen


def log(msg):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), msg, flush=True)


def get(service, path):
    """D-Bus GetValue; liefert float oder None (ungültig = leeres Array)."""
    try:
        v = bus.get_object(service, path).GetValue(
            dbus_interface="com.victronenergy.BusItem",
            timeout=3,
        )
        if isinstance(v, dbus.Array) or v is None:
            return None
        return float(v)
    except Exception:
        return None


def find_service(prefix):
    for name in bus.list_names():
        if str(name).startswith(prefix):
            return str(name)
    return None


def valid_v(v):
    return round(v, 1) if v is not None and 150 <= v <= 300 else -1


def valid_forecast(v):
    return round(v, 2) if isinstance(v, (int, float)) and 0 <= v <= 100000 else None


def valid_plant_capacity(value):
    if isinstance(value, bool):
        return None
    try:
        capacity = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return capacity if 0 < capacity <= 1000 else None


def read_values():
    svc = find_service("com.victronenergy.grid.")
    if svc:
        volts = [get(svc, f"/Ac/L{i}/Voltage") for i in (1, 2, 3)]
        freq = get(svc, "/Ac/Frequency")
        if any(valid_v(v) != -1 for v in volts):
            return svc, volts, freq

    svc = find_service("com.victronenergy.vebus.")
    if svc:
        volts = [get(svc, f"/Ac/ActiveIn/L{i}/V") for i in (1, 2, 3)]
        freq = get(svc, "/Ac/ActiveIn/L1/F")
        if any(valid_v(v) != -1 for v in volts):
            return svc, volts, freq

    return None, [None, None, None], None


def send_once():
    """Misst und sendet einmal; liefert True, wenn die API die Messung angenommen hat."""
    svc, volts, freq = read_values()
    l1, l2, l3 = phases = [valid_v(v) for v in volts]
    missing = [f"L{i}" for i, v in enumerate(phases, 1) if v == -1]
    if len(missing) == 3:
        log(f"Keine gültige Spannung (Quelle: {svc or 'keine gefunden'}) – übersprungen")
        return False
    # Einphasige Anlagen liefern nur eine Phase. Bei mehreren ist eine fehlende Phase ein Ausfall.
    seen_phases.update(i for i, v in enumerate(phases, 1) if v != -1)
    if missing and len(seen_phases) > 1:
        log(f"Warnung: {', '.join(missing)} ohne gültige Spannung, wird als -1 gesendet")

    payload = {
        "observed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "l1_v": l1,
        "l2_v": l2,
        "l3_v": l3,
        "smartmeter_model": SMARTMETER_MODEL,
        "integration_version": VERSION,
    }
    if freq is not None and 45 <= freq <= 55:
        payload["grid_frequency_hz"] = round(freq, 2)
    capacity = valid_plant_capacity(PLANT_KWP)
    if capacity is not None:
        payload["plant_capacity_kwp"] = capacity
    elif PLANT_KWP is not None:
        log("PLANT_KWP muss größer als 0 und höchstens 1000 sein, Anlagengröße nicht gesendet")
    forecast = valid_forecast(PV_FORECAST_KWH)
    if forecast is not None:
        # Die API prüft die Anlagengröße aus dem Payload.
        if capacity is not None and forecast / capacity <= 10:
            payload["pv_forecast_kwh"] = forecast
        else:
            log("PV_FORECAST_KWH braucht PLANT_KWP und höchstens 10 kWh je kWp, Prognose nicht gesendet")

    req = urllib.request.Request(
        API_URL,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            body = json.loads(r.read().decode() or "{}")
            overall = body.get("status", {}).get("overall", "?")
            log(f"OK ({svc}): L1={l1} L2={l2} L3={l3} V, "
                f"f={payload.get('grid_frequency_hz', '-')} Hz -> {overall}")
            return True
    except urllib.error.HTTPError as e:
        log(f"HTTP {e.code}: {e.read().decode(errors='replace')}")
    except Exception as e:
        log(f"Übertragung fehlgeschlagen: {e}")
    return False


def main():
    if LATITUDE is None or LONGITUDE is None:
        log("Bitte LATITUDE und LONGITUDE im Konfigurationsblock eintragen")
        return 2
    while True:
        try:
            ok = send_once()
        except Exception as e:  # z. B. D-Bus-Fehler oder abgebrochene HTTP-Antwort
            log(f"Fehler: {e!r}")
            ok = False
        if "--once" in sys.argv:
            return 0 if ok else 1
        time.sleep(max(300, INTERVAL_S))


if __name__ == "__main__":
    sys.exit(main())

# ---------------------------------------------------------------------------
# Autostart (überlebt Firmware-Updates, weil alles unter /data liegt):
#
#   Datei /data/rc.local anlegen bzw. ergänzen:
#       #!/bin/sh
#       nohup python3 /data/ortsnetz/ortsnetz-victron-gx.py >> /data/ortsnetz/ortsnetz-victron-gx.log 2>&1 &
#
#   chmod +x /data/rc.local
#   Danach GX neu starten oder die nohup-Zeile einmal von Hand ausführen.
# 
#
# Variante ohne Log, um Diskspace und Schreibvorgänge auf der SD-Karte zu sparen
# nohup python3 /data/scripts/ortsnetz-victron-gx.py > /dev/null 2>&1 &
# ---------------------------------------------------------------------------
