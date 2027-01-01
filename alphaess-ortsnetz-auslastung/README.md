# AlphaESS → Ortsnetz-Auslastung

AlphaESS kann auf zwei Wegen teilnehmen: über bereits vorhandene Netzzähler-Sensoren in Home Assistant oder mit dem eigenständigen Python-Script dieses Ordners über Modbus TCP.

**Stand: experimentelle Erweiterung.** Registerbelegung und Skalierung sind anhand der unten verlinkten Quellen umgesetzt; die Tests verwenden synthetische Register und einen lokalen Modbus-Testserver. Eine Prüfung an einer realen AlphaESS-Anlage steht noch aus. Modellname allein ist keine Kompatibilitätszusage: Firmware und angeschlossener Netzzähler müssen die benötigten Register tatsächlich liefern.

## 1. Teilnahme mit vorhandenem Home Assistant

Wer AlphaESS bereits lokal eingebunden hat, verwendet die bestehende [Ortsnetz-Auslastung-Integration](https://github.com/thomaslehmann1234/ha_ortsnetz_auslastung). Ein zweiter Modbus-Client ist dafür nicht erforderlich.

1. In HACS nach **Ortsnetz-Auslastung** suchen, herunterladen und Home Assistant neu starten.
2. Unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** die Integration einrichten.
3. Als API-Adresse `https://www.ortsnetz-auslastung.de` verwenden und die vorhandenen Netzzähler-Sensoren zuordnen.

Beispiele der Standard-Entitätsnamen aus der [Hillview-Lodge-Konfiguration](https://projects.hillviewlodge.ie/alphaess/); eigene Namen können abweichen:

| Feld der Ortsnetz-Integration | AlphaESS-Entität / Einstellung | Herkunft |
| --- | --- | --- |
| Sensor L1 | `sensor.alphaess_voltage_phase_a_grid` | Netzzähler, Register `0x0014` |
| Sensor L2 | `sensor.alphaess_voltage_phase_b_grid` | Netzzähler, Register `0x0015` |
| Sensor L3 | `sensor.alphaess_voltage_phase_c_grid` | Netzzähler, Register `0x0016` |
| Netzfrequenz, optional | Vorhandener Frequenzsensor **des Netzzählers**, sonst leer lassen | Register `0x001A` |
| Batterie-Ladezustand / SOC, optional | `sensor.alphaess_soc_battery` | Register `0x0102` |
| Netzleistung gesamt, optional | `sensor.alphaess_power_grid` | Register `0x0021`/`0x0022`; Vorzeichen kontrollieren |
| Smartmeter Hersteller / Typ, optional | Tatsächlichen Hersteller und Typ des Netzzählers eintragen | Typenschild; kein erfundener Modellname |
| Anlagengröße / Batteriekapazität, optional | Tatsächliche kWp / nutzbare kWh | Keine geschätzten Werte |

Die Spannungen müssen zum Netzzähler am Hausanschluss gehören. PV-Meter-, Wechselrichter- und Backup-/USV-Spannungen sind dafür kein Ersatz. In Hillviews Standardkonfiguration heißt der vorhandene Frequenzsensor `sensor.alphaess_inverter_grid_frequency`: Er liest `0x041C` am Wechselrichter und ist **kein Netzzähler-Frequenzsensor**. Das optionale Frequenzfeld zunächst leer lassen, wenn nur dieser Sensor existiert.

Bei Bedarf kann dieser zusätzliche Sensor in die **bestehende `sensors:`-Liste des AlphaESS-Modbus-Hubs** aufgenommen werden, sofern `0x001A` vom eigenen Modell unterstützt wird:

```yaml
- name: AlphaESS Grid Meter Frequency
  unique_id: alphaess_grid_meter_frequency
  slave: !secret alphaess_modbus_slaveId
  address: 0x001A
  input_type: holding
  data_type: uint16
  unit_of_measurement: Hz
  device_class: frequency
  state_class: measurement
  scale: 0.01
  precision: 2
  scan_interval: 30
```

Danach ist der Standardname `sensor.alphaess_grid_meter_frequency`. Keinen zusätzlichen Modbus-Hub für denselben Wechselrichter anlegen. Bei einer über die Oberfläche konfigurierten AlphaESS-Integration deren vorhandene Sensoren bzw. Erweiterungsmöglichkeiten verwenden.

**Einphasiger Wechselrichter und dreiphasiger Hausanschluss sind verschiedene Dinge.** Liefert der Netzzähler alle drei Spannungen, alle drei auswählen. Nur tatsächlich nicht gemessene Phasen in der Ortsnetz-Integration leer lassen oder auf `-1` setzen; eine ausgefallene konfigurierte Phase nicht einfach ausschließen.

Die bestehende HACS-Integration sendet nach dem Start und danach alle fünf Minuten. Sie liest nur die ausgewählten HA-Sensoren. Für die Netzleistung gilt **Bezug positiv, Einspeisung negativ**. Bei abweichender Quelle vor der Auswahl umrechnen. Koordinaten vor dem Speichern kontrollieren: Sie werden an den Projektserver übertragen; die öffentliche Kartenrasterung rundet nicht den gesendeten Standort.

## 2. Eigenständiges Modbus-TCP-Script

[`ortsnetz_alphaess.py`](ortsnetz_alphaess.py) liest ausschließlich Holding Register mit **Funktion 03**. Jeder Aufruf liest eine Messung und sendet sie einmal über HTTPS. Es werden keine Register geschrieben und keine Lade-/Entladeempfehlungen ausgeführt. Home Assistant, AlphaESS-Cloud-Zugang und ein API-Schlüssel sind für diesen Weg nicht erforderlich.

Voraussetzungen:

- Python ab 3.8; ausschließlich Standardbibliothek, kein `pip install` nötig.
- Erreichbare Modbus-TCP-Schnittstelle des AlphaESS-Systems oder eines geeigneten Gateways, üblicherweise Port `502`, Unit-ID `85`; tatsächliche Einstellungen verwenden.
- Ein Netzzähler am Hausanschluss, dessen Spannungen über die AlphaESS-Register verfügbar sind.
- Ein dauerhaft laufender Rechner mit Internet und korrekter Systemzeit, für den regelmäßigen Aufruf z. B. cron.

Wer bereits Home Assistant nutzt, sollte Weg 1 wählen. Einige AlphaESS-Systeme erlauben nur eine Modbus-Verbindung; weitere Clients gegebenenfalls über einen bereits vorhandenen Modbus-Proxy anschließen. Den Python-Uploader und die HACS-Integration nicht parallel für denselben Messpunkt senden lassen.

### Register und Skalierung

Alle Adressen sind **nullbasierte Holding-Registeradressen**; es wird kein Offset von 1 oder 40001 addiert. 32-Bit-Werte werden mit dem höherwertigen Wort zuerst gelesen.

| Register | Messwert | Skalierung | API-Feld |
| --- | --- | --- | --- |
| `0x0014`–`0x0016` (20–22) | Spannung des Netzzählers A/B/C | Üblicherweise 1 V/Bit; B3/B3-PLUS laut Hillview 0,1 V/Bit | `l1_v`, `l2_v`, `l3_v` |
| `0x001A` (26) | Netzfrequenz des Netzzählers | 0,01 Hz/Bit | `grid_frequency_hz` |
| `0x0021`–`0x0022` (33–34) | Gesamtwirkleistung am Hausanschluss, int32 | 1 W/Bit | `grid_power_w`, nur nach Aktivierung |
| `0x0100`–`0x0102` (256–258) | Batteriespannung, Strom, SOC | SOC 0,1 %/Bit; Spannung zur Erkennung einer Batterie | `battery_soc_percent`, nur nach Aktivierung |

Die Spannungen werden mit `ALPHAESS_VOLTAGE_SCALE` ausdrücklich skaliert. Standard `1`; für passende B3-/B3-PLUS-Systeme `0.1` einstellen. Es gibt kein automatisches Umschalten zwischen Messquellen oder Skalierungen. Die Werte im Testlauf mit den Netzzählerwerten der Anlage vergleichen.

### Konfiguration

Die Einstellungen werden über Umgebungsvariablen gesetzt. Zahlen verwenden einen Dezimalpunkt. Nicht gesetzte oder leere optionale Angaben werden weggelassen.

| Variable | Standard | Bedeutung |
| --- | --- | --- |
| `ALPHAESS_HOST` | Pflicht | Host/IP des Wechselrichters oder Modbus-Proxys |
| `LATITUDE`, `LONGITUDE` | Pflicht | Gewählter Standort, −90…90 bzw. −180…180 |
| `ALPHAESS_PORT` | `502` | TCP-Port, 1…65535 |
| `ALPHAESS_UNIT_ID` | `85` | Tatsächliche Unit-ID, 0…255 |
| `ALPHAESS_PHASES` | `1,2,3` | Gemessene Hausphasen; z. B. `2` für ausschließlich L2, `1,3` für L1 und L3 |
| `ALPHAESS_VOLTAGE_SCALE` | `1` | V/Bit: `1` oder `0.1` |
| `ALPHAESS_SEND_FREQUENCY` | `true` | Netzzählerfrequenz abfragen; bei nicht unterstütztem Register oder ungültigem Wert entfällt sie |
| `ALPHAESS_SEND_GRID_POWER` | `false` | Gesamtwirkleistung zusätzlich lesen und senden |
| `ALPHAESS_GRID_POWER_SIGN` | `1` | Mit `-1` die Netzleistung invertieren, falls am eigenen Gerät erforderlich |
| `ALPHAESS_SEND_SOC` | `false` | Batterie-SOC zusätzlich lesen und senden |
| `PLANT_CAPACITY_KWP` | leer | Installierte PV-Leistung, größer 0 bis 1000 kWp |
| `BATTERY_CAPACITY_KWH` | leer | Nutzbare Kapazität, 0 bis einschließlich 150 kWh; kein aktueller Energieinhalt |
| `SMARTMETER_MODEL` | leer | Tatsächlicher Hersteller/Typ des Netzzählers, maximal 120 Zeichen |

Boolesche Einstellungen akzeptieren `true`/`false` oder `1`/`0`. Netzleistung und SOC bleiben ohne Aktivierung aus. Das Zählermodell und die nutzbare Kapazität werden nicht aus unbekannten Registerwerten abgeleitet. Die Option für Netzleistung nur aktivieren, wenn `0x0021` die **Gesamtleistung aller Hausphasen** liefert und die Richtung bei Bezug/Einspeisung geprüft ist.

### Installation und Testlauf

```bash
sudo mkdir -p /opt/ortsnetz-alphaess
sudo cp ortsnetz_alphaess.py /opt/ortsnetz-alphaess/
```

Beispielwerte durch die eigenen Einstellungen ersetzen:

```bash
export ALPHAESS_HOST=192.0.2.10
export LATITUDE=52.52
export LONGITUDE=13.40
python3 /opt/ortsnetz-alphaess/ortsnetz_alphaess.py --dry-run
```

`--dry-run` verbindet sich mit dem Gerät und gibt ausschließlich den JSON-Payload aus; es erfolgt kein API-Upload. Ein synthetisches Beispiel für einen dreiphasigen Netzzähler:

```json
{
  "observed_at": "2026-11-29T10:00:00Z",
  "latitude": 52.52,
  "longitude": 13.4,
  "l1_v": 245.0,
  "l2_v": 232.0,
  "l3_v": 230.0,
  "integration_version": "alphaess-0.1.2",
  "grid_frequency_hz": 50.01
}
```

Für die Prüfung an einer realen Anlage:

1. Alle gemessenen Spannungen im Testlauf mit den **Netzzählerwerten** der Anlage vergleichen; insbesondere Skalierung, Phasenzuordnung und Verfügbarkeit prüfen.
2. Falls gewünscht SOC sowie Netzleistung aktivieren und vergleichen. Beim Netzbezug muss die Netzleistung positiv, bei Einspeisung negativ sein. SOC von 0 % ist zulässig.
3. Einmal ohne `--dry-run` senden; `HTTP 202` bestätigt die Annahme. Erst danach den regelmäßigen Betrieb einrichten.
4. Für eine Kompatibilitätsmeldung Modell, Firmware, Zählertyp, Unit-ID und verwendete Skalierung nennen. Vor dem Teilen von Testausgaben die Koordinaten entfernen oder vergröbern.

### Regelmäßiger Betrieb

In `crontab -e` einen Aufruf alle fünf Minuten eintragen; hier ebenfalls die eigenen Werte verwenden:

```cron
*/5 * * * * ALPHAESS_HOST=192.0.2.10 LATITUDE=52.52 LONGITUDE=13.40 /usr/bin/python3 /opt/ortsnetz-alphaess/ortsnetz_alphaess.py >> /tmp/ortsnetz-alphaess.log 2>&1
```

Zusätzliche Einstellungen, etwa `ALPHAESS_PORT=1502` für einen Proxy oder `ALPHAESS_VOLTAGE_SCALE=0.1`, genauso vor den Aufruf setzen. Das Script selbst startet keinen Timer. Vor dem Senden wartet es bis zu 60 Sekunden. Der aus dem Standort berechnete Versatz bleibt über die Aufrufe hinweg gleich (`MAX_SEND_DELAY_S` im Script, `0` = aus). Ein manueller Upload und cron dürfen nicht gleichzeitig für dieselbe Messung laufen.

### Fehlerbehandlung und Grenzen

- Gemessene Spannungen müssen zwischen 150 und 300 V liegen. `0`, `65535`, falsche Skalierungen und ungültige Werte einer **konfigurierten** Phase verwerfen die gesamte Messung. Nur ausdrücklich nicht konfigurierte Phasen werden mit `-1` gesendet.
- Eine Modbus-Fehlerantwort auf ein optionales Register lässt dieses Feld entfallen. Verbindungsfehler, Timeouts und fehlerhafte Telegramme verwerfen die Messung. Es wird kein letzter Messwert zwischengespeichert oder erneut verwendet.
- Netzfrequenz außerhalb von 45…55 Hz, ungültiger SOC und fehlende Batteriespannung führen zum Weglassen des jeweiligen optionalen Felds. Gültige Nullen bei SOC, Kapazität und Netzleistung bleiben erhalten. `grid_power_w = -1` bleibt eine reale Einspeisung von 1 W.
- Modbus liefert für diese Register keinen Messzeitstempel und keinen hier verlässlich nutzbaren Aktualitätsnachweis des Netzzählers. Ein vom Wechselrichter eingefrorener plausibler Wert kann deshalb nicht sicher erkannt werden. Den Zeitpunkt `observed_at` setzt das Script beim Abruf aus der Systemzeit.
- Es werden Einzelmessungen gesendet. Fünf-Minuten-Minimum, -Maximum und -Durchschnitt sowie PV-Prognosen werden in dieser ersten Version nicht berechnet.
- Bei Konfigurations-, Mess- oder Übertragungsfehlern endet das Script mit Exit-Code 1 und einer Fehlermeldung. Es wiederholt keine Uploads unmittelbar, auch nicht bei HTTP `403` oder `422`. Der nächste reguläre cron-Aufruf folgt nach fünf Minuten.

Übertragen werden nur Zeitstempel, die konfigurierten Koordinaten, die Spannungen, die Integrationsversion sowie die aktivierten/verfügbaren optionalen Felder. Seriennummern, interne IP-Adressen, Zugangsdaten und Energiezählerstände gehören nicht zum Payload. Die API-Antwort wird ausgegeben, steuert aber weder Speicher noch Wechselrichter.

## Tests und Quellen

Die Tests benötigen keine Anlage und senden keine Daten an den Projektserver:

```bash
python3 alphaess-ortsnetz-auslastung/test_ortsnetz_alphaess.py
```

- [API-Beschreibung](../API.md)
- [AlphaESS: Household Modbus Register Parameter List, Kopie bei Hillview Lodge](https://projects.hillviewlodge.ie/_alphaess/AlphaESS-HouseholdModbusRegisterParameterList.pdf), Netzzähler auf Seiten 1–2 und Batterie auf Seite 5
- [Hillview Lodge: Anleitung, Modbus-Verbindungsdaten und Modellhinweise](https://projects.hillviewlodge.ie/alphaess/)
- [Hillview Lodge: aktuelle YAML-Konfiguration](https://projects.hillviewlodge.ie/_alphaess/integration_alpha_ess.yaml), insbesondere `AlphaESS Voltage Phase A/B/C Grid` und die Skalierungshinweise für B3/B3-PLUS
- [Ortsnetz-Auslastung für Home Assistant](https://github.com/thomaslehmann1234/ha_ortsnetz_auslastung)
