#!/usr/bin/env python3
"""AlphaESS-Netzzähler per Modbus TCP lesen und an Ortsnetz-Auslastung senden.

Python >= 3.8, nur Standardbibliothek. Pro Aufruf genau eine Messung.
Konfiguration über Umgebungsvariablen; siehe README.md.
--dry-run liest die Messwerte, ohne sie an die API zu übertragen.
Es wird ausschließlich Modbus-Funktion 03 (Holding Register lesen) verwendet.
"""

import argparse
import http.client
import json
import math
import os
import socket
import struct
import sys
import time
import urllib.error
import urllib.request
import zlib
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional, Tuple


MAX_SEND_DELAY_S = 60  # maximaler fester Sendeversatz pro Standort in Sekunden; 0 = aus
API_URL = "https://www.ortsnetz-auslastung.de/v1/measurements"
INTEGRATION_VERSION = "alphaess-0.1.2"
REG_GRID_VOLTAGE = 0x0014  # A/B/C, uint16; meist 1 V, B3/B3-PLUS 0,1 V
REG_GRID_FREQUENCY = 0x001A  # uint16, 0,01 Hz
REG_GRID_POWER = 0x0021  # int32, 1 W; Bezug positiv
REG_BATTERY = 0x0100  # Spannung (0,1 V), Strom, SOC (0,1 %)


class MeasurementError(Exception):
    pass


class ModbusException(MeasurementError):
    """Gültige Modbus-Fehlerantwort, etwa auf nicht unterstützte Register."""


@dataclass(frozen=True)
class Config:
    host: str
    latitude: float
    longitude: float
    port: int = 502
    unit_id: int = 85
    phases: Tuple[int, ...] = (1, 2, 3)
    voltage_scale: float = 1.0
    send_frequency: bool = True
    send_grid_power: bool = False
    grid_power_sign: int = 1
    send_soc: bool = False
    plant_capacity_kwp: Optional[float] = None
    battery_capacity_kwh: Optional[float] = None
    smartmeter_model: Optional[str] = None


def boolean(value):
    if value.lower() in ("true", "1"):
        return True
    if value.lower() in ("false", "0"):
        return False
    raise ValueError("erwartet true/false oder 1/0")


def load_config():
    def setting(name, default=None, convert=str):
        value = os.environ.get(name, "").strip()
        if not value:
            return default
        try:
            return convert(value)
        except ValueError as error:
            raise MeasurementError(f"Ungültige Einstellung {name}: {error}") from error

    config = Config(
        host=setting("ALPHAESS_HOST", ""),
        port=setting("ALPHAESS_PORT", 502, int),
        unit_id=setting("ALPHAESS_UNIT_ID", 85, int),
        latitude=setting("LATITUDE", convert=float),
        longitude=setting("LONGITUDE", convert=float),
        phases=setting("ALPHAESS_PHASES", (1, 2, 3),
                       lambda text: tuple(int(part.strip()) for part in text.split(","))),
        voltage_scale=setting("ALPHAESS_VOLTAGE_SCALE", 1.0, float),
        send_frequency=setting("ALPHAESS_SEND_FREQUENCY", True, boolean),
        send_grid_power=setting("ALPHAESS_SEND_GRID_POWER", False, boolean),
        grid_power_sign=setting("ALPHAESS_GRID_POWER_SIGN", 1, int),
        send_soc=setting("ALPHAESS_SEND_SOC", False, boolean),
        plant_capacity_kwp=setting("PLANT_CAPACITY_KWP", convert=float),
        battery_capacity_kwh=setting("BATTERY_CAPACITY_KWH", convert=float),
        smartmeter_model=setting("SMARTMETER_MODEL"),
    )
    if not config.host:
        raise MeasurementError("ALPHAESS_HOST muss gesetzt sein.")
    if not 1 <= config.port <= 65535 or not 0 <= config.unit_id <= 255:
        raise MeasurementError("ALPHAESS_PORT: 1–65535; ALPHAESS_UNIT_ID: 0–255.")
    for name, value, limit in (("LATITUDE", config.latitude, 90),
                               ("LONGITUDE", config.longitude, 180)):
        if value is None or not math.isfinite(value) or not -limit <= value <= limit:
            raise MeasurementError(f"{name} muss zwischen {-limit} und {limit} liegen.")
    if (not config.phases or len(set(config.phases)) != len(config.phases)
            or any(phase not in (1, 2, 3) for phase in config.phases)):
        raise MeasurementError("ALPHAESS_PHASES: z. B. 1,2,3 oder 2; keine Duplikate.")
    if config.voltage_scale not in (1.0, 0.1):
        raise MeasurementError("ALPHAESS_VOLTAGE_SCALE muss 1 oder 0.1 sein.")
    if config.grid_power_sign not in (-1, 1):
        raise MeasurementError("ALPHAESS_GRID_POWER_SIGN muss 1 oder -1 sein.")
    for name, value, minimum, maximum in (
            ("PLANT_CAPACITY_KWP", config.plant_capacity_kwp, 0, 1000),
            ("BATTERY_CAPACITY_KWH", config.battery_capacity_kwh, 0, 150)):
        if value is not None and (not math.isfinite(value) or not minimum <= value <= maximum
                                  or (name == "PLANT_CAPACITY_KWP" and value == 0)):
            raise MeasurementError(f"{name} liegt außerhalb des erlaubten Bereichs (siehe README).")
    if config.smartmeter_model is not None and len(config.smartmeter_model) > 120:
        raise MeasurementError("SMARTMETER_MODEL darf maximal 120 Zeichen enthalten.")
    return config


class ModbusClient:
    """Minimaler Modbus-TCP-Client ohne Schreibfunktionen."""

    def __init__(self, host, port, unit_id, timeout=5):
        self.unit_id = unit_id
        self.transaction = 0
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self.sock.settimeout(timeout)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.sock.close()

    def receive(self, count):
        data = bytearray()
        while len(data) < count:
            chunk = self.sock.recv(count - len(data))
            if not chunk:
                raise MeasurementError("Modbus-Verbindung vorzeitig geschlossen.")
            data.extend(chunk)
        return bytes(data)

    def read(self, address, count):
        if not 1 <= count <= 125 or not 0 <= address <= 65536 - count:
            raise MeasurementError("Ungültiger Modbus-Registerbereich.")
        self.transaction = (self.transaction + 1) & 0xFFFF
        self.sock.sendall(struct.pack(">HHHBBHH", self.transaction, 0, 6,
                                      self.unit_id, 3, address, count))
        transaction, protocol, length, unit = struct.unpack(">HHHB", self.receive(7))
        if (transaction != self.transaction or protocol != 0 or unit != self.unit_id
                or not 3 <= length <= 254):
            raise MeasurementError("Ungültiger Modbus-Antwortkopf.")
        pdu = self.receive(length - 1)
        if pdu[0] == 0x83 and len(pdu) == 2:
            raise ModbusException(f"Modbus-Fehler {pdu[1]} bei Register 0x{address:04X}.")
        if pdu[0] != 3 or len(pdu) != 2 + 2 * count or pdu[1] != 2 * count:
            raise MeasurementError("Ungültige Modbus-Funktion oder Registeranzahl.")
        return struct.unpack(f">{count}H", pdu[2:])


def optional_read(client, address, count):
    try:
        return client.read(address, count)
    except ModbusException as error:
        print(f"HINWEIS: Optionale Messwerte entfallen: {error}", file=sys.stderr)
        return None


def collect_payload(config):
    payload = {
        "observed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "latitude": config.latitude,
        "longitude": config.longitude,
        "l1_v": -1,
        "l2_v": -1,
        "l3_v": -1,
        "integration_version": INTEGRATION_VERSION,
    }
    with ModbusClient(config.host, config.port, config.unit_id) as client:
        first, last = min(config.phases), max(config.phases)
        registers = client.read(REG_GRID_VOLTAGE + first - 1, last - first + 1)
        for phase in config.phases:
            raw = registers[phase - first]
            voltage = round(raw * config.voltage_scale, 1)
            # Beide Skalierungen müssen typische Außenleiter-Neutralleiter-Werte liefern.
            # Ein Ausfall einer konfigurierten Phase wird nicht als fehlende Phase kaschiert.
            if raw == 0xFFFF or not 150 <= voltage <= 300:
                raise MeasurementError(
                    f"L{phase}: unplausible Netzzählerspannung {voltage} V (Rohwert {raw}). "
                    "ALPHAESS_VOLTAGE_SCALE und ALPHAESS_PHASES prüfen.")
            payload[f"l{phase}_v"] = voltage
        if config.send_frequency:
            registers = optional_read(client, REG_GRID_FREQUENCY, 1)
            if registers is not None and 4500 <= registers[0] <= 5500:
                payload["grid_frequency_hz"] = round(registers[0] * 0.01, 2)
        if config.send_grid_power:
            registers = optional_read(client, REG_GRID_POWER, 2)
            if registers is not None:
                raw = (registers[0] << 16) | registers[1]
                # Typische Ungültig-Marker nicht als reale Netzleistung senden.
                if raw not in (0x7FFFFFFF, 0x80000000):
                    signed = raw - 0x100000000 if raw & 0x80000000 else raw
                    payload["grid_power_w"] = signed * config.grid_power_sign
        if config.send_soc:
            registers = optional_read(client, REG_BATTERY, 3)
            if (registers is not None and 0 < registers[0] < 0xFFFF
                    and 0 <= registers[2] <= 1000):
                payload["battery_soc_percent"] = round(registers[2] * 0.1, 1)

    for field, value in (("plant_capacity_kwp", config.plant_capacity_kwp),
                         ("battery_capacity", config.battery_capacity_kwh),
                         ("smartmeter_model", config.smartmeter_model)):
        if value is not None:
            payload[field] = value
    return payload


def wait_before_send(latitude, longitude):
    """Bestimmt für denselben Standort in jedem Lauf denselben Sendeversatz."""
    source = f"alphaess:{latitude:.6f},{longitude:.6f}"
    delay = zlib.crc32(source.encode("ascii")) % (MAX_SEND_DELAY_S + 1)
    if delay:
        print(f"Sendeversatz: warte {delay} s, damit nicht alle Quellen gleichzeitig senden.", flush=True)
        time.sleep(delay)


def send_payload(payload):
    request = urllib.request.Request(
        API_URL, data=json.dumps(payload, allow_nan=False).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            status, body = response.status, response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as error:
        raise MeasurementError(
            f"HTTP {error.code}: {error.read().decode('utf-8', errors='replace')}") from error
    if status != 202:
        raise MeasurementError(f"HTTP {status}: {body}")
    print(f"Übertragen ({payload['observed_at']}): "
          f"L1={payload['l1_v']} L2={payload['l2_v']} L3={payload['l3_v']} | HTTP 202: {body}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Messwerte lesen, ohne API-Upload")
    args = parser.parse_args()
    try:
        config = load_config()
        payload = collect_payload(config)
        if args.dry_run:
            print(json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False))
        else:
            wait_before_send(config.latitude, config.longitude)
            send_payload(payload)
    except (MeasurementError, OSError, urllib.error.URLError, http.client.HTTPException) as error:
        print(f"FEHLER: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
