# EMU Professional 3/75 TCP/IP

Das Python-Skript liest den dreiphasigen **EMU Professional 3/75 TCP/IP der ersten Generation** am Netzanschlusspunkt per Modbus TCP. Pro Aufruf liest es einmal die Spannungen und Ströme aller drei Phasen, die Netzfrequenz und die gesamte Wirkleistung und sendet die Messung per HTTPS. Grundlage ist die Vorlage von StefanL38 aus [Issue #33](https://github.com/thomaslehmann1234/datenerfassung-ortsnetz-auslastung/issues/33).

## Installation

Voraussetzung sind Python ab 3.10, der Zugang zum Zähler im lokalen Netz (standardmäßig TCP-Port 502) und Internetzugang für den Upload. Im Integrationsordner ausführen:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

In `emu_ortsnetz_sender.py` den Zähler unter `EMU_HOST` und den ungefähren Standort unter `LATITUDE` und `LONGITUDE` eintragen. Der Breitengrad muss zwischen −90 und 90 liegen, der Längengrad zwischen −180 und 180. Ohne gültigen Standort startet die Abfrage nicht. `PLANT_CAPACITY_KWP` bleibt bei unbekannter Anlagengröße auf `None`. Das Skript sendet die Angabe nur bei einem Wert größer als 0 und höchstens 1000 kWp.

## Test und Betrieb

```sh
.venv/bin/python emu_ortsnetz_sender.py --dry-run
```

Der Testlauf liest den Zähler und gibt den JSON-Payload auf stdout aus. Ohne `--dry-run` erfolgt der Upload. Für den Dauerbetrieb einen Aufruf alle fünf Minuten in `crontab -e` eintragen. Beide Pfade an die Installation anpassen:

```cron
2-59/5 * * * * /opt/ortsnetz-emu/.venv/bin/python /opt/ortsnetz-emu/emu_ortsnetz_sender.py
```

Das Skript schreibt ein Tageslog und eine JSONL-Verlaufsdatei neben die Skriptdatei. Dieses Verzeichnis muss für den ausführenden Nutzer beschreibbar sein. Die Dateien enthalten auch den konfigurierten Standort. Für eine begrenzte Aufbewahrung die Dateien lokal rotieren.

## Modbus-Register

Die Vorlage verwendet den Registersatz für die erste Generation. Die Registernummern sind 1-basiert. Das Skript zieht für die Modbus-Adresse jeweils 1 ab und liest mit Funktionscode 03. Der **EMU Professional II** verwendet einen anderen Registersatz. [EMU-Modbus-Handbuch](https://www.emuag.ch/files/manual/Manual_Modbus-TCP-Interface_Professional_EN.pdf)

| Messgröße | Register | Format |
| --- | --- | --- |
| Spannung L1–L3 | 4568, 4569, 4570 | INT16, 0,1 V je Einheit |
| Strom L1–L3 | 4592, 4594, 4596 | INT32, 1 mA je Einheit |
| Wirkleistung gesamt | 4528 | INT32, W |
| Netzfrequenz | 4627 | INT16, 0,1 Hz je Einheit |

Positive Wirkleistung bedeutet Bezug, negative Einspeisung. Bei drei gültigen Stromwerten berechnet das Skript zusätzlich die Summe `U × I` als Scheinleistung und bei vorhandener Wirkleistung daraus den Betrag des Leistungsfaktors. Den EMU-Ersatzwert für nicht verfügbare Register lässt das Skript bei optionalen Feldern weg. Fehlt eine der drei Spannungen, wird kein Payload gesendet. Details zu den Feldern stehen in der [API-Beschreibung](../API.md).

Die automatisierten Tests laufen ohne Zähler, Internet und zusätzliche Python-Pakete:

```sh
python3 test_emu_ortsnetz_sender.py
```
