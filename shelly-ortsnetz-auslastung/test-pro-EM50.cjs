const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { test } = require('node:test');

const source = fs.readFileSync(path.join(__dirname, 'pro-EM50-ortsnetz-auslastung.js'), 'utf8');
const literal = (value) => typeof value === 'number' ? String(value) : JSON.stringify(value);

function device(options = {}) {
  const requests = [], timers = [], reads = [];
  let status = { voltage: 230, freq: 50 };
  const configured = {
    la: 52.52, lo: 13.4, ca: null, pp: null, ...options,
  };
  let script = source;
  for (const [key, value] of Object.entries(configured)) {
    script = script.replace(`${key}=null;`, `${key}=${literal(value)};`);
  }
  const context = vm.createContext({
    console: { log() {} },
    Shelly: {
      getComponentStatus: (...component) => {
        reads.push(component);
        return status;
      },
      call: (method, params, callback) => {
        requests.push({ method, payload: JSON.parse(params.body), timeout: params.timeout });
        callback({ code: 202 }, 0, '');
      }
    },
    Timer: { set: (interval, repeat, tick) => timers.push({ interval, repeat, tick }) }
  });
  vm.runInContext(script, context);
  return {
    requests, timers, reads,
    setStatus: value => { status = value; },
    setForecast: value => vm.runInContext(`pp = ${literal(value)};`, context),
    tick: () => timers[0].tick(),
    lastPayload: () => requests[requests.length - 1].payload
  };
}

test('requires numeric coordinates in range before reading or scheduling', () => {
  for (const [la, lo] of [[null, 13.4], [52.52, null], ['', ''], ['52.52', 13.4],
    [NaN, 13.4], [52.52, Infinity], [91, 13.4], [52.52, -181]]) {
    const d = device({ la, lo });
    assert.deepEqual(d.reads, []);
    assert.deepEqual(d.requests, []);
    assert.deepEqual(d.timers, []);
  }
  const d = device({ la: 0, lo: -180 });
  assert.deepEqual([d.lastPayload().latitude, d.lastPayload().longitude], [0, -180]);
  assert.equal(d.requests[0].method, 'HTTP.POST');
  assert.equal(d.requests[0].timeout, 10);
  assert.equal(d.timers[0].interval, 300000);
  assert.equal(d.timers[0].repeat, true);
  assert.ok(Number.isFinite(Date.parse(d.lastPayload().observed_at)));
});

test('keeps sending voltage when frequency is absent or invalid', () => {
  const d = device();
  for (const freq of [undefined, null, 0, '50', NaN, 44.99, 55.01, 60]) {
    const previousCount = d.requests.length;
    d.setStatus({ voltage: 230, freq });
    d.tick();
    assert.equal(d.requests.length, previousCount + 1);
    const payload = d.lastPayload();
    assert.deepEqual([payload.l1_v, payload.l2_v, payload.l3_v], [230, -1, -1]);
    assert.equal(Object.hasOwn(payload, 'grid_frequency_hz'), false);
  }
  for (const freq of [45, 50, 55]) {
    d.setStatus({ voltage: 230, freq });
    d.tick();
    assert.equal(d.lastPayload().grid_frequency_hz, freq);
  }
  const previousCount = d.requests.length;
  d.setStatus(null);
  d.tick();
  d.setStatus({ voltage: 0, freq: 50 });
  d.tick();
  assert.equal(d.requests.length, previousCount);
});

test('omits PV metadata with missing or invalid plant capacity', () => {
  for (const ca of [null, 0, -1, 1001, '10', '', true, NaN, Infinity]) {
    const payload = device({ ca, pp: 20 }).lastPayload();
    assert.equal(Object.hasOwn(payload, 'plant_capacity_kwp'), false);
    assert.equal(Object.hasOwn(payload, 'pv_forecast_kwh'), false);
  }
});

test('only sends numeric forecasts that satisfy the API ratio', () => {
  const d = device({ ca: 10, pp: 80 });
  assert.equal(d.lastPayload().plant_capacity_kwp, 10);
  assert.equal(d.lastPayload().pv_forecast_kwh, 80);
  for (const value of [0, 100, null, '', true, false, '20', NaN, Infinity, -1, 100.01]) {
    d.setForecast(value);
    d.tick();
    assert.equal(d.lastPayload().pv_forecast_kwh, value === 0 || value === 100 ? value : undefined);
  }
  const boundary = device({ ca: 0.49, pp: 4.9 }).lastPayload();
  assert.equal(boundary.plant_capacity_kwp, 0.49);
  assert.equal(Object.hasOwn(boundary, 'pv_forecast_kwh'), false);
});
