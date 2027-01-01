const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { test } = require("node:test");
const { runInNewContext } = require("node:vm");

const invalidLocations = [[null, 13.4], ["", ""], ["52.52", 13.4], [91, 13.4], [52.52, -181], [NaN, 0]];
const literal = (value) => typeof value === "number" ? String(value) : JSON.stringify(value);

for (const filename of ["PMmini-ortznetz-auslastung.js", "plugs-gen3-ortsnetz-auslastung.js"]) {
    test(`${filename} only starts with valid coordinates`, () => {
        const source = readFileSync(join(__dirname, "shelly-ortsnetz-auslastung", filename), "utf8");
        for (const [latitude, longitude] of [...invalidLocations, [0, -180]]) {
            const requests = [];
            const timers = [];
            runInNewContext(source.replace("latitude: null", `latitude: ${literal(latitude)}`)
                .replace("longitude: null", `longitude: ${literal(longitude)}`), {
                Shelly: {
                    getComponentStatus: () => ({ voltage: 230, a_voltage: 230, freq: 50 }),
                    call: (method, options) => requests.push(JSON.parse(options.body)),
                },
                Timer: { set: (interval) => timers.push(interval) },
                console: { log() {} },
            });
            if (latitude === 0 && longitude === -180) {
                assert.deepEqual(timers, [300000]);
                assert.deepEqual(requests.map(p => [p.latitude, p.longitude]), [[0, -180]]);
            } else {
                assert.deepEqual(requests, []);
                assert.deepEqual(timers, []);
            }
        }
    });
}

function nodeRedPayload(latitude, longitude, capacity = null, forecast = null) {
    const nodes = JSON.parse(readFileSync(join(
        __dirname, "victron-gx-ortsnetz-auslastung-node-red", "Ortsnetz-Auslastung.json",
    ), "utf8"));
    let source = nodes.find(node => node.name === "Messung erstellen").func;
    for (const [key, value] of Object.entries({
        LATITUDE: latitude, LONGITUDE: longitude, PLANT_KWP: capacity, PV_FORECAST_KWH: forecast,
    })) {
        source = source.replace(`const ${key} = null;`, `const ${key} = ${literal(value)};`);
    }
    const flow = { get: () => ({ "grid L1": { v: 230, t: Date.now() } }) };
    const node = { status() {}, warn() {} };
    return new Function("flow", "node", source)(flow, node)?.payload;
}

test("Victron Node-RED blocks invalid coordinates and accepts zero", () => {
    for (const [latitude, longitude] of invalidLocations) {
        assert.equal(nodeRedPayload(latitude, longitude), undefined);
    }
    const payload = nodeRedPayload(0, -180);
    assert.deepEqual([payload.latitude, payload.longitude, payload.l1_v], [0, -180, 230]);
});

test("Victron Node-RED omits invalid PV metadata while keeping phase readings", () => {
    for (const [capacity, forecast, expectedCapacity, expectedForecast] of [
        [null, 20, undefined, undefined],
        [0, 0, undefined, undefined],
        [-1, 0, undefined, undefined],
        [1001, 20, undefined, undefined],
        ["10", 20, undefined, undefined],
        [10, -1, 10, undefined],
        [10, 100.01, 10, undefined],
        [10, 0, 10, 0],
        [10, 100, 10, 100],
    ]) {
        const payload = nodeRedPayload(52.52, 13.4, capacity, forecast);
        assert.deepEqual(
            [payload.l1_v, payload.plant_capacity_kwp, payload.pv_forecast_kwh],
            [230, expectedCapacity, expectedForecast],
        );
    }
});
