const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { test } = require('node:test');

const source = fs.readFileSync(path.join(__dirname, 'ortsnetz-auslastung.js'), 'utf8');
const SECOND = 1000, MINUTE = 60 * SECOND;
const [L1, L2, L3] = ['L1', 'L2', 'L3'].map((phase) => `mbmd/sdm1-1/Voltage/${phase}`);
const FREQUENCY = 'mbmd/sdm1-1/Frequency', FORECAST = 'evcc/site/forecast/solar';

// Runs the script with a fake clock, a fake broker connection and without network
function start(config = {}) {
    config = { latitude: 50, longitude: 10, ...config };
    const handlers = {}, uploads = [], logs = [];
    let now = 0, timer = null, exitCode = null;
    const log = (text) => logs.push(text);
    const sandbox = {
        require: (name) => {
            assert.equal(name, 'mqtt');
            return { connect: () => ({ on: (event, callback) => { handlers[event] = callback; }, subscribe: () => {} }) };
        },
        process: { exit: (code) => { exitCode = code; throw new Error('exit'); } },
        console: { log, info: log, warn: log, error: log },
        Date: class extends Date { static now() { return now; } },
        AbortSignal: { timeout: () => undefined },
        fetch: async (url, options) => {
            uploads.push({ at: now, ...JSON.parse(options.body) });
            return { status: 202, text: async () => '{}' };
        },
        setInterval: (callback, ms) => {
            timer = { callback, ms, next: now + ms, refresh() { this.next = now + ms; } };
            return timer;
        },
    };
    try {
        vm.runInNewContext(source.replace('\n};', `,\n    ...${JSON.stringify(config)},\n};`), sandbox);
    } catch (error) {
        assert.equal(error.message, 'exit');
    }

    const send = (topic, value, retain = false) => handlers.message(topic, Buffer.from(String(value)), { retain });
    return {
        uploads, logs, send,
        exitCode: () => exitCode,
        connected: () => 'connect' in handlers,
        connect: () => handlers.connect(),
        voltages: (value, retain) => [L1, L2, L3].forEach((topic) => send(topic, value, retain)),
        wait: (ms) => {
            for (const end = now + ms; now < end; now += SECOND) {
                if (now >= timer.next) {
                    timer.next += timer.ms;
                    timer.callback();
                }
            }
        },
    };
}

test('first upload when all voltages have arrived, then every five minutes', () => {
    const script = start();
    script.connect();
    script.wait(20 * SECOND);
    script.send(L1, 230.1);
    script.send(L2, 229.9);
    assert.equal(script.uploads.length, 0);
    script.send(L3, 230.4);
    script.send(FREQUENCY, 50.01);
    const { observed_at, ...upload } = script.uploads[0];
    assert.deepEqual(upload, { at: 20 * SECOND, latitude: 50, longitude: 10, l1_v: 230.1, l2_v: 229.9, l3_v: 230.4, integration_version: 'mqtt-0.3.1' });
    script.wait(5 * MINUTE + SECOND);
    assert.deepEqual(script.uploads.map(({ at }) => at), [20 * SECOND, 20 * SECOND + 5 * MINUTE]);
    assert.equal(script.uploads[1].grid_frequency_hz, 50.01);
});

test('a reconnect neither uploads nor renews stored values', () => {
    const script = start();
    script.connect();
    script.voltages(230);
    for (let i = 0; i < 120; i++) { // one reconnect every 7 seconds, the meter is silent
        script.wait(7 * SECOND);
        script.connect();
        script.voltages(230, true);
    }
    assert.deepEqual(script.uploads.map(({ at }) => at), [0, 5 * MINUTE]);
});

test('a broker that marks live values as retained works 30 seconds after connecting', () => {
    const script = start();
    script.connect();
    script.voltages(231, true);
    script.wait(31 * SECOND);
    assert.equal(script.uploads.length, 0);
    script.voltages(230, true);
    assert.equal(script.uploads[0].l1_v, 230);
});

test('a retained forecast is only accepted once and not renewed by a reconnect', () => {
    const script = start({ plant_capacity_kwp: 5 });
    const forecast = '{"today":{"energy":24500}}';
    script.connect();
    script.send(FORECAST, forecast, true);
    script.voltages(230);
    script.wait(4 * MINUTE);
    script.connect();
    script.send(FORECAST, forecast, true);
    script.voltages(230);
    script.wait(2 * MINUTE);
    script.voltages(230);
    script.wait(5 * MINUTE);
    assert.deepEqual(script.uploads.map((upload) => upload.pv_forecast_kwh), [24.5, 24.5, undefined]);
});

test('the forecast needs the plant size and at most 10 kWh per kWp', () => {
    const upload = (forecast, plant_capacity_kwp) => {
        const script = start({ plant_capacity_kwp, solarForecastJsonKey: '' });
        script.connect();
        script.send(FORECAST, forecast);
        script.voltages(230);
        return script.uploads[0];
    };
    assert.equal(upload(50000, 5).pv_forecast_kwh, 50);
    assert.equal(upload(50000, 5).plant_capacity_kwp, 5);
    assert.equal(upload(0, 5).pv_forecast_kwh, 0);
    assert.ok(!('pv_forecast_kwh' in upload(50001, 5)));
    assert.ok(!('pv_forecast_kwh' in upload('', 5)), 'an empty payload is not a forecast of 0');
    assert.ok(!('pv_forecast_kwh' in upload(24500, null)));
    assert.ok(!('plant_capacity_kwp' in upload(24500, null)));
});

test('without coordinates the script stops with a message', () => {
    const script = start({ latitude: null });
    assert.equal(script.exitCode(), 1);
    assert.equal(script.connected(), false);
    assert.ok(script.logs[0].includes('latitude'));
    assert.equal(start({ latitude: '50.1', longitude: '10' }).connected(), true, 'coordinates in quotes keep working');
});
