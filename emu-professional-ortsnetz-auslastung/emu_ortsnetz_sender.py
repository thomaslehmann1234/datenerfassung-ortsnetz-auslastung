#!/usr/bin/env python3
"""
emu_ortsnetz_sender.py — Vorlage/Referenz-Integration

Liest Spannungen, Netzfrequenz, Wirkleistung und Ströme eines EMU
Professional (1. Generation) TCP/IP per Modbus TCP aus und sendet sie an
https://www.ortsnetz-auslastung.de (API v1/measurements).

HERKUNFT DIESER VORLAGE
Extrahiert aus dem Projekt "EMU_MODBUS_Powermonitor" (dort:
ortsnetz_auslastung_sender.py), das zusätzlich eigene, rein private
Zusatzfunktionen enthält (Push an eine eigene VPS-Statusseite, Log-Sync
per scp). Diese Vorlage enthält NUR die Funktionen, die für jeden
EMU-Besitzer sinnvoll sind: Modbus-Auslese, Payload-Aufbau, Übertragung,
lokales Logging/Verlauf. Alle Werte, die von Anlage zu Anlage verschieden
sind, stehen gesammelt im Abschnitt "KONFIGURATION — BITTE ANPASSEN".

Aufbau/Stil nach den offiziellen Referenz-Integrationen des Projekts
"datenerfassung-ortsnetz-auslastung" (z. B. ortsnetz_fronius.py,
ortsnetz_evcc.py):
https://github.com/thomaslehmann1234/datenerfassung-ortsnetz-auslastung

WICHTIGER HINWEIS ZUM REGISTERSATZ
Die Register-Konstanten unten (REG_SPANNUNG, REG_STROM_MA,
REG_WIRKLEISTUNG_TOTAL, REG_FREQUENZ) gelten für den EMU Professional
(1. Generation), Firmware mit "MODBUS TCP SPECIFICATIONS" Version 1.4
(13.06.2024). Dort sind ALLE Werte signed Integer (int16/int32), Big-
Endian, Function Code 03 (Read Holding Registers), Registeradressierung
1-basiert (Modbus/PDU-Adresse = Registernummer − 1).

Besitzt du stattdessen einen EMU Professional II, nutzt dieser laut
dessen eigenem Handbuch (Nr. 1485) einen ANDEREN, float32-basierten
Registersatz ab Register 9000 (Funktion Code 03, aber 2 Register pro
Wert, Datentyp FLOAT32 statt INT16/INT32). In dem Fall müssen die
Register-Konstanten UND die Datatype-Angaben in lese_register()-Aufrufen
unten angepasst werden (DT.FLOAT32 statt DT.INT16/INT32, andere
Registernummern). Am einfachsten herausfinden: Function Code 03 auf die
jeweils vermutete Registernummer probieren und Rohwert/Hex mit dem
eigenen Handbuch vergleichen (siehe raw_hex()-Ausgabe im DEBUG-Log).

Jeder Aufruf führt genau EINE Messung und Übertragung aus (zustandslos,
keine eigene Warteschleife) — gedacht für den Betrieb per Cronjob
(Beispiel-Zeile siehe README.md). Da jeder Lauf ein frischer Prozess ist,
liest er bei jedem Start automatisch den aktuellen Code neu ein.

Zusätzlich zur eigentlichen Übertragung (Pflichtfunktion):
  - ausführliches Logging (DEBUG: jedes gelesene Register roh+dekodiert,
    vollständiger Payload, vollständige HTTP-Antwort; INFO: Zusammen-
    fassung je Lauf; ERROR: jeder Fehlerpfad mit Grund — kein Fehler
    bleibt unprotokolliert),
  - lokale JSONL-Verlaufsdatei mit JEDER Messung (Erfolg UND Fehlschlag).

Aufruf:
    emu_ortsnetz_sender.py            -> lesen und senden
    emu_ortsnetz_sender.py --dry-run  -> lesen und Payload nur ausgeben
                                          (kein Senden)
"""

import http.client
import json
import logging
import math
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from pymodbus.client import ModbusTcpClient
from pymodbus.exceptions import ModbusException

# ==================== KONFIGURATION — BITTE ANPASSEN ====================

# IP-Adresse und Port des EIGENEN EMU-Zählers im lokalen Netz.
EMU_HOST = ""
EMU_PORT = 502
EMU_UNIT_ID = 1          # wird vom EMU-Modul ignoriert, aber von pymodbus verlangt
EMU_TIMEOUT_S = 5.0

# Standort der eigenen Anlage (für die Zuordnung bei ortsnetz-auslastung.de).
LATITUDE = None
LONGITUDE = None

# Tatsächliche installierte PV-Leistung in kWp, optional (None = weglassen).
PLANT_CAPACITY_KWP = None

# Modellbezeichnung des eigenen Zählers (siehe Typenschild).
SMARTMETER_MODEL = "EMU Professional 3/75 TCP/IP"

# =======================================================================

API_URL = "https://www.ortsnetz-auslastung.de/v1/measurements"
INTEGRATION_VERSION = "emu-professional-0.1.0"

PROJEKT_VERZEICHNIS = Path(__file__).resolve().parent

# Register (1-basiert laut EMU-Handbuch "MODBUS TCP SPECIFICATIONS" V1.4,
# EMU Professional 1. Gen.) — siehe Hinweis im Modul-Docstring, falls
# abweichendes Gerät (z. B. EMU Professional II).
DT = ModbusTcpClient.DATATYPE
WORD_ORDER = "big"

REG_SPANNUNG = {1: 4568, 2: 4569, 3: 4570}   # int16, 1 Reg, V/10
REG_STROM_MA = {1: 4592, 2: 4594, 3: 4596}   # int32, 2 Reg, mA
REG_WIRKLEISTUNG_TOTAL = 4528                # int32, 2 Reg, W, signed
REG_FREQUENZ = 4627                          # int16, 1 Reg, Hz/10

VERLAUF_DATEI = PROJEKT_VERZEICHNIS / "emu_ortsnetz_verlauf.jsonl"


def logging_einrichten() -> None:
    """Ausführliches Logging: eine tagesaktuelle Datei (DEBUG, jedes Register
    roh+dekodiert, vollständiger Payload, vollständige HTTP-Antwort) plus
    stderr, damit --dry-run auf stdout nur JSON ausgibt."""
    log_datei = PROJEKT_VERZEICHNIS / f"emu_ortsnetz_sender_{datetime.now().strftime('%Y-%m-%d')}.log"
    log.setLevel(logging.DEBUG)
    log.handlers.clear()

    formatter = logging.Formatter("%(asctime)s  %(levelname)-7s  %(message)s", datefmt="%Y-%m-%d %H:%M:%S")

    datei_handler = logging.FileHandler(log_datei, encoding="utf-8")
    datei_handler.setLevel(logging.DEBUG)
    datei_handler.setFormatter(formatter)
    log.addHandler(datei_handler)

    konsolen_handler = logging.StreamHandler()
    konsolen_handler.setLevel(logging.INFO)
    konsolen_handler.setFormatter(formatter)
    log.addHandler(konsolen_handler)


log = logging.getLogger("emu_ortsnetz_sender")


class MesswertFehler(Exception):
    pass


def ist_zahl(wert):
    return isinstance(wert, (int, float)) and not isinstance(wert, bool)


def konfiguration_pruefen():
    if not (ist_zahl(LATITUDE) and -90 <= LATITUDE <= 90):
        raise SystemExit("FEHLER: LATITUDE als Zahl zwischen -90 und 90 eintragen.")
    if not (ist_zahl(LONGITUDE) and -180 <= LONGITUDE <= 180):
        raise SystemExit("FEHLER: LONGITUDE als Zahl zwischen -180 und 180 eintragen.")
    if not EMU_HOST.strip():
        raise SystemExit("FEHLER: EMU_HOST mit der IP-Adresse oder dem Hostnamen des Zählers belegen.")


def raw_hex(registers):
    return " ".join(f"0x{r:04X}" for r in registers)


def lese_register(client, name, reg_1based, count, datatype, scale=1.0):
    """Liefert den skalierten Wert eines 1-basierten Registers oder None."""
    address = reg_1based - 1
    try:
        rr = client.read_holding_registers(address, count=count, device_id=EMU_UNIT_ID)
    except ModbusException as fehler:
        log.error(f"Modbus-Exception beim Lesen von {name} (Register {reg_1based}): {fehler}")
        raise MesswertFehler(f"Modbus-Fehler beim Lesen von Register {reg_1based} ({name}): {fehler}") from fehler
    if rr.isError():
        log.error(f"Modbus-Antwortfehler beim Lesen von {name} (Register {reg_1based}): {rr}")
        raise MesswertFehler(f"Modbus-Antwortfehler beim Lesen von Register {reg_1based} ({name}): {rr}")
    roh = client.convert_from_registers(rr.registers, datatype, word_order=WORD_ORDER)
    if roh == -(1 << (16 * count - 1)):
        log.debug("Register %s Nr.%s ist laut EMU nicht verfügbar.", name, reg_1based)
        return None
    wert = float(roh) * scale
    log.debug(
        f"Register {name:<20} Nr.{reg_1based}  Rohregister={raw_hex(rr.registers)} ({rr.registers})  "
        f"Roh-Integer={roh}  Skaliert={wert}"
    )
    return wert


def endlich(wert, name):
    if wert is None or not math.isfinite(wert):
        raise MesswertFehler(f"{name} ist kein endlicher Messwert ({wert!r}).")
    return wert


def messung_lesen():
    """Verbindet sich einmal mit dem EMU-Zähler, liest alle benötigten Register
    und liefert ein Tupel mit den (noch unvalidierten) skalierten Rohwerten."""
    log.debug(f"Verbindungsaufbau zu {EMU_HOST}:{EMU_PORT} (Timeout {EMU_TIMEOUT_S}s) ...")
    client = ModbusTcpClient(EMU_HOST, port=EMU_PORT, timeout=EMU_TIMEOUT_S)
    if not client.connect():
        log.error(f"Verbindung zu {EMU_HOST}:{EMU_PORT} fehlgeschlagen.")
        raise MesswertFehler(f"Verbindung zu {EMU_HOST}:{EMU_PORT} fehlgeschlagen.")
    log.debug("Verbindung aufgebaut.")
    try:
        spannung = {
            phase: endlich(lese_register(client, f"Spannung L{phase}", reg, 1, DT.INT16, 0.1), f"Spannung L{phase}")
            for phase, reg in REG_SPANNUNG.items()
        }
        strom_a = {
            phase: lese_register(client, f"Strom L{phase}", reg, 2, DT.INT32, 0.001)
            for phase, reg in REG_STROM_MA.items()
        }
        wirkleistung_w = lese_register(client, "Wirkleistung Total", REG_WIRKLEISTUNG_TOTAL, 2, DT.INT32)
        frequenz_hz = lese_register(client, "Netzfrequenz", REG_FREQUENZ, 1, DT.INT16, 0.1)
    finally:
        client.close()
        log.debug("Verbindung geschlossen.")
    return spannung, strom_a, wirkleistung_w, frequenz_hz


def payload_erstellen():
    spannung, strom_a, wirkleistung_w, frequenz_hz = messung_lesen()

    # Pflichtfelder: Spannungen L1-L3, jeweils > 0 und <= 500 V
    for phase, wert in spannung.items():
        if not 0 < wert <= 500:
            raise MesswertFehler(f"Spannung L{phase} = {wert} V liegt außerhalb von ]0, 500].")

    payload = {
        "observed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "l1_v": round(spannung[1], 2),
        "l2_v": round(spannung[2], 2),
        "l3_v": round(spannung[3], 2),
        "integration_version": INTEGRATION_VERSION,
        "smartmeter_model": SMARTMETER_MODEL[:120],
    }
    if ist_zahl(PLANT_CAPACITY_KWP) and 0 < PLANT_CAPACITY_KWP <= 1000:
        payload["plant_capacity_kwp"] = PLANT_CAPACITY_KWP
    elif PLANT_CAPACITY_KWP is not None:
        log.warning("PLANT_CAPACITY_KWP muss größer als 0 und höchstens 1000 sein. Anlagengröße wird weggelassen.")

    # Netzfrequenz: nur innerhalb des gültigen Bereichs mitsenden
    if frequenz_hz is not None and 45 <= frequenz_hz <= 55:
        payload["grid_frequency_hz"] = round(frequenz_hz, 2)
    elif frequenz_hz is not None:
        log.warning(f"Netzfrequenz {frequenz_hz} Hz liegt außerhalb von [45, 55] und wird nicht übertragen.")

    # Wirkleistung Total: Vorzeichen des EMU (Bezug positiv, Einspeisung negativ)
    # entspricht bereits exakt der API-Konvention für grid_power_w.
    if wirkleistung_w is not None:
        payload["grid_power_w"] = round(wirkleistung_w, 1)

    # Ströme: nur plausible (>= 0) Werte mitsenden, sonst Feld weglassen statt raten
    for phase, wert in strom_a.items():
        if wert is None:
            continue
        if wert >= 0:
            payload[f"l{phase}_a"] = round(wert, 3)
        else:
            log.warning(f"Strom L{phase} = {wert} A ist negativ/unplausibel und wird nicht übertragen.")

    # Scheinleistung je Phase korrekt summiert (U_Phase * I_Phase), nicht
    # Gesamtstrom * eine Spannung — nur wenn alle drei Phasenpaare vorliegen.
    if all(f"l{p}_a" in payload for p in (1, 2, 3)):
        scheinleistung_va = sum(spannung[p] * payload[f"l{p}_a"] for p in (1, 2, 3))
        payload["apparent_power_va"] = round(scheinleistung_va, 1)
        if scheinleistung_va > 0 and wirkleistung_w is not None:
            payload["power_factor"] = round(min(abs(wirkleistung_w) / scheinleistung_va, 1.0), 3)
        # bei scheinleistung_va == 0 bewusst kein power_factor (API antwortet sonst mit 422)

    log.debug(f"Payload vollständig aufgebaut: {json.dumps(payload, ensure_ascii=False)}")
    return payload


def senden(payload):
    """Sendet den Payload an die ortsnetz-auslastung.de-API und liefert
    (http_status, antwort_dict_oder_text)."""
    anfrage = urllib.request.Request(
        API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        try:
            with urllib.request.urlopen(anfrage, timeout=20) as antwort:
                status_code = antwort.status
                text = antwort.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as fehler:
            with fehler:
                status_code = fehler.code
                text = fehler.read().decode("utf-8", errors="replace")
    except (OSError, http.client.HTTPException) as fehler:
        raise MesswertFehler(f"Verbindung zur Ortsnetz-Auslastung-API fehlgeschlagen: {fehler}") from fehler

    try:
        antwort_json = json.loads(text)
    except ValueError:
        antwort_json = {"roh": text}

    log.debug(f"HTTP-Antwort der Ortsnetz-Auslastung-API: Status={status_code}  Body={text}")

    if status_code == 202:
        werte = f"L1={payload['l1_v']} L2={payload['l2_v']} L3={payload['l3_v']} P={payload.get('grid_power_w')}W"
        status = antwort_json.get("status") if isinstance(antwort_json, dict) else None
        log.info(f"Übertragen ({payload['observed_at']}): {werte} | HTTP 202 | status={status}")
    elif status_code == 403:
        log.error(f"HTTP 403 — der Standort ist für die Annahme gesperrt: {text}")
    elif status_code == 422:
        log.error(f"HTTP 422 — Payload abgelehnt: {text} | gesendet: {json.dumps(payload, ensure_ascii=False)}")
    else:
        log.error(f"Unerwarteter HTTP-Status {status_code}: {text}")

    return status_code, antwort_json


def verlauf_eintrag_schreiben(eintrag: dict) -> None:
    """Hängt EINEN Eintrag an die lokale JSONL-Verlaufsdatei an (jede Messung,
    Erfolg wie Fehlschlag)."""
    try:
        with VERLAUF_DATEI.open("a", encoding="utf-8") as f:
            f.write(json.dumps(eintrag, ensure_ascii=False) + "\n")
    except OSError as fehler:
        log.warning(f"Verlaufsdatei {VERLAUF_DATEI} konnte nicht geschrieben werden: {fehler}")


def main():
    argumente = sys.argv[1:]
    if any(argument != "--dry-run" for argument in argumente):
        raise SystemExit(f"Aufruf: {sys.argv[0]} [--dry-run]")
    dry_run = "--dry-run" in argumente

    konfiguration_pruefen()
    logging_einrichten()
    log.info("=" * 60)
    log.info("emu_ortsnetz_sender gestartet (%s, dry-run=%s)", INTEGRATION_VERSION, dry_run)

    jetzt = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        payload = payload_erstellen()
    except MesswertFehler as fehler:
        log.error(f"Messung konnte nicht erstellt werden: {fehler}")
        eintrag = {"zeitpunkt": jetzt, "erfolg": False, "fehler": str(fehler), "payload": None,
                   "http_status": None, "api_antwort": None}
        verlauf_eintrag_schreiben(eintrag)
        # Stilles Verwerfen ist verboten -> Grund ist protokolliert, Lauf
        # bricht sichtbar (Exit-Code != 0, Zeile im Log) ab.
        raise SystemExit(f"FEHLER: Messung konnte nicht erstellt werden: {fehler}")

    if dry_run:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        log.info("dry-run: KEINE Übertragung.")
        return

    try:
        status_code, antwort = senden(payload)
        fehlertext = None if status_code == 202 else f"HTTP {status_code}"
    except MesswertFehler as fehler:
        status_code, antwort = None, None
        fehlertext = str(fehler)
        log.error(fehlertext)
    eintrag = {
        "zeitpunkt": jetzt,
        "erfolg": status_code == 202,
        "fehler": fehlertext,
        "payload": payload,
        "http_status": status_code,
        "api_antwort": antwort,
    }
    verlauf_eintrag_schreiben(eintrag)

    log.info("emu_ortsnetz_sender BEENDET")
    if status_code != 202:
        raise SystemExit(f"FEHLER: {fehlertext}")


if __name__ == "__main__":
    main()
