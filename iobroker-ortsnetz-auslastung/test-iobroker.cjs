const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { test } = require('node:test');

const source = fs.readFileSync(path.join(__dirname, 'ortsnetz-auslastung.js'), 'utf8');
const NOW = Date.parse('2026-12-27T12:00:00');
const MINUTE = 60 * 1000;

// Runs the script with fake ioBroker functions. states: { id: value } or { id: { val, ts } }
async function run(states, config = {}) {
    config = { latitude: 50, longitude: 10, ...config };
    const requests = [], logs = [], timers = [];
    class FakeDate extends Date {
        constructor(...args) { super(...(args.length ? args : [NOW])); }
        static now() { return NOW; }
    }
    const configured = source.replace('\n};', `\n    ...${JSON.stringify(config)},\n};`);
    vm.runInNewContext(configured, {
        Date: FakeDate,
        getStateAsync: async (id) => {
            const state = states[id];
            return state === undefined || state?.ts ? state : { val: state, ts: NOW };
        },
        httpPost: (url, payload, options, callback) => {
            requests.push(payload);
            callback(null, { statusCode: 202 });
        },
        log: (text) => logs.push(text),
        setInterval: (callback, ms) => timers.push(ms),
    });
    await new Promise(setImmediate);
    return { payload: requests[0], logs, timers };
}

const L1 = 'smartmeter.0.voltage_l1', L2 = 'smartmeter.0.voltage_l2', L3 = 'smartmeter.0.voltage_l3';
const FREQUENCY = 'smartmeter.0.frequency';
const VOLTAGES = { [L1]: 230.1, [L2]: 229.9, [L3]: 230.4 };
const phases = (payload) => [payload.l1_v, payload.l2_v, payload.l3_v];

test('three phases, sent at start and then every 300 seconds', async () => {
    const { payload, logs, timers } = await run({ ...VOLTAGES, [FREQUENCY]: 50.01 });
    assert.deepEqual(phases(payload), [230.1, 229.9, 230.4]);
    assert.equal(payload.grid_frequency_hz, 50.01);
    assert.equal(payload.integration_version, 'iobroker-0.3.0');
    assert.ok(!('smartmeter_model' in payload));
    assert.deepEqual(logs, []);
    assert.deepEqual(timers, [300000]);
});

test('single-phase meter sends -1 for the other phases without a warning', async () => {
    const { payload, logs } = await run({ [L1]: 230.1 }, { l2State: '', l3State: '' });
    assert.deepEqual(phases(payload), [230.1, -1, -1]);
    assert.deepEqual(logs, []);
});

test('an old or implausible phase is sent as -1 and named in the log', async () => {
    for (const l2 of [{ val: 229.9, ts: NOW - 11 * MINUTE }, 0, 301, null, '', undefined]) {
        const { payload, logs } = await run({ ...VOLTAGES, [L2]: l2 });
        assert.deepEqual(phases(payload), [230.1, -1, 230.4]);
        assert.equal(logs.length, 1);
        assert.ok(logs[0].includes(L2));
    }
});

test('nothing is sent when all voltages are old', async () => {
    const old = (val) => ({ val, ts: NOW - 3 * 24 * 60 * MINUTE });
    const states = { [L1]: old(230.1), [L2]: old(229.9), [L3]: old(230.4) };
    const { payload, logs } = await run(states);
    assert.equal(payload, undefined);
    assert.equal(logs.length, 1);
    assert.ok((await run(states, { maxAgeSeconds: 0 })).payload, 'maxAgeSeconds 0 switches the check off');
});

test('an old frequency is left out', async () => {
    const { payload } = await run({ ...VOLTAGES, [FREQUENCY]: { val: 50, ts: NOW - 11 * MINUTE } });
    assert.ok(!('grid_frequency_hz' in payload));
});

test('PV forecast needs the plant size, today\'s date and at most 10 kWh per kWp', async () => {
    const forecast = async (value, plantCapacityKwp) =>
        (await run({ ...VOLTAGES, forecast: value }, { pvForecastState: 'forecast', plantCapacityKwp })).payload.pv_forecast_kwh;
    assert.equal(await forecast(24.5, 10), 24.5);
    assert.equal(await forecast({ val: 24.5, ts: NOW - 6 * 60 * MINUTE }, 10), 24.5);
    assert.equal(await forecast(100, 10), 100);
    assert.equal(await forecast(0, 10), 0);
    assert.equal(await forecast({ val: 24.5, ts: NOW - 24 * 60 * MINUTE }, 10), undefined);
    assert.equal(await forecast(24500, 10), undefined);
    assert.equal(await forecast(24.5, null), undefined);
});

test('without coordinates nothing is sent', async () => {
    const { payload, logs, timers } = await run(VOLTAGES, { latitude: null });
    assert.equal(payload, undefined);
    assert.deepEqual(timers, []);
    assert.equal(logs.length, 1);
});
