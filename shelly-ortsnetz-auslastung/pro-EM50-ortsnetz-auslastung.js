// Shelly Pro EM50 script for www.ortsnetz-auslastung.de/v1
//                       before enabling the script:
const la=null;        // insert your latitude here
const lo=null;        // insert your longitude here
const ca=null;        // insert your plant capacity in kWp here or leave null
const vd=230.0;       // legacy setting: only measured voltage is sent
const fd=50.0;        // legacy setting: only measured frequency is sent

const ur="https://www.ortsnetz-auslastung.de/v1/measurements";    // push url
const sc="Shelly Pro EM50";                                    // data source
const iv="EM50-0.1.2";                                  // integraton version
const ts=300000;                                           // timeslice in ms
const to=10;                                            // https push timeout
const lc=1;                // Bei lc=1 werden Infos in die Konsole ausgegeben
var pp=null;            // fixed value or calculated planned productin in kWh
const cv = typeof ca === "number" && ca > 0 && ca <= 1000;

function vc(v) { return typeof v === "number" && v >= 70 && v <= 300; }
function fc(v) { return typeof v === "number" && v >= 45 && v <= 55; }

function cb(result, errorCode, errorMessage) {
  if (errorCode !== 0) {
    console.log("Ortsnetz: upload failed:", errorMessage);
  } else if (!result || result.code !== 202) {
    console.log("Ortsnetz: HTTP", result ? result.code : "unknown");
  }
}

function pu() {
  let ev = Shelly.getComponentStatus("EM1", 0);
  // Calculate today's forecast here if needed, e.g. pp = 1.0.
  if (!ev || !vc(ev.voltage)) {
    if (lc === 1) console.log("Ortsnetz: EM voltage is unavailable or invalid");
    return;
  }

  let payload = {
    observed_at: (new Date()).toISOString(),
    latitude: la,
    longitude: lo,
    l1_v: ev.voltage,
    l2_v: -1,
    l3_v: -1,
    smartmeter_model: sc,
    integration_version: iv
  };
  if (fc(ev.freq)) payload.grid_frequency_hz = ev.freq;
  if (cv) payload.plant_capacity_kwp = ca;
  // Match the server's ratio check, including floating-point boundaries.
  if (cv && typeof pp === "number" && pp >= 0 && pp / ca <= 10) {
    payload.pv_forecast_kwh = pp;
  } else if (pp !== null && lc === 1) {
    console.log("Ortsnetz: forecast must be numeric, >=0 and <=10 kWh per kWp");
  }

  if (lc === 1) console.log(payload);
  try {
    Shelly.call("HTTP.POST", {
      url: ur,
      content_type: "application/json",
      ssl_ca: "*",
      timeout: to,
      body: JSON.stringify(payload)
    }, cb);
  } catch (e) {
    if (lc === 1) console.log("Ortsnetz: TryError:", e);
  }
}

if (typeof la !== "number" || !(la >= -90 && la <= 90) ||
    typeof lo !== "number" || !(lo >= -180 && lo <= 180)) {
  console.log("Ortsnetz: configure numeric latitude (la, -90 to 90) and longitude (lo, -180 to 180)");
} else {
  pu();
  Timer.set(ts, true, pu);
}
