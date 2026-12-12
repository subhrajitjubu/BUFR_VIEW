const fs = require("fs");
const nodePath = require("path");
const ROOT = nodePath.join(__dirname, "..");
const html = fs.readFileSync(nodePath.join(ROOT, "index.html"), "utf8");
const rowsEnd = html.indexOf("function popupHtml");
const start = html.indexOf("function aircraftSpeedKt");
const end = html.indexOf("var AircraftBarbs");
if (start < 0 || end < 0 || rowsEnd < 0) {
  console.error("markers not found", start, end, rowsEnd);
  process.exit(1);
}
function esc(value) {
  return String(value == null ? "" : value).replace(/[&<>"']/g, function (ch) {
    return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch];
  });
}
eval(html.slice(html.indexOf("function rowsHtml"), rowsEnd));
eval(html.slice(start, end));

let fail = 0;
function check(name, cond) {
  console.log((cond ? "PASS" : "FAIL"), name);
  if (!cond) fail++;
}

check("FL350 colour", aircraftColor(350) === "#dc2626");
check("FL100 colour", aircraftColor(100) === "#0891b2");
check("unknown FL colour", aircraftColor(null) === "#64748b");
check("spd_kt passthrough", aircraftSpeedKt({ spd_kt: 121.4 }) === 121.4);
check("spd m/s conversion", Math.abs(aircraftSpeedKt({ spd: 62.5 }) - 121.49) < 0.01);

const payload = JSON.parse(fs.readFileSync(nodePath.join(ROOT, "data", "aircraft.json"), "utf8"));
check("payload has reports", Array.isArray(payload.reports) && payload.reports.length > 0);
check("count matches", payload.count === payload.reports.length);

let bad = 0;
for (const r of payload.reports) {
  const okPos = Number.isFinite(r.lat) && Number.isFinite(r.lon) && Math.abs(r.lat) <= 90 && Math.abs(r.lon) <= 180;
  const okFl = r.fl === null || (Number.isInteger(r.fl) && r.fl >= 0 && r.fl <= 600);
  const okTemp = r.temp_c === null || (Number.isFinite(r.temp_c) && r.temp_c > -100 && r.temp_c < 50);
  const okWind = (r.dir === null && r.spd_kt === null) ||
    (Number.isFinite(r.dir) && Number.isFinite(r.spd_kt) && r.spd_kt >= 0 && r.spd_kt <= 400);
  const okSome = r.temp_c !== null || r.dir !== null;
  if (!okPos || !okFl || !okTemp || !okWind || !okSome) bad++;
}
check("all reports sane", bad === 0);

let badPop = 0;
for (const r of payload.reports) {
  const pop = aircraftPopup(r);
  if (pop.includes("NaN") || pop.includes("undefined")) badPop++;
}
check("popups clean", badPop === 0);

const withWind = payload.reports.find((r) => r.dir !== null && r.temp_c !== null);
check("wind+temp sample exists", !!withWind);
if (withWind) {
  const pop = aircraftPopup(withWind);
  check("sample popup has FL", pop.includes("FL" + withWind.fl));
  check("sample popup has wind", pop.includes(withWind.dir + "° at " + Math.round(withWind.spd_kt) + " kt"));
}

if (fail) {
  console.log("\n" + fail + " FAILED");
  process.exit(1);
}
console.log("\nALL PASS");
