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
