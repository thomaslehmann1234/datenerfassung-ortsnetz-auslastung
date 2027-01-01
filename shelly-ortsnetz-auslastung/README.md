# Ortsnetz-Auslastung für Shelly Pro 3EM

Ein Shelly-Script, das die drei Netzspannungen sowie (abschaltbar) Ströme und Leistung eines Shelly Pro 3EM oder Pro 3EM-400 direkt an die Ortsnetz-Auslastung-API überträgt. Es sendet zum ersten Mal fünf Minuten nach dem Start und danach alle fünf Minuten.

Es gibt keine Cloud-Abhängigkeit, keine lokale Datenhaltung und keine Wiederholungslogik: Ist die API einmal nicht erreichbar, erfolgt der nächste Versuch regulär fünf Minuten später.

## Voraussetzungen

- Shelly **Pro 3EM**, **Pro 3EM-400**, **PlusPlugS / PlugS Gen2+**, **PM1 / PM Mini** mit aktueller Firmware und aktivierter Script-Funktion.
- Der Shelly muss per NTP die korrekte Uhrzeit beziehen; der Server verlangt einen ISO-8601-Zeitstempel.
- Netzanschluss mit Sternpunkt/Neutralleiter, entsprechend dem Einsatzbereich des jeweiligen Shelly-Modells.
- Internetzugriff des Shelly auf `https://www.ortsnetz-auslastung.de`.
- Breitengrad und Längengrad des Messortes.

Der klassische Shelly 3EM (Gen1) kann keine Shelly Scripts ausführen und wird von diesem Repository nicht unterstützt.

## Installation

1. Öffne die Weboberfläche des Shelly und wechsle zu **Scripts**.
2. Erstelle ein neues Script, beispielsweise `ortsnetz-auslastung`.
3. Kopiere den Inhalt vom für den entsprechenden Shelly passenden Script in den Editor.
4. Passe im Block `CONFIG` mindestens `latitude` und `longitude` an, ohne diese beiden Werte sendet das Script nichts. Die API-Adresse kann normalerweise unverändert bleiben. Details weiter unten > Standortkoordinaten finden
5. Speichere das Script, starte es und aktiviere **Run on startup**.

Beim **Shelly Pro EM50** stehen die Einstellungen am Anfang des Scripts ([Anleitung als PDF](pro-EM50-readme.pdf)). `la` (−90 bis 90) und `lo` (−180 bis 180) müssen als Zahlen eingetragen sein. Die Anlagengröße `ca` ist optional und muss größer als 0 und höchstens 1000 kWp sein. Die PV-Prognose für heute (`pp` weiter unten im Script, in kWh) braucht eine gültige Anlagengröße und darf zwischen 0 und 10 kWh je kWp liegen. Die Netzspannung wird auch bei fehlender oder ungültiger Frequenz übertragen. Die Frequenz wird nur im Bereich 45–55 Hz mitgesendet.

### Standortkoordinaten finden

Öffne [OpenStreetMap](https://www.openstreetmap.org/), suche nach deinem Ort oder deiner Adresse und zoome auf den Messort. Ein Rechtsklick auf den gewünschten Punkt zeigt die Koordinaten; über **Adresse anzeigen** > **Intern** lassen sie sich kopieren. Übernimm sie im Dezimalformat in den `CONFIG`-Block, zum Beispiel:

```javascript
latitude: 52.510607,
longitude: 13.389853,
```

Verwende bei Bedarf einen leicht versetzten Punkt, wenn du den exakten Standort nicht übertragen möchtest. Der Ort und die Straße sollten jedoch stimmen. 

## Einphasige Messung (PlusPlug / PlugS / PM1 / PM Mini)
Sollte bekannt sein, an welcher Phase der Shelly angeschlossen ist, kann das jeweilige Script auch entsprechend angepasst werden.

Hierfür in der Funktion `sendMeasurement` bei `let payload` die Angaben wie folgt anpassen:

| Phase L1 | Phase L2 | Phase L3 |
| --- | --- | --- |
| `l1_v: em.voltage,` | `l1_v: -1,` | `l1_v: -1,` |
| `l2_v: -1,` | `l2_v: em.voltage,` | `l2_v: -1,` |
| `l3_v:-1,` | `l3_v: -1,`  | `l3_v: em.voltage,` |

## Übertragene Messwerte

Je nach Script werden `em:0`, `switch:0` oder `PM1:0` ausgelesen:

| Ortsnetz-Wert | Shelly-Wert | Bemwerkung
| --- | --- | --- |
| L1 | `a_voltage` | `voltage` wenn vom Shelly nur L1 gemessen wird |
| L2 | `b_voltage` | `-1` wenn vom Shelly nur L1 gemessen wird |
| L3 | `c_voltage` | `-1` wenn vom Shelly nur L1 gemessen wird |
| Netzfrequenz | `a_freq` | oder `freq` jedoch nur, wenn vom Shelly gemessen |

Es überträgt nur Spannungen zwischen 150 und 300 V. Die Frequenz wird nur gesendet, wenn sie zwischen 45 und 55 Hz liegt.

### Alle Felder des Pro-3EM-Scripts

| Feld | Shelly-Wert | Bemerkung |
| --- | --- | --- |
| `observed_at` | Uhrzeit | Zeitpunkt der Messung |
| `latitude`, `longitude` | | aus `CONFIG` |
| `smartmeter_model`, `integration_version` | | Gerätebezeichnung aus `CONFIG` und Script-Version |
| `l1_v`, `l2_v`, `l3_v` | `a_voltage`, `b_voltage`, `c_voltage` | `-1` für eine Phase ohne gültigen Wert |
| `l1_v_min`, `l1_v_max`, `l1_v_avg` (ebenso L2 und L3) | wie oben | aus Messungen alle 15 Sekunden seit der letzten Übertragung |
| `grid_frequency_hz` | `a_freq`, sonst `b_freq` oder `c_freq` | |
| `l1_a`, `l2_a`, `l3_a` | `a_current`, `b_current`, `c_current` | abschaltbar mit `sendPower` |
| `grid_power_w` | `total_act_power` | Wirkleistung aller Phasen, positiv = Bezug, negativ = Einspeisung; abschaltbar mit `sendPower` |
| `apparent_power_va` | `total_aprt_power` | Scheinleistung aller Phasen; abschaltbar mit `sendPower` |
| `plant_capacity_kwp`, `battery_capacity` | | nur wenn `capacity` oder `battery` in `CONFIG` eingetragen ist |

Die API versteht Ströme und Leistung als Werte des Hausanschlusses. Der Pro 3EM muss sie also direkt am Hausanschluss messen. Misst er etwas anderes, zum Beispiel nur Wechselrichter, Wärmepumpe oder Wallbox, im `CONFIG`-Block `sendPower: false` setzen. Die Spannungen sind davon nicht betroffen.

## Prüfung

Nach dem Start sollte die Shelly-Konsole keine Fehlermeldung ausgeben. Ein Messpunkt erscheint nach der ersten Übertragung in der Ortsnetz-Karte, beim Pro 3EM also fünf Minuten nach dem Start; die Live-Karte kann bis zu 15 Minuten benötigen. Bei HTTP-Fehlern schreibt das Script den Status in die Shelly-Konsole.

## Datenschutz

Übertragen werden Zeitstempel, Koordinaten, Smartmeter-Modell und Script-Version, sowie, je nach Shelly-Modell, die L1/L2/L3-Spannungen und die Netzfrequenz. Die Karte zeigt Koordinaten nur gerastert mit etwa 100 Metern Genauigkeit.

Das Pro-3EM-Script überträgt außerdem Minimum, Maximum und Mittelwert der Spannungen, die Ströme der drei Phasen, die Wirk- und Scheinleistung und, falls eingetragen, Anlagengröße und Speicherkapazität. Aus Strömen und Leistung lässt sich ablesen, wann im Haushalt viel oder wenig verbraucht wird. Wer das nicht möchte, setzt im `CONFIG`-Block `sendPower: false`; dann werden `l1_a`, `l2_a`, `l3_a`, `grid_power_w` und `apparent_power_va` weggelassen. Die Netzleistung erscheint nicht am öffentlichen Messpunkt, weil das Script keine Freigabe (`publish_energy_data`) sendet. Sie fließt aber in die standortübergreifende Statistik ein, siehe [API.md](../API.md#optionale-veröffentlichung-von-batterie--und-netzdaten).

## Quellen

- [Shelly EM-Komponente](https://shelly-api-docs.shelly.cloud/gen2/ComponentsAndServices/EM/)
- [Shelly Scripts](https://shelly-api-docs.shelly.cloud/gen2/Scripts/Overview/)
