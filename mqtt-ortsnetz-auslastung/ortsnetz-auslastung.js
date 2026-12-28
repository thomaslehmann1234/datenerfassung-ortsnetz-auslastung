/*
 * Ortsnetz-Auslastung for MQTT
 * Version: 0.3.1
 *
 * Requires Node.js >= 18 and the npm package "mqtt".
 */

const mqtt = require('mqtt');

const CONFIG = {
    latitude: null, // required, e.g. 52.520008
    longitude: null, // required, e.g. 13.404954
    brokerUrl: 'mqtt://broker.local:1883',
    username: '',
    password: '',
    l1Topic: 'mbmd/sdm1-1/Voltage/L1',
    l2Topic: 'mbmd/sdm1-1/Voltage/L2',
    l3Topic: 'mbmd/sdm1-1/Voltage/L3',
    frequencyTopic: 'mbmd/sdm1-1/Frequency', // optional: set to '' when unavailable
    jsonKey: '', // optional: key inside a JSON payload, e.g. 'value' or 'data.voltage'
    maxValueAgeMs: 6 * 60 * 1000,
    uploadIntervalMs: 5 * 60 * 1000,
    smartmeterModel: '', // optional, e.g. 'SDM630'
    plant_capacity_kwp: null, // optional, in kWp, e.g. 7.41; required for the solar forecast
    solarForecastTopic: 'evcc/site/forecast/solar',
    solarForecastJsonKey: 'today.energy'
};

const API_URL = 'https://www.ortsnetz-auslastung.de/v1/measurements';
const VERSION = 'mqtt-0.3.1';
const RETAINED_WINDOW_MS = 30 * 1000;

const values = new Map();
let connectedAt = 0;
let firstUploadDone = false;

if (![CONFIG.latitude, CONFIG.longitude].every((value) => Number.isFinite(parseFloat(value)))) {
    console.error('Ortsnetz-Auslastung: bitte latitude und longitude im CONFIG-Block eintragen');
    process.exit(1);
}

function parsePayload(payload, jsonKey = CONFIG.jsonKey) {
    const text = payload.toString().trim();
    const direct = text === '' ? NaN : Number(text); // an empty payload deletes a topic, it is not 0

    if (Number.isFinite(direct)) {
        return direct;
    }

    try {
        const parsed = JSON.parse(text);
        const picked = jsonKey
            ? jsonKey.split('.').reduce((node, key) => (node == null ? undefined : node[key]), parsed)
            : parsed;

        return Number(picked);
    } catch {
        return NaN;
    }
}

function currentValue(topic) {
    const entry = values.get(topic);

    if (!entry || Date.now() - entry.receivedAt > CONFIG.maxValueAgeMs) {
        return null;
    }

    return entry.value;
}

async function uploadMeasurement() {
    const l1 = currentValue(CONFIG.l1Topic);
    const l2 = currentValue(CONFIG.l2Topic);
    const l3 = currentValue(CONFIG.l3Topic);
    const frequency = CONFIG.frequencyTopic ? currentValue(CONFIG.frequencyTopic) : null;
    const pvForecast = CONFIG.solarForecastTopic ? currentValue(CONFIG.solarForecastTopic) : null;

    // Do not report missing or implausible measurements.
    if (![l1, l2, l3].every((value) => Number.isFinite(value) && value >= 150 && value <= 300)) {
        console.warn('Ortsnetz-Auslastung: ungültige Spannung; Upload übersprungen');
        return;
    }

    const payload = {
        observed_at: new Date().toISOString(),
        latitude: CONFIG.latitude,
        longitude: CONFIG.longitude,
        l1_v: l1,
        l2_v: l2,
        l3_v: l3,
        integration_version: VERSION,
    };

    if (CONFIG.smartmeterModel) {
        payload.smartmeter_model = CONFIG.smartmeterModel;
    }

    if (CONFIG.plant_capacity_kwp > 0 && CONFIG.plant_capacity_kwp <= 1000) {
        payload.plant_capacity_kwp = CONFIG.plant_capacity_kwp;
    }

    if (Number.isFinite(pvForecast) && pvForecast >= 0) {
        const forecastKwh = pvForecast / 1000; // MQTT publishes Wh; the API expects kWh.

        // The API rejects the whole measurement when the forecast exceeds 10 kWh per kWp.
        if (forecastKwh <= 10 * (payload.plant_capacity_kwp ?? 0)) {
            payload.pv_forecast_kwh = forecastKwh;
        } else {
            console.warn(`Ortsnetz-Auslastung: PV-Prognose ${forecastKwh} kWh passt nicht zu plant_capacity_kwp; nicht übertragen`);
        }
    }

    if (Number.isFinite(frequency) && frequency >= 45 && frequency <= 55) {
        payload.grid_frequency_hz = frequency;
    }

    try {
        const response = await fetch(API_URL, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
            signal: AbortSignal.timeout(10000),
        });

        const body = await response.text();

        if (response.status === 202) {
            console.log(`Ortsnetz-Auslastung: Upload angenommen: ${body}`);

            let overall;
            try {
                overall = JSON.parse(body)?.status?.overall;
            } catch {
                overall = undefined;
            }

            if (overall === 'yellow') {
                console.warn('Ortsnetz-Auslastung: Ampelstatus gelb');
            }
        } else {
            console.warn(`Ortsnetz-Auslastung: unerwarteter HTTP-Status ${response.status}: ${body}`);
        }
    } catch (error) {
        console.warn(`Ortsnetz-Auslastung: Upload fehlgeschlagen: ${error}`);
    }
}

const topics = [CONFIG.l1Topic, CONFIG.l2Topic, CONFIG.l3Topic, CONFIG.frequencyTopic, CONFIG.solarForecastTopic].filter(Boolean);

const client = mqtt.connect(CONFIG.brokerUrl, {
    username: CONFIG.username || undefined,
    password: CONFIG.password || undefined,
    reconnectPeriod: 5000,
});

client.on('connect', () => {
    connectedAt = Date.now();
    client.subscribe(topics, (error) => {
        if (error) {
            console.warn(`Ortsnetz-Auslastung: Abonnement fehlgeschlagen: ${error}`);
        }
    });
    console.warn('Ortsnetz-Auslastung: MQTT verbunden');
});

client.on('error', (error) => {
    console.warn(`Ortsnetz-Auslastung: MQTT-Fehler: ${error}`);
});

client.on('message', (topic, payload, packet) => {
    // After subscribing, the broker sends its stored (retained) values. Their age is unknown, so only a first
    // forecast is accepted. Later messages are live, even if a broker (e.g. ioBroker) still sets the flag.
    if (packet.retain && Date.now() - connectedAt < RETAINED_WINDOW_MS
        && (topic !== CONFIG.solarForecastTopic || values.has(topic))) {
        console.info(`Ortsnetz-Auslastung: gespeicherter Wert aus ${topic} ignoriert, warte auf neuen Wert`);
        return;
    }

    const jsonKey = topic === CONFIG.solarForecastTopic ? CONFIG.solarForecastJsonKey : CONFIG.jsonKey;
    const value = parsePayload(payload, jsonKey);

    if (Number.isFinite(value)) {
        values.set(topic, { value, receivedAt: Date.now() });
        console.info(`Ortsnetz-Auslastung: Wert aus ${topic} empfangen: ${value}`);

        // Erster Upload, sobald alle Spannungen da sind; das Intervall beginnt dann neu
        if (!firstUploadDone && [CONFIG.l1Topic, CONFIG.l2Topic, CONFIG.l3Topic].every((name) => currentValue(name) !== null)) {
            firstUploadDone = true;
            uploadTimer.refresh();
            uploadMeasurement();
        }
    } else {
        console.warn(`Ortsnetz-Auslastung: Wert aus ${topic} nicht lesbar`);
    }
});

// Alle fünf Minuten
const uploadTimer = setInterval(uploadMeasurement, CONFIG.uploadIntervalMs);
