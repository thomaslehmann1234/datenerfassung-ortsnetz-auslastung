# Ortsnetz-Auslastung für ioBroker

Ein kompaktes Script für den ioBroker-JavaScript-Adapter. Es liest einen bis drei vorhandene Spannungs-Datenpunkte sowie optional Netzfrequenz, PV-Prognose, Batterie-Ladezustand und Netzleistung. Die Werte werden alle fünf Minuten direkt per HTTPS an die Ortsnetz-Auslastung-API übertragen.

Es ist kein eigener ioBroker-Adapter und kein zusätzlicher Dienst notwendig. Wer lieber ohne Script arbeitet, findet in der [Übersicht](../README.md#iobroker-adapter-community) einen Community-Adapter mit Konfigurationsseite. Bitte nur eines von beiden aktivieren.

## Voraussetzungen

- ioBroker mit installiertem Adapter **JavaScript** ab Version 7.9.2
- Je gemessener Phase ein numerischer Datenpunkt mit der Spannung in Volt, zum Beispiel aus einem Smart-Meter-, Modbus- oder Shelly-Adapter
- Internetzugang des ioBroker-Hosts

## Installation

1. Im ioBroker-Admin **Skripte** öffnen und ein neues JavaScript-Script erstellen.
2. Den Inhalt von [ortsnetz-auslastung.js](ortsnetz-auslastung.js) einfügen.
3. Im `CONFIG`-Block `latitude`, `longitude` und die Datenpunkt-IDs der Spannungen anpassen. Die IDs lassen sich im ioBroker-Admin unter **Objekte** kopieren. Für nicht gemessene Phasen `''` eintragen, zum Beispiel `l2State` und `l3State` bei einem einphasigen Zähler.
4. Optional `frequencyState`, `plantCapacityKwp`, `pvForecastState` und `smartmeterModel` konfigurieren. Batterie und Netzleistung lassen sich ebenfalls optional konfigurieren. Für nicht vorhandene Datenpunkte jeweils `''` eintragen.
5. Script aktivieren. Es führt sofort einen ersten Upload aus und danach alle fünf Minuten, gerechnet ab dem Start. So senden nicht alle Installationen in derselben Sekunde.

Koordinaten lassen sich mit [OpenStreetMap](https://www.openstreetmap.org/) bestimmen: Standort suchen, Rechtsklick auf die Karte und **„Abfrage starten“** wählen.

## Beispielkonfiguration

```javascript
const CONFIG = {
    latitude: 52.520008,
    longitude: 13.404954,
    l1State: 'shelly.0.ShellyPro3EM#ABCDEF.emeter.0.voltage',
    l2State: 'shelly.0.ShellyPro3EM#ABCDEF.emeter.1.voltage',
    l3State: 'shelly.0.ShellyPro3EM#ABCDEF.emeter.2.voltage',
    frequencyState: 'shelly.0.ShellyPro3EM#ABCDEF.emeter.0.frequency',
    plantCapacityKwp: 10.0,
    pvForecastState: 'forecast.0.today_kwh',
    smartmeterModel: 'Shelly Pro 3EM',
    batterySocState: 'battery.0.soc_percent',
    batteryCapacityKwh: 10.2,
    gridPowerState: 'smartmeter.0.grid_power_w',
    publishEnergyData: false,
    maxAgeSeconds: 600,
};
```

Die Datenpunktnamen variieren je Adapter und Gerät. `plantCapacityKwp` ist ein fester Wert in kWp, `pvForecastState` ein Datenpunkt in kWh. Geräte-ID und Zählernummer werden nicht übertragen.

## Optionale Batterie- und Netzdaten

- `batterySocState` ist ein Datenpunkt für den aktuellen Ladezustand (0–100 %).
- `batteryCapacityKwh` ist die feste nutzbare Speicherkapazität (0–150 kWh). Bei `null` lässt das Skript das Feld weg. Die API behält eine bereits gespeicherte Kapazität bei.
- `gridPowerState` ist ein Datenpunkt für die gesamte Wirkleistung am Hausanschluss in Watt. Positive Werte stehen für Bezug, negative für Einspeisung.
- `publishEnergyData` ist standardmäßig `false`. Konfigurierte Werte gehen dabei an die API, bleiben aber auf der öffentlichen Karte verborgen. `false` widerruft auch eine frühere Freigabe. Mit `true` werden die Werte am öffentlichen Messpunkt freigegeben. [API-Dokumentation](../API.md#optionale-veröffentlichung-von-batterie--und-netzdaten)

## Verhalten und Fehleranalyse

- Ohne `latitude` und `longitude` sendet das Script nichts und schreibt eine Warnung ins Log.
- Spannungswerte außerhalb von 150–300 V werden nicht übertragen.
- Spannungen, Frequenz, Ladezustand und Netzleistung, die seit mehr als 10 Minuten nicht aktualisiert wurden (`maxAgeSeconds`), werden nicht übertragen. Fällt der Zähler oder sein Adapter aus, sendet das Script also keine eingefrorenen Werte. Maßgeblich ist der Zeitstempel (`ts`) des Datenpunkts. Schreibt ein Adapter nur geänderte Werte, `maxAgeSeconds` erhöhen; `0` schaltet die Prüfung ab.
- Eine Phase ohne aktuellen, gültigen Wert wird als `-1` gesendet. Gibt es für keine Phase einen, entfällt der Upload.
- Die Frequenz wird nur gesendet, wenn sie zwischen 45 und 55 Hz liegt.
- Die PV-Anlagengröße wird nur zwischen 0 und 1000 kWp gesendet.
- Die PV-Prognose wird nur gesendet, wenn sie von heute ist, `plantCapacityKwp` gesetzt ist und sie höchstens 10 kWh je kWp beträgt. Sonst würde die API die ganze Messung mit HTTP `422` ablehnen.
- Übertragungen erhalten eine Zeitüberschreitung von 10 Sekunden und blockieren keinen folgenden Intervalllauf.
- Warnungen stehen im ioBroker-Log unter `Ortsnetz-Auslastung`.
- Bei `Datenpunkt nicht lesbar` oder `keine aktuelle, gültige Spannung` die IDs im `CONFIG`-Block prüfen und unter **Objekte** nachsehen, wann der Datenpunkt zuletzt aktualisiert wurde.

## API

```text
POST https://www.ortsnetz-auslastung.de/v1/measurements
Content-Type: application/json
```

Beispiel-Payload:

```json
{
  "observed_at": "2026-09-15T08:00:00.000Z",
  "latitude": 52.520008,
  "longitude": 13.404954,
  "l1_v": 230.1,
  "l2_v": 229.9,
  "l3_v": 230.4,
  "grid_frequency_hz": 50,
  "plant_capacity_kwp": 10.0,
  "pv_forecast_kwh": 24.5,
  "smartmeter_model": "Shelly Pro 3EM",
  "battery_soc_percent": 62.5,
  "battery_capacity": 10.2,
  "grid_power_w": -1200,
  "publish_energy_data": false,
  "integration_version": "iobroker-0.4.0"
}
```

Die API bestätigt angenommene Messungen mit HTTP `202`.

## Test

`node --test test-iobroker.cjs` prüft das Script ohne ioBroker und ohne Netzwerk.

## Quelle

- [ioBroker JavaScript: httpPost](https://github.com/ioBroker/ioBroker.javascript/blob/master/docs/en/javascript.md)
