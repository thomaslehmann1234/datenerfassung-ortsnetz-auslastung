# Shelly 1PM Mini Gen3 – Datenerfassung für Ortsnetz-Auslastung

## Was ist „Ortsnetz-Auslastung“?

[ortsnetz-auslastung.de](https://www.ortsnetz-auslastung.de/) ist ein Community-Projekt zur regionalen Visualisierung und Analyse der Niederspannungsnetz-Auslastung. Dezentrale Messpunkte übertragen dazu regelmäßig lokale Netzspannungswerte (inklusive Min-/Max-/Durchschnittswerten sowie optional der Netzfrequenz und Anlagen-Metadaten) zusammen mit einem Zeitstempel und einem ungefähren Standort an eine zentrale API – ganz ohne API-Schlüssel oder Cloud-Zwang.

> **Hinweis zu Home Assistant:** Falls du bereits [Home Assistant](https://www.home-assistant.io/) einsetzt und dort Spannungssensoren eingebunden hast, gibt es alternativ die offizielle HACS-Integration [`ha_ortsnetz_auslastung`](https://github.com/thomaslehmann1234/ha_ortsnetz_auslastung). Das hier beschriebene Shelly-Skript eignet sich hingegen ideal für den autarken Betrieb direkt auf dem Shelly ohne zusätzliches Smart-Home-System.

---

## Funktionsweise des Skripts (`v0.1.1`)

* **API-Konformität:** Entwickelt für den einphasigen **Shelly 1PM Mini Gen3** gemäß API-Spezifikation `/v1/measurements` (Stand: 29. November 2026, erwartet HTTP `202` als Bestätigung).
* **15-Sekunden-Abtastung (Min / Max / Avg):** Das Skript liest alle **15 Sekunden** (`PeakIntervalMs: 15000`) die Spannung (`switch:0`) und – sofern verfügbar – die Netzfrequenz aus, berechnet im RAM Minimum, Maximum sowie Durchschnitt und überträgt die aggregierten Werte alle **5 Minuten** (`SendIntervalMs: 300000`) per HTTPS-POST.
* **Phasen-Mapping:** Da der Shelly 1PM Mini Gen3 einphasig misst, werden die beiden ungenutzten Phasen mit `-1` übermittelt. In diesem Skript wird die gemessene Spannung auf **Phase L3** (`l3_v`, `l3_v_min`, `l3_v_max`, `l3_v_avg`) gemappt (`l1_v: -1`, `l2_v: -1`). Falls bekannt ist, an welcher physischen Außenleiter-Phase (`L1`, `L2` oder `L3`) der Shelly angeschlossen ist, kann die Zuordnung im `payload`-Objekt entsprechend angepasst werden.
* **Traffic-optimierte Stammdaten:** Statische Angaben wie Gerätemodell (`smartmeter_model`), PV-Leistung (`plant_capacity_kwp`) und Speicherkapazität (`battery_capacity`) werden mitgesendet, bis die API einen Upload mit HTTP `202` bestätigt.
* **Plausibilitätsprüfung:** Spannungen außerhalb von `150–300 V` sowie Frequenzen außerhalb von `45–55 Hz` werden verworfen. Ist die letzte Abtastung ungültig, werden der letzte gültige Spannungswert und sein Messzeitpunkt gesendet.

---

## Voraussetzungen

1. **Shelly 1PM Mini Gen3** mit aktueller Firmware und aktiviertem Scripting.
2. **Internetzugang** für den Shelly (für den HTTPS-Versand an `ortsnetz-auslastung.de`).
3. **Aktive Zeitsynchronisation (NTP):** Das Skript erzeugt einen ISO-8601-UTC-Zeitstempel (`new Date().toISOString()`). Ohne gültige Systemzeit lehnt die API die Messwerte ab.
4. **Eigene Koordinaten:** Breitengrad (`latitude`) und Längengrad (`longitude`) des Messstandorts (aus Datenschutzgründen empfiehlt sich ein leicht versetzter Punkt oder eine Rundung auf 3 bis 4 Nachkommastellen).

---

## Installation & Einrichtung in der Shelly Web-GUI

1. **Web-Oberfläche öffnen:** Rufe die IP-Adresse deines Shelly 1PM Mini Gen3 im Browser auf (z. B. `http://192.168.178.xxx`).
2. **Uhrzeit & Internet prüfen:** Stelle unter **Settings → Location & Time** sicher, dass Zeitzone und SNTP-Server konfiguriert sind und oben rechts die korrekte Uhrzeit angezeigt wird.
3. **Neues Skript anlegen:**
   * Navigiere im linken Menü zu **Scripts** (`</>`) und klicke auf **Add script** (bzw. **Create script**).
   * Vergib einen aussagekräftigen Namen, z. B. `ortsnetz-auslastung`.
4. **Code einfügen & konfigurieren:**
   * Kopiere das untenstehende Skript in den Code-Editor.
   * Passe im Block `CONFIG` deine Koordinaten (`latitude`, `longitude`) sowie optional deine PV-Leistung (`capacity` in kWp) und Speicherkapazität (`battery` in kWh) an. Falls keine PV-Anlage oder kein Speicher vorhanden ist, setze den jeweiligen Wert auf `null`.
   * Klicke auf **Save**.
5. **Funktion prüfen:**
   * Setze zum ersten Testen optional `const log_c = 1;` und speichere erneut.
   * Klicke auf **Start** (das Skript führt sofort einen Initial-Upload aus).
   * Prüfe unten im Bereich **Console**, ob eine Rückmeldung im Format `Ortsnetz HTTP 202: ...` erscheint.
   * Setze `const log_c = 0;` wieder zurück und speichere das Skript.
6. **Autostart aktivieren:**
   * Aktiviere in der Skript-Übersicht den Schieberegler **Enable**, damit das Skript nach einem Neustart oder Stromausfall automatisch wieder anläuft.

---

## Konfigurationsparameter (`CONFIG`)

| Parameter | Standardwert | Beschreibung |
| :--- | :--- | :--- |
| `apiUrl` | `"https://www.ortsnetz-auslastung.de/v1/measurements"` | Endpunkt der Ortsnetz-Auslastung-API |
| `latitude` | `XX.XXXXXX` | Breitengrad des Standorts (Dezimalgrad, z. B. `49.9929`) |
| `longitude` | `Y.YYYYYY` | Längengrad des Standorts (Dezimalgrad, z. B. `8.2473`) |
| `capacity` | `null` | Optional: Installierte PV-Leistung in kWp (z. B. `1.83`), sonst `null` |
| `battery` | `null` | Optional: Nutzbare Speicherkapazität in kWh (z. B. `2.24`), sonst `null` |
| `smartmeterModel` | `"Shelly 1PM Mini Gen3"` | Gerätebezeichnung für die API-Telemetrie |
| `version` | `"0.1.1-1pm"` | Versionskennung des Skripts |
| `SendIntervalMs` | `300000` | Sendeintervall in Millisekunden (`300000` = 5 Minuten) |
| `PeakIntervalMs` | `15000` | Abtastrate für Min/Max/Avg in Millisekunden (`15000` = 15 Sekunden) |

---

## Skript-Code (`shelly-1pm-mini-gen3-ortsnetz-auslastung.js`)

```javascript
// Shelly 1PM Mini Gen3 Script fuer Ortsnetz-Auslastung (Phase L3)
// Konform zur API-Spezifikation /v1/measurements von Nov 29, 2026
// https://www.ortsnetz-auslastung.de/
// VERSION = "0.1.1"

const log_c = 0; // 0 = Produktivbetrieb, 1 = Debug-Ausgaben in Konsole

const CONFIG = {
  apiUrl: "https://www.ortsnetz-auslastung.de/v1/measurements",
  latitude: XX.XXXXXX,
  longitude: YY.YYYYYY,
  capacity: null,          // Installierte PV-Leistung in kWp (z. B. 1.83) oder null
  battery: null,           // Nutzbare Speicherkapazitaet in kWh (z. B. 2.24) oder null
  smartmeterModel: "Shelly 1PM Mini Gen3",
  version: "0.1.1-1pm",
  SendIntervalMs: 300000,  // 300 Sekunden (5 Minuten) laut API-Vorgabe
  PeakIntervalMs: 15000    // 15 Sekunden Abtastrate fuer Min/Max/Avg
};

let sampleCounter = 0;
let firstSendDone = false;

let vStats = { min: null, max: null, sum: 0, count: 0, lastSample: null };
let fStats = { min: null, max: null, sum: 0, count: 0 };

function finiteNumber(value) {
  return typeof value === "number" && value > -Infinity && value < Infinity;
}

function validVoltage(value) {
  return finiteNumber(value) && value >= 150 && value <= 300;
}

function validFrequency(value) {
  return finiteNumber(value) && value >= 45 && value <= 55;
}

function rounded(value) {
  return Math.round(value * 100) / 100;
}

function resetStats() {
  vStats = { min: null, max: null, sum: 0, count: 0, lastSample: null };
  fStats = { min: null, max: null, sum: 0, count: 0 };
}

function reportResult(result, errorCode, errorMessage) {
  if (errorCode !== 0) {
    print("Ortsnetz request failed: " + errorMessage);
    return;
  }
  if (!result || result.code !== 202) {
    print("Ortsnetz API returned HTTP " + (result ? result.code : "unknown") + " - " + (result ? result.body : ""));
    return;
  }
  firstSendDone = true;
  if (log_c === 1) {
    print("Ortsnetz HTTP 202: " + result.body);
  }
}

function sampleAndSend(forceSend) {
  let sw = Shelly.getComponentStatus("switch:0");
  let sys = Shelly.getComponentStatus("sys");

  let v = (sw && typeof sw.voltage !== "undefined") ? sw.voltage : null;
  let f = (sw && typeof sw.freq !== "undefined") ? sw.freq : (sys && typeof sys.grid_freq !== "undefined" ? sys.grid_freq : null);
  let frequency = validFrequency(f) ? rounded(f) : null;

  // 1. Spannung (L3) im RAM sammeln
  if (validVoltage(v)) {
    v = rounded(v);
    if (vStats.count === 0 || v < vStats.min) vStats.min = v;
    if (vStats.count === 0 || v > vStats.max) vStats.max = v;
    vStats.sum += v;
    vStats.count += 1;
    vStats.lastSample = { voltage: v, frequency: frequency, observedAt: new Date().toISOString() };
  }

  // 2. Netzfrequenz im RAM sammeln
  if (frequency !== null) {
    if (fStats.count === 0 || frequency < fStats.min) fStats.min = frequency;
    if (fStats.count === 0 || frequency > fStats.max) fStats.max = frequency;
    fStats.sum += frequency;
    fStats.count += 1;
  }

  // 3. Sendezeitpunkt pruefen (alle 300s oder erzwungen beim Start)
  if (!forceSend) {
    sampleCounter += 1;
    if (sampleCounter * CONFIG.PeakIntervalMs < CONFIG.SendIntervalMs) {
      return;
    }
  }
  sampleCounter = 0;

  let curVStats = vStats;
  let curFStats = fStats;
  resetStats();

  // Ohne mindestens eine gueltige Spannung darf laut API nicht gesendet werden
  if (curVStats.count === 0) {
    if (log_c === 1) print("Ortsnetz: Keine gueltige Spannung im Intervall; uebersprungen.");
    return;
  }

  let vAvg = Math.max(curVStats.min, Math.min(curVStats.max, rounded(curVStats.sum / curVStats.count)));
  let lastSample = curVStats.lastSample;

  let payload = {
    observed_at: lastSample.observedAt,
    latitude: CONFIG.latitude,
    longitude: CONFIG.longitude,
    l1_v: -1,
    l2_v: -1,
    l3_v: lastSample.voltage,
    l3_v_min: curVStats.min,
    l3_v_max: curVStats.max,
    l3_v_avg: vAvg,
    integration_version: "shelly-pm-" + CONFIG.version
  };

  // Optionale Frequenz-Kennzahlen anhaengen, falls gueltig gemessen
  if (curFStats.count > 0) {
    let fAvg = Math.max(curFStats.min, Math.min(curFStats.max, rounded(curFStats.sum / curFStats.count)));
    payload.grid_frequency_hz = lastSample.frequency === null ? fAvg : lastSample.frequency;
    payload.grid_frequency_hz_min = curFStats.min;
    payload.grid_frequency_hz_max = curFStats.max;
    payload.grid_frequency_hz_avg = fAvg;
  }

  // Statische Standortdaten mitsenden, bis die API einen Upload mit HTTP 202 bestätigt.
  if (!firstSendDone) {
    payload.smartmeter_model = CONFIG.smartmeterModel;
    if (finiteNumber(CONFIG.capacity) && CONFIG.capacity > 0 && CONFIG.capacity <= 1000) {
      payload.plant_capacity_kwp = CONFIG.capacity;
    }
    if (finiteNumber(CONFIG.battery) && CONFIG.battery >= 0 && CONFIG.battery <= 150) {
      payload.battery_capacity = CONFIG.battery;
    }
  }

  let body = JSON.stringify(payload);
  if (log_c === 1) print("Sende Payload: " + body);

  try {
    Shelly.call(
      "HTTP.POST",
      {
        url: CONFIG.apiUrl,
        content_type: "application/json",
        ssl_ca: "*",
        timeout: 10,
        body: body
      },
      reportResult
    );
  } catch (e) {
    if (log_c === 1) print("TryError: " + JSON.stringify(e));
  }
}

// Sofortiger Initial-Upload beim Start (setzt Standortdaten), danach 15s-Sampling / 300s-Upload
sampleAndSend(true);
Timer.set(CONFIG.PeakIntervalMs, true, function() { sampleAndSend(false); });
```

## Tests

```sh
node --test test-1pm-mini-gen3.cjs
```

Die Tests ersetzen den Shelly und den Upload durch lokale Testobjekte.
