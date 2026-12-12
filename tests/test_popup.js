const fs = require("fs");
const nodePath = require("path");
const ROOT = nodePath.join(__dirname, "..");
const html = fs.readFileSync(nodePath.join(ROOT, "index.html"), "utf8");
const start = html.indexOf("var SND_SERIES");
const end = html.indexOf("function renderGps");
if (start < 0 || end < 0) { console.error("markers not found", start, end); process.exit(1); }
const code = html.slice(start, end);
function esc(value) {
  return String(value == null ? "" : value).replace(/[&<>"']/g, function (ch) {
    return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch];
  });
}
global.document = { addEventListener: function () {} };
eval(html.slice(html.indexOf("function parseWindToken"), html.indexOf("function visText")));
eval(code);

const adp = JSON.parse(fs.readFileSync(nodePath.join(ROOT, "data", "adpupa.json"), "utf8"));
const gps = JSON.parse(fs.readFileSync(nodePath.join(ROOT, "data", "gpsipw.json"), "utf8"));

let fail = 0;
function check(name, cond) { console.log((cond ? "PASS" : "FAIL"), name); if (!cond) fail++; }

for (const s of adp.stations) {
  const pop = raobPopup(s, adp.cycle);
  check(`raob popup ${s.wmo}`, pop.includes("<svg") && pop.includes("<path") && !pop.includes("NaN") && !pop.includes("undefined") && pop.includes(s.name.replace(/&/g,"&amp;")));
  check(`  GFS cycle ${s.wmo}`, pop.includes("GFS " + adp.cycle + " dump"));
  const rows = (pop.match(/<tr>/g) || []).length;
  check(`  table rows ${s.wmo}: ${rows}`, rows >= 2);
}
const delhi = adp.stations.find(s => s.wmo === 42182);
const chart = soundingChart(delhi.levels);
console.log("chart path sample:", (chart.match(/<path d="([^"]{0,80})/) || [])[1]);
console.log("delhi popup table rows:", (raobPopup(delhi, adp.cycle).match(/<tr>/g) || []).length);

for (const s of gps.stations) {
  const pop = gpsPopup(s);
  check(`gps popup ${s.name}`, pop.includes(s.name) && pop.includes(s.pw_mm + " mm") && !pop.includes("undefined"));
  const c = pwStyle(s.pw_mm);
  check(`  pwStyle ${s.name} ${s.pw_mm} -> ${c.bg}`, /^#[0-9a-f]{6}$/.test(c.bg));
}
console.log(fail ? `\n${fail} FAILURES` : "\nALL PASS");
process.exit(fail ? 1 : 0);
