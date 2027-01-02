/*
 * Ortsnetz-Auslastung for ioBroker JavaScript adapter
 * Version: 0.4.0
 *
 * Requires ioBroker.javascript >= 7.9.2 for httpPost() with statusCode.
 */

const CONFIG = {
    latitude: null, // required, e.g. 52.520008
    longitude: null, // required, e.g. 13.404954
    l1State: 'smartmeter.0.voltage_l1',
    l2State: 'smartmeter.0.voltage_l2', // set to '' when the phase is not measured
    l3State: 'smartmeter.0.voltage_l3', // set to '' when the phase is not measured
    frequencyState: 'smartmeter.0.frequency', // optional: set to '' when unavailable
    plantCapacityKwp: null, // optional fixed value, e.g. 10.0
    pvForecastState: '', // optional forecast data point in kWh, requires plantCapacityKwp
    smartmeterModel: '', // optional, e.g. 'Shelly Pro 3EM'
    batterySocState: '', // optional battery state of charge data point in percent
    batteryCapacityKwh: null, // optional usable battery capacity in kWh (0–150)
    gridPowerState: '', // optional total grid power in W: positive import, negative export
    publishEnergyData: false, // set to true to show battery and grid data on the public map
    maxAgeSeconds: 600, // ignore older live values, 0 = no limit
};

const API_URL = 'https://www.ortsnetz-auslastung.de/v1/measurements';
const VERSION = 'iobroker-0.4.0';
const UPLOAD_INTERVAL_MS = 5 * 60 * 1000;

// state.ts is the time of the last update, even when the value stayed the same
function isRecent(timestamp) {
    return !CONFIG.maxAgeSeconds || Date.now() - timestamp <= CONFIG.maxAgeSeconds * 1000;
}

function isToday(timestamp) {
    return new Date(timestamp).toDateString() === new Date().toDateString();
}

// Returns null when the data point is not configured, empty or too old
async function numberState(id, isCurrent) {
    const state = id ? await getStateAsync(id) : null;
    const value = state?.val;
    if (!(typeof value === 'number' || (typeof value === 'string' && value.trim())) || !isCurrent(state.ts)) {
        return null;
    }
    return Number(value);
}

async function energyState(id) {
    try {
        return await numberState(id, isRecent);
    } catch (error) {
        log(`Ortsnetz-Auslastung: optionaler Datenpunkt ${id} nicht lesbar: ${error}`, 'warn');
        return null;
    }
}

async function uploadMeasurement() {
    try {
        const phaseStates = [CONFIG.l1State, CONFIG.l2State, CONFIG.l3State];
        const [l1, l2, l3, frequency, pvForecast, batterySoc, gridPower] = await Promise.all([
            ...phaseStates.map((id) => numberState(id, isRecent)),
            numberState(CONFIG.frequencyState, isRecent),
            numberState(CONFIG.pvForecastState, isToday),
            energyState(CONFIG.batterySocState),
            energyState(CONFIG.gridPowerState),
        ]);

        // The API expects -1 for phases without a valid measurement and needs at least one valid phase.
        const voltages = [l1, l2, l3].map((value) => (Number.isFinite(value) && value >= 150 && value <= 300 ? value : -1));
        if (voltages.every((value) => value === -1)) {
            log('Ortsnetz-Auslastung: keine Phase mit aktueller, gültiger Spannung; Upload übersprungen', 'warn');
            return;
        }
        const missing = phaseStates.filter((id, index) => id && voltages[index] === -1);
        if (missing.length) {
            log(`Ortsnetz-Auslastung: keine aktuelle, gültige Spannung in ${missing.join(', ')}; Phase als -1 gesendet`, 'warn');
        }

        const payload = {
            observed_at: new Date().toISOString(),
            latitude: CONFIG.latitude,
            longitude: CONFIG.longitude,
            l1_v: voltages[0],
            l2_v: voltages[1],
            l3_v: voltages[2],
            integration_version: VERSION,
            publish_energy_data: CONFIG.publishEnergyData === true,
        };

        if (CONFIG.smartmeterModel) {
            payload.smartmeter_model = CONFIG.smartmeterModel;
        }
        if (Number.isFinite(frequency) && frequency >= 45 && frequency <= 55) {
            payload.grid_frequency_hz = frequency;
        }
        if (Number.isFinite(CONFIG.plantCapacityKwp) && CONFIG.plantCapacityKwp > 0 && CONFIG.plantCapacityKwp <= 1000) {
            payload.plant_capacity_kwp = CONFIG.plantCapacityKwp;
        }
        if (Number.isFinite(batterySoc) && batterySoc >= 0 && batterySoc <= 100) {
            payload.battery_soc_percent = batterySoc;
        }
        const { batteryCapacityKwh } = CONFIG;
        if (Number.isFinite(batteryCapacityKwh) && batteryCapacityKwh >= 0 && batteryCapacityKwh <= 150) {
            payload.battery_capacity = batteryCapacityKwh;
        }
        if (Number.isFinite(gridPower)) {
            payload.grid_power_w = gridPower;
        }
        if (Number.isFinite(pvForecast) && pvForecast >= 0) {
            // The API rejects the whole measurement when the forecast exceeds 10 kWh per kWp.
            if (pvForecast <= 10 * (payload.plant_capacity_kwp ?? 0)) {
                payload.pv_forecast_kwh = pvForecast;
            } else {
                log(`Ortsnetz-Auslastung: PV-Prognose ${pvForecast} kWh passt nicht zu plantCapacityKwp; nicht übertragen`, 'warn');
            }
        }

        httpPost(API_URL, payload, { timeout: 10000, headers: { 'Content-Type': 'application/json' } }, (error, response) => {
            if (error) {
                log(`Ortsnetz-Auslastung: Upload fehlgeschlagen: ${error}`, 'warn');
            } else if (response.statusCode !== 202) {
                log(`Ortsnetz-Auslastung: unerwarteter HTTP-Status ${response.statusCode}`, 'warn');
            }
        });
    } catch (error) {
        log(`Ortsnetz-Auslastung: Datenpunkt nicht lesbar: ${error}`, 'warn');
    }
}

if (Number.isFinite(CONFIG.latitude) && Number.isFinite(CONFIG.longitude)) {
    // Every five minutes counted from the script start, so that not all installations send at the same second
    setInterval(uploadMeasurement, UPLOAD_INTERVAL_MS);
    uploadMeasurement();
} else {
    log('Ortsnetz-Auslastung: bitte latitude und longitude im CONFIG-Block eintragen', 'warn');
}
