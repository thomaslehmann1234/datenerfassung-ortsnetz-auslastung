#!/usr/bin/env python3
"""Prüft eine Messung offline gegen die Regeln aus API.md. Es wird nichts gesendet.

Aufruf:   python3 tools/check_payload.py messung.json
          python3 tools/check_payload.py < messung.json

FEHLER:   Laut API.md lehnt die API die ganze Messung mit HTTP 422 ab.
WARNUNG:  Die Messung kann angenommen werden, ein Teil davon wirkt aber vielleicht nicht.
Rückgabe: 0 = gültig, 1 = abgelehnt, 2 = falscher Aufruf oder kein gültiges JSON

Die Regeln je Feld stehen in schema/measurement.schema.json, die Regeln über mehrere Felder hier.
"""

import argparse
import difflib
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCHEMA_DATEI = Path(__file__).resolve().parent.parent / "schema" / "measurement.schema.json"
SCHEMA = json.loads(SCHEMA_DATEI.read_text(encoding="utf-8"))
FELDER = SCHEMA["properties"]
UNENDLICH = float("inf")

# Häufige falsche Namen, die der Vergleich auf Tippfehler nicht findet.
ALIAS = {
    "soc": "battery_soc_percent",
    "battery_soc": "battery_soc_percent",
    "capacity": "battery_capacity",
    "meter_model": "smartmeter_model",
    "frequency": "grid_frequency_hz",
    "forecast": "pv_forecast_kwh",
    "timestamp": "observed_at",
    "lat": "latitude",
    "lon": "longitude",
    "lng": "longitude",
}


def aufloesen(regel):
    return SCHEMA["$defs"][regel["$ref"].split("/")[-1]] if "$ref" in regel else regel


def gueltig(wert, regel):
    """Wertet nur die JSON-Schema-Schlüsselwörter aus, die das Schema verwendet."""
    regel = aufloesen(regel)
    if "anyOf" in regel:
        return any(gueltig(wert, teil) for teil in regel["anyOf"])
    if "const" in regel:
        return wert == regel["const"]
    if wert is None:
        return "null" in regel["type"]
    if isinstance(wert, bool):
        return "boolean" in regel["type"]
    if isinstance(wert, str):
        return ("string" in regel["type"] and len(wert) <= regel.get("maxLength", UNENDLICH)
                and ("pattern" not in regel or bool(re.fullmatch(regel["pattern"], wert))))
    if isinstance(wert, (int, float)):
        return ("number" in regel["type"] and abs(wert) < UNENDLICH
                and regel.get("minimum", -UNENDLICH) <= wert <= regel.get("maximum", UNENDLICH)
                and wert > regel.get("exclusiveMinimum", -UNENDLICH))
    return False


def zeitstempelfehler(wert, jetzt):
    # Python 3.8 benötigt drei oder sechs Nachkommastellen und einen Offset mit Doppelpunkt.
    iso = wert.replace("Z", "+00:00").replace(",", ".")
    iso = re.sub(r"\.([0-9]+)(?=[+-])", lambda teil: "." + teil[1][:6].ljust(6, "0"), iso)
    iso = re.sub(r"([+-][0-9]{2})([0-9]{2})?$", lambda teil: teil[1] + ":" + (teil[2] or "00"), iso)
    try:
        messzeit = datetime.fromisoformat(iso).astimezone(timezone.utc)
    except (ValueError, OverflowError):
        return "observed_at: Ungültiges Datum oder ungültige Zeitzone."
    if messzeit > jetzt + timedelta(minutes=15):
        return "observed_at: Darf höchstens 15 Minuten in der Zukunft liegen."
    return None


def pruefe(messung, *, jetzt=None):
    """Liefert zwei Listen mit Texten: Fehler und Warnungen."""
    if not isinstance(messung, dict):
        return ["Erwartet wird ein JSON-Objekt mit genau einer Messung."], []
    fehler = [f"{feld}: Pflichtfeld fehlt." for feld in SCHEMA["required"] if feld not in messung]
    warnungen = []
    werte = {}  # gültige Angaben außer null
    for feld, wert in messung.items():
        if feld not in FELDER:
            name = feld.lower()
            tipp = [ALIAS[name]] if name in ALIAS else difflib.get_close_matches(name, FELDER, 1, 0.8)
            warnungen.append(f"{feld}: unbekanntes Feld, die API ignoriert es."
                             + (f" Gemeint ist vielleicht {tipp[0]}." if tipp else ""))
        elif not gueltig(wert, FELDER[feld]):
            fehler.append(f"{feld}: {json.dumps(wert)} ist ungültig. "
                          f"Erwartet: {aufloesen(FELDER[feld])['description']}.")
        elif wert is not None:
            werte[feld] = wert

    if "observed_at" in werte:
        zeitfehler = zeitstempelfehler(werte["observed_at"], jetzt or datetime.now(timezone.utc))
        if zeitfehler:
            fehler.append(zeitfehler)

    if [werte.get(f"l{n}_v") for n in (1, 2, 3)] == [-1, -1, -1] and "emergency_power_active" not in werte:
        fehler.append("l1_v, l2_v, l3_v: Mindestens eine Phase muss gemessen sein.")

    for feld in ("l1_v", "l2_v", "l3_v", "grid_frequency_hz", "l1_a", "l2_a", "l3_a"):
        folge = [werte[name] for name in (f"{feld}_min", f"{feld}_avg", f"{feld}_max") if werte.get(name, -1) != -1]
        if folge != sorted(folge):
            fehler.append(f"{feld}: Es muss _min <= _avg <= _max gelten.")

    if werte.get("apparent_power_va") == 0 and "power_factor" in werte:
        fehler.append("power_factor: Bei apparent_power_va = 0 weglassen.")

    if "pv_forecast_kwh" in werte:
        if "plant_capacity_kwp" not in messung:
            warnungen.append("pv_forecast_kwh: Nur gültig, wenn die Anlagengröße schon am Standort gespeichert ist. "
                             "Sonst plant_capacity_kwp mitsenden.")
        elif messung["plant_capacity_kwp"] is None:
            fehler.append("pv_forecast_kwh: Nicht zusammen mit plant_capacity_kwp = null erlaubt.")
        elif "plant_capacity_kwp" in werte and werte["pv_forecast_kwh"] / werte["plant_capacity_kwp"] > 10:
            fehler.append("pv_forecast_kwh: Höchstens 10 kWh je kWp (plant_capacity_kwp) erlaubt.")
    return fehler, warnungen


def keine_zahl(name):
    raise ValueError(f"{name} ist in JSON nicht erlaubt")


def main():
    parser = argparse.ArgumentParser(description="Prüft eine Messung offline gegen die Regeln aus API.md.")
    parser.add_argument("datei", nargs="?", default="-", help="JSON-Datei mit einer Messung, ohne Angabe stdin")
    datei = parser.parse_args().datei
    try:
        inhalt = sys.stdin.buffer.read() if datei == "-" else Path(datei).read_bytes()
        messung = json.loads(inhalt, parse_constant=keine_zahl)
    except (OSError, ValueError) as fehler:
        print(f"Kein lesbares JSON: {fehler}", file=sys.stderr)
        return 2
    fehler, warnungen = pruefe(messung)
    for text in fehler:
        print("FEHLER:", text)
    for text in warnungen:
        print("WARNUNG:", text)
    print("Ergebnis: ungültig, die API würde mit HTTP 422 antworten." if fehler else "Ergebnis: gültig laut API.md.")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
