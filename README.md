# Datenerfassung für Ortsnetz-Auslastung

Dieses Repository bündelt Integrationen, die lokale Netzspannungsmessungen an die API von [ortsnetz-auslastung.de](https://www.ortsnetz-auslastung.de/) senden. Sie übertragen Spannungswerte, einen Zeitstempel und einen ungefähren Standort. Es ist kein API-Schlüssel erforderlich.

## Schnellnavigation

- [Shelly Pro 3EM und Pro EM50](#shelly-pro-3em-und-pro-em50)
- [Shelly Pro 3EM (Docker)](#shelly-pro-3em-docker)
- [Energy2Shelly_ESP (Community)](#energy2shelly_esp-community)
- [SMA Sunny Home Manager 2.0 und Energy Meter](#sma-sunny-home-manager-20-und-energy-meter)
- [Tasmota SML-Lesekopf](#tasmota-sml-lesekopf)
- [Home Assistant](#home-assistant)
- [ioBroker-Adapter (Community)](#iobroker-adapter-community)
- [ioBroker](#iobroker)
- [EcoFlow Smart Meter (ioBroker)](#ecoflow-smart-meter-iobroker)
- [FHEM](#fhem)
- [MQTT](#mqtt)
- [evcc](#evcc)
- [Victron GX](#victron-gx)
- [Victron GX Node-RED](#victron-gx-node-red)
- [Victron GX Extern](#victron-gx-extern)
- [Carlo Gavazzi EM24 (Community)](#carlo-gavazzi-em24-community)
- [Volkszähler](#volkszähler)
- [KOSTAL KSEM](#kostal-ksem)
- [openHAB](#openhab)
- [Symcon](#symcon)
- [Fronius](#fronius)
- [GoodWe](#goodwe)
- [AlphaESS](#alphaess)
- [EMU Professional 3/75 TCP/IP](#emu-professional-375-tcpip)
- [Siemens PAC Energiemessgeräte](#siemens-pac-energiemessgeräte)
- [USV mit NUT](#usv-mit-nut)
- [WeeWX](#weewx)
- [smartWB Wallbox](#smartwb-wallbox)
- [E3DC](#e3dc)
- [Loxone Miniserver](#loxone-miniserver)
- [OpenEMS](#openems)
- [Gemeinsame Eigenschaften](#gemeinsame-eigenschaften)
- [API](#api)
- [Koordinaten](#koordinaten)

## Integrationen

| Integration | Datenquelle | Laufzeit | Übertragung | Geeignet für |
| --- | --- | --- | --- | --- |
| [Shelly Pro 3EM und Pro EM50](#shelly-pro-3em-und-pro-em50) | Direkte Spannungsmessung | Shelly Script | HTTPS | Shelly-Installationen |
| [Shelly Pro 3EM (Docker)](#shelly-pro-3em-docker) | Lokale RPC-Abfrage (`EM.GetStatus`) | Python / Docker | HTTPS | Shelly Pro 3EM, wenn das Script nicht auf dem Shelly laufen soll |
| [Energy2Shelly_ESP (Community)](#energy2shelly_esp-community) | Unterstützte Quellen mit gemessenen Phasenspannungen | ESP8266 / ESP32-Firmware | HTTPS | Dreiphasige Anlagen mit Energy2Shelly_ESP |
| [SMA Sunny Home Manager 2.0 und Energy Meter](#sma-sunny-home-manager-20-und-energy-meter) | Speedwire-Multicast (EMETER-Protokoll) | Python / systemd / Docker / TrueNAS SCALE | HTTPS | SMA-Anlagen mit Sunny Home Manager 2.0 oder Energy Meter |
| [Tasmota SML-Lesekopf](#tasmota-sml-lesekopf) | Optische Smart-Meter-Schnittstelle | ESP32 / Tasmota Script | HTTPS / WebQuery | SML-fähige Stromzähler |
| [Home Assistant](#home-assistant) | Vorhandene Spannungssensoren | Home Assistant / HACS | HTTPS | Home-Assistant-Installationen |
| [ioBroker-Adapter (Community)](#iobroker-adapter-community) | Vorhandene Datenpunkte (Spannung, optional Frequenz, Ströme, Netzleistung, Akku, PV-Prognose) | ioBroker-Adapter (npm / Latest-Repository) | HTTPS | ioBroker-Installationen ohne eigenes Script |
| [ioBroker](#iobroker) | Vorhandene Spannungsdatenpunkte | ioBroker JavaScript | HTTPS | ioBroker-Installationen |
| [EcoFlow Smart Meter (ioBroker)](#ecoflow-smart-meter-iobroker) | EcoFlow Smart Meter über die EcoFlow-Cloud | ioBroker JavaScript | HTTPS | EcoFlow Smart Meter mit ioBroker.ecoflow-mqtt |
| [FHEM](#fhem) | Vorhandene Spannungs-Readings | FHEM `at` (Perl) | HTTPS | FHEM-Installationen |
| [MQTT](#mqtt) | MQTT-Topics | Node.js / Docker | HTTPS | Smart-Meter-Gateways mit MQTT und EVCC |
| [evcc](#evcc) | Shelly Gen2/3 oder Modbus TCP | Python / cron | HTTPS | evcc-Installationen mit direktem Zählerzugriff |
| [Victron GX](#victron-gx) | VE.Bus oder Netzzähler über D-Bus | Python / Venus OS | HTTPS | Victron GX-Geräte |
| [Victron GX Node-RED](#victron-gx-node-red) | VE.Bus oder Netzzähler über Victron-Nodes | Node-RED / Venus OS Large | HTTPS | Victron GX-Geräte mit Node-RED |
| [Victron GX Extern](#victron-gx-extern) | MQTT-Broker des Cerbo GX | PHP / systemd | HTTPS | Victron GX-Geräte, wenn das Script nicht auf dem GX laufen soll |
| [Carlo Gavazzi EM24 (Community)](#carlo-gavazzi-em24-community) | EM24 über mbmd / MQTT | Python / Linux / systemd | HTTPS | EM24-Installationen mit mbmd und MQTT |
| [Volkszähler](#volkszähler) | Volkszähler-Middleware | Python / cron | HTTPS | Smart Meter mit Volkszähler |
| [KOSTAL KSEM](#kostal-ksem) | KOSTAL Smart Energy Meter | Node-RED / Modbus | HTTPS | KSEM mit Node-RED |
| [openHAB](#openhab) | Vorhandene Smart-Meter-Items | openHAB 4+ / JavaScript | HTTPS | openHAB-Installationen |
| [Symcon](#symcon) | Vorhandene Spannungsvariablen | Symcon-Modul (PHP) | HTTPS | Symcon-Installationen |
| [Fronius](#fronius) | Fronius Smart Meter über die Solar API | Python / cron | HTTPS | Fronius-Wechselrichter mit Smart Meter |
| [GoodWe](#goodwe) | GoodWe Smart Meter über Modbus TCP | Python / cron | HTTPS | GoodWe-Hybridwechselrichter (ET-Plattform) mit Smart Meter |
| [AlphaESS](#alphaess) | Netzzähler über AlphaESS-Modbus TCP oder vorhandene HA-Sensoren | Python / cron oder Home Assistant / HACS | HTTPS | AlphaESS mit verfügbaren Netzzähler-Spannungen; experimenteller Modbus-Adapter |
| [EMU Professional 3/75 TCP/IP](#emu-professional-375-tcpip) | Modbus TCP am Netzzähler | Python / cron | HTTPS | EMU Professional TCP/IP der ersten Generation |
| [Siemens PAC Energiemessgeräte](#siemens-pac-energiemessgeräte) | REST-API des Messgeräts | Node.js / Docker | HTTPS | Siemens PAC 4200/4220 und ähnliche Energiemessgeräte |
| [USV mit NUT](#usv-mit-nut) | USV-Eingangsspannung über NUT | Shell / cron | HTTPS | NUT-kompatible einphasige USVs |
| [WeeWX](#weewx) | Vorhandene Sensoren | Python / systemd | HTTPS | WeeWX mit Zusatzmodul
| [smartWB Wallbox](#smartwb-wallbox) | HTTP-API der Wallbox (Spannungen L1–L3) | Python / cron / systemd-Timer | HTTPS | smartWB / EVSE-WiFi 2.0 mit Stromzähler |
| [E3DC](#e3dc) | RSCP | Python / cron / systemd-Timer | HTTPS | E3/DC Hauskraftwerk: Spannung, Frequenz, Netzleistung, SOC |
| [Loxone Miniserver](#loxone-miniserver) | Vorhandene Bausteine über den Webservice (`/jdev/sps/io`) | Python / systemd / cron | HTTPS | Loxone-Installationen mit Spannungswerten, z. B. aus Modbus-Zählern oder Wechselrichtern |
| [OpenEMS](#openems) | Netzzähler der Anlage (Spannungen, Frequenz, Netzleistung, Phasenströme) | OpenEMS Edge (Java / OSGi) | HTTPS | OpenEMS-Installationen mit Netzzähler |

## Shelly Pro 3EM und Pro EM50

Die Skripte für Shelly Pro 3EM und Pro 3EM-400 sammeln nach dem Start fünf Minuten lang Messwerte, bevor sie erstmals senden. Das Skript für den Pro EM50 sendet direkt nach dem Start. Danach senden alle drei Varianten alle fünf Minuten. Der einphasige Pro EM50 kennzeichnet nicht gemessene Phasen L2 und L3 mit `-1`.

- Ordner: [`shelly-ortsnetz-auslastung`](shelly-ortsnetz-auslastung)
- Voraussetzungen: unterstütztes Shelly-Gerät, Shelly Scripting, NTP und Internetzugang
- Skripte: [`pro-3EM-ortsnetz-auslastung.js`](shelly-ortsnetz-auslastung/pro-3EM-ortsnetz-auslastung.js) und [`pro-EM50-ortsnetz-auslastung.js`](shelly-ortsnetz-auslastung/pro-EM50-ortsnetz-auslastung.js)
- Weitere einphasige Geräte: [`PMmini-ortznetz-auslastung.js`](shelly-ortsnetz-auslastung/PMmini-ortznetz-auslastung.js) (PM Mini), [`plugs-gen3-ortsnetz-auslastung.js`](shelly-ortsnetz-auslastung/plugs-gen3-ortsnetz-auslastung.js) (Plug S) und [Shelly 1PM Mini Gen3](shelly-1pm-mini-gen3-ortsnetz-auslastung/README.md)
- Anleitung: [Shelly-README](shelly-ortsnetz-auslastung/README.md)

Vor dem Aktivieren Breitengrad und Längengrad konfigurieren.

## Shelly Pro 3EM (Docker)

Der Docker-Container fragt einen Shelly Pro 3EM oder Pro 3EM-400 lokal über die RPC-Schnittstelle ab und sendet sofort nach dem Start und danach alle fünf Minuten. Zusätzlich überträgt er Minimum, Maximum und Mittelwert der Spannungen aus Abfragen im 15-Sekunden-Takt. Ist der Shelly oder die API nicht erreichbar, wird die Messung verworfen.

- Ordner: [`shelly-docker-ortsnetz-auslastung`](shelly-docker-ortsnetz-auslastung)
- Script: [`ortsnetz-shelly.py`](shelly-docker-ortsnetz-auslastung/ortsnetz-shelly.py)
- Voraussetzungen: Docker (oder Python ab 3.8), Shelly Pro 3EM ohne aktivierte Authentifizierung im selben Netz und Internetzugang

Installation und Umgebungsvariablen stehen in der [Shelly-Docker-README](shelly-docker-ortsnetz-auslastung/README.md).

## Energy2Shelly_ESP (Community)

[Energy2Shelly_ESP](https://github.com/TheRealMoeder/Energy2Shelly_ESP) ist eine externe Firmware für ESP8266 und ESP32, die einen Shelly Pro 3EM mit Daten verschiedener Zählerquellen emuliert. Sie kann gemessene Phasenspannungen und die Netzfrequenz direkt an die Ortsnetz-Auslastung-API senden. Ein physischer Shelly oder ein separates Erfassungsscript ist dafür nicht erforderlich.

- Einrichtung: Unter **Ortsnetzauslastung** Breiten- und Längengrad eintragen und **Publish period** auf **300 Sekunden** setzen; `0` deaktiviert die Übertragung.
- Voraussetzungen: ein unterstütztes ESP-Gerät, Internetzugang und eine Quelle mit tatsächlich gemessenen Netzspannungen. Ersatzwerte des Emulators sind keine Messwerte.
- Aktuelle Einschränkungen: Die Übertragung erfordert den dreiphasigen Modus. Auf ESP32 wird eine fehlende gültige Frequenz derzeit als `0 Hz` übertragen; dadurch wird die gesamte Messung mit HTTP 422 abgelehnt. Bis zur Korrektur im externen Projekt eine Quelle mit gültiger gemessener Frequenz verwenden.
- Nur eine Datenerfassung pro Messpunkt aktivieren.
- Installation und unterstützte Quellen stehen in der [README des Projekts](https://github.com/TheRealMoeder/Energy2Shelly_ESP#readme).

## SMA Sunny Home Manager 2.0 und Energy Meter

Das Python-Script empfängt die Speedwire-Multicast-Telegramme des Sunny Home Manager 2.0 oder SMA Energy Meter direkt aus dem lokalen Netz und dekodiert L1, L2, L3 sowie die Netzfrequenz, sofern vorhanden. Es läuft auf einem dauerhaft eingeschalteten Rechner und benötigt keinen Sunny-Portal-Zugang zum Auslesen. Im Dauerbetrieb sendet es zusätzlich Minimum, Maximum und Mittelwert der Spannungen über das 5-Minuten-Intervall. Liefert der Zähler keine Netzfrequenz (Energy Meter), kann sie optional aus einer externen Quelle kommen, z. B. einer sonnenBatterie.

- Ordner: [`sma-shm2-ortsnetz-auslastung`](sma-shm2-ortsnetz-auslastung)
- Script: [`ortsnetz-sma-shm2.py`](sma-shm2-ortsnetz-auslastung/ortsnetz-sma-shm2.py)
- Voraussetzungen: Linux-Rechner mit Python ab 3.8 im selben Layer-2-Netz wie der Zähler und Internetzugang

Ohne eigens eingerichtete Weiterleitung bleibt Multicast im lokalen Netz; bei mehreren Interfaces die Interface-IP im Zähler-Netz konfigurieren. Empfang zuerst mit `--dry-run` prüfen. Details stehen in der [SMA-README](sma-shm2-ortsnetz-auslastung/README.md). Für TrueNAS SCALE gibt es dort eine Anleitung als Custom App ohne eigenes Image: [TrueNAS SCALE (Custom App)](sma-shm2-ortsnetz-auslastung/README.md#truenas-scale-custom-app).

## Tasmota SML-Lesekopf

Ein ESP32 mit optischem Lesekopf dekodiert SML-Telegramme des Stromzählers und sendet L1, L2, L3 sowie optional die Frequenz per WebQuery.

- Ordner: [`tasmota-ortsnetz-auslastung`](tasmota-ortsnetz-auslastung)
- Voraussetzungen: ESP32 für HTTPS, Tasmota mit `USE_SCRIPT` und `USE_SML_M` sowie eine freigeschaltete Info-Schnittstelle des Zählers
- Anleitung: [Tasmota-README](tasmota-ortsnetz-auslastung/README.md)

GPIO, Baudrate und OBIS-Codes hängen vom Zählermodell ab.

## Home Assistant

Die HACS-Integration überträgt drei ausgewählte Spannungssensoren sowie optional Frequenz- und PV-Daten.

- Repository: [ha_ortsnetz_auslastung](https://github.com/thomaslehmann1234/ha_ortsnetz_auslastung)
- Voraussetzungen: Home Assistant und HACS
- Ohne HACS: [Automation mit Bordmitteln (YAML)](ha-ortsnetz-auslastung/readme.md)

## ioBroker-Adapter (Community)

Der Adapter `iobroker.ortsnetz-auslastung` wird wie jeder andere ioBroker-Adapter installiert und über eine eigene Konfigurationsseite eingerichtet. Ein Script ist nicht nötig. Er sucht passende Zähler-Datenpunkte selbst (z. B. Tibber Pulse, smartmeter, Shelly), sendet alle fünf Minuten die Spannungen L1–L3 mit Minimum, Maximum und Mittelwert sowie optional Frequenz, Ströme, Netzleistung, Akkustand und PV-Prognose. Die Antworten der API (Ampel je Phase, Speicherempfehlung, Redispatch im Umkreis) legt er als Datenpunkte für Scripts und Visualisierungen ab.

- Repository: [Schimi1983/ioBroker.ortsnetz-auslastung](https://github.com/Schimi1983/ioBroker.ortsnetz-auslastung)
- Installation: ioBroker-Admin → Adapter → „Ortsnetz-Auslastung“ (Latest-Repository) oder `iob url iobroker.ortsnetz-auslastung`
- Voraussetzungen: ioBroker mit js-controller ab 6.0.11, Admin ab 7.6.20 und Node.js ab 22, ein Zähler-Adapter mit Spannungsdatenpunkten
- Anleitung: [Deutsche README](https://github.com/Schimi1983/ioBroker.ortsnetz-auslastung/blob/main/doc/de/README.md), Fragen und Tests im [ioBroker-Forum](https://forum.iobroker.net/topic/86068)
- Nur eine Datenerfassung pro Messpunkt aktivieren; wer den Adapter nutzt, deaktiviert das Script aus [ioBroker](#iobroker).

Community-Projekt, keine offizielle Integration. Fehler und Wünsche bitte als [Issue im Adapter-Repository](https://github.com/Schimi1983/ioBroker.ortsnetz-auslastung/issues) melden.

## ioBroker

Das Script für den JavaScript-Adapter liest einen bis drei konfigurierte Spannungsdatenpunkte und optional Frequenz und PV-Prognose.

- Ordner: [`iobroker-ortsnetz-auslastung`](iobroker-ortsnetz-auslastung)
- Voraussetzung: `ioBroker.javascript` ab Version 7.9.2
- Anleitung: [ioBroker-README](iobroker-ortsnetz-auslastung/README.md)

Das Script verwendet den eingebauten Helfer `httpPost` und benötigt keine zusätzliche npm-Abhängigkeit.

## EcoFlow Smart Meter (ioBroker)

Das Script für den ioBroker-JavaScript-Adapter liest die Phasenspannungen L1–L3 eines EcoFlow Smart Meters aus dem Adapter `ecoflow-mqtt` und sendet zusätzlich Minimum, Maximum und Mittelwert über das 5-Minuten-Intervall. Außerdem wird die Netzleistung am Hausanschluss übertragen (abschaltbar).

- Ordner: [`ecoflow-ortsnetz-auslastung`](ecoflow-ortsnetz-auslastung)
- Voraussetzungen: `ioBroker.javascript` ab Version 7.9.2 und [ioBroker.ecoflow-mqtt](https://github.com/foxthefox/ioBroker.ecoflow-mqtt) mit eingerichtetem Smart Meter
- Anleitung: [EcoFlow-README](ecoflow-ortsnetz-auslastung/README.md)

## FHEM

Ein einzelnes FHEM-`at` liest drei vorhandene Spannungs-Readings und optional die Netzfrequenz und sendet sie alle fünf Minuten. Die Antwort der API (Ampel, Speicherladeempfehlung, Redispatch) steht anschließend als Readings zur Verfügung.

- Ordner: [`fhem-ortsnetz-auslastung`](fhem-ortsnetz-auslastung)
- Code: [`at_ortsnetz.txt`](fhem-ortsnetz-auslastung/at_ortsnetz.txt), wird im DEF-Feld eines leeren `at` eingefügt
- Voraussetzungen: FHEM, Perl-Modul `IO::Socket::SSL` und Internetzugang
- Anleitung: [FHEM-README](fhem-ortsnetz-auslastung/README.md)

## MQTT

Ein eigenständiges Node.js-Script abonniert drei Spannungs-Topics und optional ein Frequenz-Topic auf einem MQTT-Broker. Es unterstützt außerdem eine PV-Tagesprognose, zum Beispiel von evcc, und überträgt die Messwerte nach einem ersten Upload alle fünf Minuten per HTTPS.

- Ordner: [`mqtt-ortsnetz-auslastung`](mqtt-ortsnetz-auslastung)
- Messquelle: Smart-Meter-Gateways oder andere Systeme mit MQTT-Topics für L1/L2/L3
- Voraussetzung: Node.js ab Version 24 oder Docker, erreichbarer MQTT-Broker und Internetzugang

Die Konfiguration erfolgt im `CONFIG`-Block des Scripts. Unterstützt werden numerische Payloads sowie JSON-Payloads mit konfigurierbarem Schlüssel. Details stehen in der [MQTT-README](mqtt-ortsnetz-auslastung/README.md).

## evcc

Die evcc-Integration nutzt die gleiche direkte Messquelle wie evcc: Shelly Gen2/3 EM per RPC oder einen Modbus-TCP-Zähler. Das Python-Script wird alle fünf Minuten per cron oder systemd-Timer gestartet und überträgt L1 bis L3 sowie optional Frequenz, PV-Daten und Zähler-Modell.

- Ordner: [`evcc-ortsnetz-auslastung`](evcc-ortsnetz-auslastung)
- Script: [`ortsnetz_evcc.py`](evcc-ortsnetz-auslastung/ortsnetz_evcc.py)
- Voraussetzungen: Python ab 3.8, cron sowie Zugriff auf Shelly oder Modbus TCP

Konfiguration und Start stehen in der [evcc-README](evcc-ortsnetz-auslastung/README.md).

## Victron GX

Das Python-Script läuft direkt auf Venus OS und liest Netzspannungen über den lokalen D-Bus. Es bevorzugt den Victron-Netzzähler und verwendet andernfalls VE.Bus.

- Ordner: [`victron-gx-ortsnetz-auslastung`](victron-gx-ortsnetz-auslastung)
- Script: [`ortsnetz-victron-gx.py`](victron-gx-ortsnetz-auslastung/ortsnetz-victron-gx.py)
- Voraussetzungen: Victron GX mit Venus OS, VE.Bus-Gerät oder Netzzähler, SSH-Zugang und Internetzugang

Installation, Konfiguration und Autostart stehen in der [Victron-GX-README](victron-gx-ortsnetz-auslastung/README.md).

## Victron GX Node-RED

Der importierbare Node-RED-Flow läuft direkt auf Venus OS Large und liest Netzspannungen und Frequenz über die Victron-Nodes. Wie das Python-Script bevorzugt er den Victron-Netzzähler und verwendet andernfalls VE.Bus. SSH-Zugang und Autostart-Eintrag sind nicht nötig.

- Ordner: [`victron-gx-ortsnetz-auslastung-node-red`](victron-gx-ortsnetz-auslastung-node-red)
- Flow: [`Ortsnetz-Auslastung.json`](victron-gx-ortsnetz-auslastung-node-red/Ortsnetz-Auslastung.json)
- Voraussetzungen: Victron GX mit Venus OS Large und aktiviertem Node-RED, VE.Bus-Gerät oder Netzzähler und Internetzugang

Nach dem Import in den Victron-Nodes das eigene Gerät auswählen und die Koordinaten im Function-Node „Messung erstellen“ anpassen. Details stehen in der [Victron-GX-Node-RED-README](victron-gx-ortsnetz-auslastung-node-red/README.md).

## Victron GX Extern

Das PHP-Script wird nicht auf Venus OS installiert. Das Script läuft als Dienst und liest alle 5 Minuten die Netzspannug und Netzfrequenz aus dem MQTT Broker aus.

- Ordner: [`victron-gx-ortsnetzauslastung-mqtt-php`](victron-gx-ortsnetzauslastung-mqtt-php)
- Script: [`victron-ortsnetz.php`](victron-gx-ortsnetzauslastung-mqtt-php/victron-ortsnetz.php)
- Voraussetzungen: Ein Gerät das 24/7 läuft läuft und auf dem PHP installiert ist mit Zugang zum Internet. Erreichbarkeit des Cerbo GX mit freigeschaltetem MQTT.

## Carlo Gavazzi EM24 (Community)

Das externe Python-Script liest die Phasenspannungen L1–L3 und optional die Netzfrequenz eines Carlo Gavazzi EM24 aus MQTT-Topics, die von `mbmd` bereitgestellt werden. Es sendet die Messwerte alle fünf Minuten und ergänzt optional eine grobe PV-Tagesprognose auf Basis von Open-Meteo.

- Repository: [hrpv/em24-ortsnetz-auslastung](https://github.com/hrpv/em24-ortsnetz-auslastung)
- Voraussetzungen: Linux (z. B. Raspberry Pi), Python ab 3.9, `mbmd`, ein MQTT-Broker, `mosquitto_sub` und Internetzugang
- Installation und Konfiguration: [EM24-README](https://github.com/hrpv/em24-ortsnetz-auslastung#readme)

Experimentelles Community-Projekt, keine offizielle Integration. Unterstützung und Kompatibilität mit der aktuellen API sind nicht zugesichert; vor dem Einsatz die Projektanleitung und [API.md](API.md) prüfen.

## Volkszähler

Das Python-Script liest die Phasenspannungen aus der lokalen Volkszähler-Middleware und wird alle fünf Minuten per cron ausgeführt. Optional werden Netzfrequenz, installierte PV-Leistung, PV-Tagesprognose und das Zählermodell übertragen.

- Ordner: [`volkszaehler-ortsnetz-auslastung`](volkszaehler-ortsnetz-auslastung)
- Script: [`ortsnetz_auslastung.py`](volkszaehler-ortsnetz-auslastung/ortsnetz_auslastung.py)
- Voraussetzungen: Linux mit Python ab 3.8, cron, lokale Volkszähler-Middleware und ein Smart Meter mit Spannungswerten

Installation und die Zuordnung der Volkszähler-Kanäle stehen in der [Volkszähler-README](volkszaehler-ortsnetz-auslastung/readme.md).

## KOSTAL KSEM

Die KSEM-Integration ist ein importierbarer Node-RED-Flow. Sie liest L1, L2, L3 und Frequenz über Modbus, baut den API-Payload und wertet die API-Antwort aus.

- Ordner: [`kesm-ortsnetz-auslastung`](kesm-ortsnetz-auslastung)
- Flow: [`kesm.js`](kesm-ortsnetz-auslastung/kesm.js)
- Variante, die alle Register in einer Abfrage liest: [`kesm-read-flexible.json`](kesm-ortsnetz-auslastung/kesm-read-flexible.json)
- Voraussetzungen: Node-RED mit Modbus- und buffer-parser-Nodes sowie Modbus-Zugriff auf den KSEM

Vor der Bereitstellung den Modbus-Server anpassen und die eigenen Koordinaten in der Payload-Funktion eintragen. Die mitgelieferten Flows lesen und senden alle fünf Minuten.

## openHAB

Die openHAB-Datenerfassung wird in einem separaten Repository gepflegt. Sie liest konfigurierte Smart-Meter-Items und überträgt die Spannungswerte alle fünf Minuten.

- Repository: [Caddy-SRX/Openhab-datenerfassung-ortsnetz-auslastung](https://github.com/Caddy-SRX/Openhab-datenerfassung-ortsnetz-auslastung)
- Voraussetzungen: openHAB ab Version 4, JavaScript Scripting (GraalVM) und JSONPath

Installation und Konfiguration stehen in der [openHAB-README](https://github.com/Caddy-SRX/Openhab-datenerfassung-ortsnetz-auslastung#readme).

## Symcon

Das Symcon-Modul wird in einem separaten Repository gepflegt und ist über den Symcon Module Store installierbar (Suche nach „Ortsnetz-Auslastung“). Es liest konfigurierte Spannungsvariablen und überträgt L1 bis L3 alle fünf Minuten, optional mit Frequenz, Strömen, Netzleistung, Ladezustand, PV-Prognose sowie Minimum, Maximum und Mittelwert über das Intervall. Ampel, Speicherladeempfehlung und Redispatch aus der Antwort stehen als Variablen und als Kachel zur Verfügung.

- Repository: [da8ter/OrtsnetzAuslastung](https://github.com/da8ter/OrtsnetzAuslastung)
- Voraussetzungen: Symcon ab Version 8.1 und eine Variable mit der Netzspannung mindestens einer Phase

Installation und Konfiguration stehen in der [Symcon-README](https://github.com/da8ter/OrtsnetzAuslastung/tree/main/OrtsnetzAuslastung).

## Fronius

Das Python-Script liest die Phasenspannungen und die Netzfrequenz des Fronius Smart Meters am Netzeinspeisepunkt über die lokale Solar API des Wechselrichters und wird alle fünf Minuten per cron ausgeführt. Das Zählermodell wird aus der Solar API übernommen, optional wird die installierte PV-Leistung übertragen.

- Ordner: [`fronius-ortsnetz-auslastung`](fronius-ortsnetz-auslastung)
- Script: [`ortsnetz_fronius.py`](fronius-ortsnetz-auslastung/ortsnetz_fronius.py)
- Voraussetzungen: Fronius-Wechselrichter mit Fronius Smart Meter am Netzeinspeisepunkt, aktivierte Solar API, Linux mit Python ab 3.8, cron und Internetzugang

Aktivierung der Solar API, Konfiguration und cron-Eintrag stehen in der [Fronius-README](fronius-ortsnetz-auslastung/README.md).

## GoodWe

Das Python-Script liest die Phasenspannungen, Ströme, die Netzfrequenz und die Netzleistung des GoodWe Smart Meters am Netzanschlusspunkt über die Modbus-TCP-Schnittstelle des Wechselrichters und wird alle fünf Minuten per cron ausgeführt. Der Zugriff erfolgt ausschließlich lesend. Ist eine Batterie vorhanden, wird zusätzlich der Ladezustand übertragen, optional die installierte PV-Leistung und die Batteriekapazität.

- Ordner: [`goodwe-ortsnetz-auslastung`](goodwe-ortsnetz-auslastung)
- Script: [`ortsnetz_goodwe.py`](goodwe-ortsnetz-auslastung/ortsnetz_goodwe.py)
- Voraussetzungen: GoodWe-Hybridwechselrichter der ET-Plattform (z. B. GW10KN-ET, EH, BT, BH) mit Smart Meter am Netzanschlusspunkt, erreichbares Modbus TCP (Port 502), Linux mit Python ab 3.8, cron und Internetzugang

Registerbelegung, Konfiguration und cron-Eintrag stehen in der [GoodWe-README](goodwe-ortsnetz-auslastung/README.md).

## AlphaESS

Mit vorhandenen AlphaESS-Netzzähler-Sensoren ist die Teilnahme über die bestehende Home-Assistant-Integration möglich. Die [AlphaESS-Anleitung](alphaess-ortsnetz-auslastung/README.md#1-teilnahme-mit-vorhandenem-home-assistant) beschreibt die Zuordnung für Hillview Lodge sowie die Unterscheidung zwischen Netzzähler-, Wechselrichter- und Backup-Werten.

Der zusätzliche, experimentelle Python-Adapter liest die Netzzählerspannungen und optional die Netzzählerfrequenz über Modbus TCP. Netzleistung und Batterie-SOC sind ausdrücklich zuschaltbar. Er greift ausschließlich lesend zu und sendet bei Aufruf per cron alle fünf Minuten. Gemessene Phasen und modellabhängige Spannungsskalierung werden konfiguriert; eine ausgefallene konfigurierte Phase verwirft die Messung. Die Prüfung an einer realen Anlage steht noch aus.

- Ordner: [`alphaess-ortsnetz-auslastung`](alphaess-ortsnetz-auslastung)
- Script: [`ortsnetz_alphaess.py`](alphaess-ortsnetz-auslastung/ortsnetz_alphaess.py)
- Voraussetzungen: Python ab 3.8, erreichbare AlphaESS-Modbus-TCP-Schnittstelle oder geeigneter Proxy, Netzzähler am Hausanschluss und Internetzugang

Registerbelegung, Konfiguration, Testlauf und cron-Eintrag stehen in der [AlphaESS-README](alphaess-ortsnetz-auslastung/README.md).

## EMU Professional 3/75 TCP/IP

Das [Python-Skript](emu-professional-ortsnetz-auslastung/emu_ortsnetz_sender.py) liest die drei Phasenspannungen und -ströme, Netzfrequenz und Wirkleistung eines EMU Professional TCP/IP der ersten Generation über Modbus TCP. Installation, Registerbelegung, Testlauf und Cron-Eintrag stehen in der [EMU-README](emu-professional-ortsnetz-auslastung/README.md).

## Siemens PAC Energiemessgeräte

Das Node.js-Script liest die Phasenspannungen und die Netzfrequenz über die lokale REST API des Messgeräts und wird alle fünf Minuten ausgeführt. Es erkennt automatisch das API-Format (`data.json` mit `type=INST_VALUES` oder `/api-webserver/values/base`) sowie den Zählernamen. Konfiguration erfolgt über Umgebungsvariablen; einphasige Geräte werden mit `-1` für nicht vorhandene Phasen unterstützt.

- Ordner: [`siemens-pac-ortsnetz-auslastung`](siemens-pac-ortsnetz-auslastung)
- Script: [`ortsnetz-siemens-pac.js`](siemens-pac-ortsnetz-auslastung/ortsnetz-siemens-pac.js)
- Voraussetzungen: Siemens-Messgerät mit REST-API, Node.js ab 18 oder Docker und Internetzugang

Installation und Umgebungsvariablen stehen in der [Siemens-README](siemens-pac-ortsnetz-auslastung/README.md).

## USV mit NUT

Das Shell-Script liest die Eingangsspannung einer über NUT eingebundenen einphasigen USV aus. Es überträgt nur bei Netzbetrieb (`OL`), damit keine Werte aus dem Batteriebetrieb als Netzspannung gemeldet werden. L2 und L3 werden als `-1` gesendet.

- Ordner: [`ups-ortsnetz-auslastung`](ups-ortsnetz-auslastung)
- Script: [`ortsnetz-ups.sh`](ups-ortsnetz-auslastung/ortsnetz-ups.sh)
- Voraussetzungen: NUT mit `upsc`, `curl`, Shell-Zugang, cron und Internetzugang

Installation, Konfiguration und der Cron-Eintrag stehen in der [NUT-USV-Anleitung](ups-ortsnetz-auslastung/ortsnetz_ups.md).

## WeeWX

- Ordner: [`weewx-ortsnetz-auslastung`](weewx-ortsnetz-auslastung)
- Voraussetzungen: Installation von WeeWX und eines WeeWX-Zusatzmoduls zur Abfrage des Umrichters

Installation und Konfiguration stehen in der [WeeWX-README](weewx-ortsnetz-auslastung/README.md).

## smartWB Wallbox

Das Python-Script liest die Phasenspannungen einer smartWB / EVSE-WiFi 2.0 Wallbox über deren lokale HTTP-API (`/getParameters`) und wird alle fünf Minuten per cron oder systemd-Timer ausgeführt. Einphasige Wallboxen werden mit `-1` für nicht vorhandene Phasen unterstützt. Die Wallbox liefert keine Netzfrequenz.

- Ordner: [`smartwb-ortsnetz-auslastung`](smartwb-ortsnetz-auslastung)
- Script: [`ortsnetz_smartwb.py`](smartwb-ortsnetz-auslastung/ortsnetz_smartwb.py)
- Voraussetzungen: smartWB / EVSE-WiFi 2.0 mit konfiguriertem Stromzähler, im Heimnetz erreichbar (IP bekannt) und mit aktivierter API, Linux mit Python ab 3.8, cron oder systemd und Internetzugang

Installation, Konfiguration, cron-Eintrag und systemd-Timer stehen in der [smartWB-README](smartwb-ortsnetz-auslastung/README.md).

## E3DC

Das Python-Script liest die Phasenspannungen, die Netzfrequenz, die Netzleistung am Hausanschluss und den Ladezustand des Speichers von einem Hauskraftwerk via RSCP aus und überträgt sie via HTTPS an die Webseite. Es läuft im Minutentakt (cron oder systemd-Timer) und sendet alle 5 Minuten; die Min-, Max- und Durchschnittswerte der Spannungen und der Frequenz werden aus den Stichproben dieses Intervalls gebildet. Vor dem Senden liegt eine Zufallsverzögerung von bis zu 60 Sekunden (`SENDEZUFALL_S`), damit nicht alle Integrationen, die auf die vollen Minuten getimt sind, gleichzeitig auf die API treffen.

- Ordner: [`e3dc-ortsnetz-auslastung`](e3dc-ortsnetz-auslastung)
- Script: [`e3dc_ortsnetz.py`](e3dc-ortsnetz-auslastung/e3dc_ortsnetz.py)
- Anleitung: [E3DC-README](e3dc-ortsnetz-auslastung/README.md)
- Voraussetzungen: Python Host welcher Dauerhaft läuft und mit dem E3DC Hauskraftwerk im gleichen Subnetz ist und mit dem Internet kommunizieren kann. Automatisierung muss via cron der systemd gemacht werden. Die Systemzeit muss per NTP/chrony synchron sein, weil die Stichproben des Intervalls und `observed_at` aus der Systemzeit gebildet werden.
- Konfiguration: Zugangsdaten, Standort und optionale Kenngrößen stehen in einer `.env`-Datei (`.env.example`), nicht im Script. Der Netzzähler wird über den Typ `PM_TYPE_ROOT` gefunden, der Index ist konfigurierbar.
- State-Datei: Die Stichproben des Übertragungsintervalls liegen in einer JSON-Datei (`STATE_DATEI`); der systemd-Dienst schreibt sie dank `StateDirectory` nach `/var/lib/ortsnetz-e3dc/state.json`.
- PV-Prognose: pye3dc liefert keine, `pv_forecast_kwh` kommt aus Home Assistant (REST API: `PV_FORECAST_HA_URL`/`PV_FORECAST_HA_TOKEN`/`PV_FORECAST_HA_ENTITY`), aus einer Datei oder aus einem Befehl; Alters- und Plausibilitätsprüfung vor dem Senden.
- Testlauf: `--dry-run` zeigt den Payload, sendet nicht und schreibt die State-Datei nicht; die Unit-Tests laufen ohne Hauskraftwerk (`python3 test_e3dc.py`).
- Exit-Codes: 0 Stichprobe gespeichert oder gesendet, 1 Konfiguration, 2 RSCP, 3 Messung, 4 API – für cron-, systemd- und Monitoring-Auswertung.

## Loxone Miniserver

Das Python-Script liest Spannungen (optional Frequenz, Phasenströme, Leistungsfaktor, Netzleistung, Speicher-SOC und die heutige PV-Prognose) aus beliebigen Bausteinen eines Loxone Miniservers über dessen Webservice (`/jdev/sps/io/<Bezeichnung>`). Im Dauerbetrieb liest es alle 10 Sekunden und sendet alle fünf Minuten die Messung mit Minimum, Maximum und Mittelwert über das Intervall; `--once` sendet eine einzelne Messung (cron).

- Ordner: [`loxone-ortsnetz-auslastung`](loxone-ortsnetz-auslastung)
- Script: [`ortsnetz_loxone.py`](loxone-ortsnetz-auslastung/ortsnetz_loxone.py)
- Voraussetzungen: Loxone Miniserver im Heimnetz, ein Loxone-Benutzer mit Leserechten auf die gelesenen Bausteine, Linux mit Python ab 3.8, systemd oder cron und Internetzugang

Installation, Konfiguration und systemd-Dienst stehen in der [Loxone-README](loxone-ortsnetz-auslastung/README.md).

## OpenEMS

[OpenEMS](https://openems.io/) ist ein quelloffenes Energiemanagementsystem. Die Datenerfassung ist dort als eigener Controller „Ortsnetz-Auslastung“ enthalten und wird im OpenEMS-Repository gepflegt. Der Controller sendet sofort nach dem Start und danach alle fünf Minuten. Er überträgt Phasenspannungen, Netzfrequenz, Netzleistung und Phasenströme des Netzzählers, dazu Minimum, Maximum und Mittelwert von Spannungen und Frequenz über das Sendeintervall sowie Ladezustand und Kapazität des Speichers.

- Repository: [OpenEMS/openems](https://github.com/OpenEMS/openems), Modul [`io.openems.edge.controller.ortsnetzauslastung`](https://github.com/OpenEMS/openems/tree/develop/io.openems.edge.controller.ortsnetzauslastung)
- Voraussetzungen: OpenEMS Edge mit einem Netzzähler, der Phasenspannungen liefert, eingetragene Koordinaten in der Komponente „Meta“ und Internetzugang. Der Controller ist seit Dezember 2026 im Entwicklungszweig enthalten ([OpenEMS/openems#4100](https://github.com/OpenEMS/openems/pull/4100)) und damit in den darauf folgenden Releases verfügbar.
- Einrichtung: Komponente „Controller Ortsnetz-Auslastung“ anlegen. Die ID des Netzzählers ist optional; ohne Angabe wird der erste aktive Zähler vom Typ `GRID` verwendet. Der Standort stammt aus der Komponente „Meta“.
- Gesendet wird nur, wenn Koordinaten eingetragen sind, mindestens eine Phase eine gültige Spannung liefert und in „Meta“ die Nutzung durch Dritte akzeptiert ist. Phasen ohne gültigen Messwert werden mit `-1` übertragen.
- Die Antwort der API (Ampel je Phase und gesamt, Speicherladeempfehlung, Redispatch) steht als Kanäle zur Verfügung; sie wird nicht zur Steuerung verwendet.

Details stehen in der [README des Moduls](https://github.com/OpenEMS/openems/blob/develop/io.openems.edge.controller.ortsnetzauslastung/readme.adoc). Nur eine Datenerfassung pro Messpunkt aktivieren.

## Gemeinsame Eigenschaften

- Übertragungsintervall: integrationsabhängig, die meisten Skripte verwenden fünf Minuten
- Pflichtfelder: Zeitstempel, Standort und Spannungswerte; einphasige Messungen verwenden für nicht vorhandene L2/L3-Phasen `-1`
- Optionale Felder: Netzfrequenz, Minimum, Maximum und Mittelwert, Ströme, Netzleistung, Ladezustand und Kapazität des Speichers, PV-Leistung, PV-Prognose, Zählermodell und Kennung der Integration; welche davon gesendet werden, hängt von der Integration ab
- Keine Übertragung von Zählernummern, Gerätekennungen, Energiezählern oder IP-Adressen

## API

Die vollständige Request- und Response-Referenz steht in [API.md](API.md).

```text
POST https://www.ortsnetz-auslastung.de/v1/measurements
Content-Type: application/json
```

Bei erfolgreicher Annahme liefert der Service `202 Accepted`.

## Koordinaten

Koordinaten lassen sich über [OpenStreetMap](https://www.openstreetmap.org/) bestimmen: Ort suchen, mit der rechten Maustaste auf die Karte klicken und **„Abfrage starten“** auswählen.

- Die Koordinaten (auf fünf Nachkommastellen) kennzeichnen den Messpunkt. Werden sie geändert, entsteht ein neuer Messpunkt ohne den bisherigen Verlauf.
- Pro Messpunkt nur eine Datenerfassung betreiben. Zwei Messstellen mit denselben Koordinaten landen im selben Messpunkt, deshalb nicht zu grob runden.
- Die öffentliche Karte zeigt den Standort auf etwa 100 Meter gerundet. Wer den genauen Ort nicht übertragen möchte, trägt einen leicht versetzten Punkt ein.
- Kommen mehr als 72 Stunden lang keine Messwerte an, wird der Messpunkt mit seinem Verlauf gelöscht ([Methodik](https://www.ortsnetz-auslastung.de/methodik)). Mit der nächsten Messung entsteht er neu.
