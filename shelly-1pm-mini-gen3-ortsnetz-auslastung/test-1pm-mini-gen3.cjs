const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { test } = require('node:test');

const source = fs.readFileSync(path.join(__dirname, 'shelly-1pm-mini-gen3-ortsnetz-auslastung.js'), 'utf8');
const readme = fs.readFileSync(path.join(__dirname, 'README.md'), 'utf8');
const startedAt = Date.parse('2026-12-01T10:00:00Z');

function device(script = source) {
  const requests = [];
  let reading = { voltage: 230, freq: 49.9 };
  let now = startedAt;
  let timer;
  const configured = script.replace('XX.XXXXXX', '52.52').replace('YY.YYYYYY', '13.4')
    .replace('capacity: null', 'capacity: 8').replace('battery: null', 'battery: 12');

  vm.runInNewContext(configured, {
    Date: class extends Date {
      constructor() { super(now); }
    },
    print() {},
    Shelly: {
      getComponentStatus: name => name === 'switch:0' ? reading : {},
      call(method, params, callback) {
        assert.equal(method, 'HTTP.POST');
        requests.push({ params, payload: JSON.parse(params.body), callback });
      }
    },
    Timer: {
      set(interval, repeat, callback) {
        assert.equal(interval, 15000);
        assert.equal(repeat, true);
        timer = callback;
      }
    }
  });

  return {
    requests,
    setReading(voltage, freq) { reading = { voltage, freq }; },
    tick(count = 1) {
      for (let i = 0; i < count; i++) {
        now += 15000;
        timer();
      }
    }
  };
}

test('the copyable README script matches the standalone script and has a valid upload URL', () => {
  const example = readme.split('```javascript\n')[1].split('\n```')[0];
  const expected = 'https://www.ortsnetz-auslastung.de/v1/measurements';
  assert.equal(device().requests[0].params.url, expected);
  assert.equal(device(example).requests[0].params.url, expected);
  assert.equal(example.trim(), source.trim());
});

test('initial metadata is sent again after HTTP and RPC errors until a 202 response', () => {
  const d = device();
  for (const [result, error] of [[{ code: 503 }, 0], [null, -104], [{ code: 202 }, 0]]) {
    const request = d.requests.at(-1);
    assert.equal(request.payload.smartmeter_model, 'Shelly 1PM Mini Gen3');
    assert.equal(request.payload.plant_capacity_kwp, 8);
    assert.equal(request.payload.battery_capacity, 12);
    request.callback(result, error, 'test response');
    d.tick(20);
  }
  assert.equal(d.requests.length, 4);
  for (const field of ['smartmeter_model', 'plant_capacity_kwp', 'battery_capacity']) {
    assert.equal(d.requests.at(-1).payload[field], undefined);
  }
});

test('an invalid final reading uses the last valid voltage sample and its timestamp', () => {
  const d = device();
  d.tick(18);
  d.setReading(240, 50.1);
  d.tick();
  d.setReading(400, 50.3);
  d.tick();

  const { payload } = d.requests[1];
  assert.equal(payload.l3_v, 240);
  assert.equal(payload.observed_at, new Date(startedAt + 19 * 15000).toISOString());
  assert.equal(payload.l3_v_min, 230);
  assert.equal(payload.l3_v_max, 240);
  assert.equal(payload.l3_v_avg, 230.53);
  assert.equal(payload.grid_frequency_hz, 50.1);

  d.tick(20);
  assert.equal(d.requests.length, 2);
});
