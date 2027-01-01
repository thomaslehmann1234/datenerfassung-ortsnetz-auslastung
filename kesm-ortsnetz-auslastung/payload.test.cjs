const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { test } = require("node:test");

const flowFiles = [
    "kesm-read-flexible.json",
    "kesm-with-local-dashboard.json",
    "kesm.js",
];

for (const filename of flowFiles) {
    test(`${filename} preserves valid phase voltages across the API range`, () => {
        const flow = JSON.parse(readFileSync(join(__dirname, filename), "utf8"));
        const payloadNode = flow.find((node) => node.name === "Payload für API bauen");
        const configuredSource = payloadNode.func
            .replace("const LATITUDE = null;", "const LATITUDE = 52.52;")
            .replace("const LONGITUDE = null;", "const LONGITUDE = 13.4;");
        const build = new Function("msg", "node", configuredSource);
        const node = { status() {}, warn() {} };
        const send = (L1, L2, L3) => build({ payload: { L1, L2, L3, Hz: 50 } }, node);
        const phases = ({ payload }) => [payload.l1_v, payload.l2_v, payload.l3_v];

        assert.deepEqual(phases(send(145, 230.14, 305)), [145, 230.1, 305]);
        assert.deepEqual(phases(send(110, 110, 110)), [110, 110, 110]);
        assert.deepEqual(phases(send(0.001, 500, 500.01)), [0.001, 500, -1]);
        assert.deepEqual(phases(send(0, 230, undefined)), [-1, 230, -1]);
        assert.equal(send(0, NaN, 501), null);
    });
}
