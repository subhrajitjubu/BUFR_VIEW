const fs = require("fs");
const nodePath = require("path");
const ROOT = nodePath.join(__dirname, "..");
const html = fs.readFileSync(nodePath.join(ROOT, "index.html"), "utf8");

function slice(startMarker, endMarker) {
  const start = html.indexOf(startMarker);
  const end = html.indexOf(endMarker);
  if (start < 0 || end < 0) {
    console.error("markers not found", startMarker, startMarker.length, end);
    process.exit(1);
  }
  return html.slice(start, end);
}

eval(slice("var VIS_STYLE", "var layer = L.layerGroup()"));
eval(slice("var SIGMET_COLORS", "function sigmetPopup"));

let fail = 0;
function check(name, cond) {
  console.log((cond ? "PASS" : "FAIL"), name);
  if (!cond) fail++;
}
function near(a, b, eps) {
  return Math.abs(a - b) <= (eps == null ? 1e-9 : eps);
}
function info(raw) {
  return visInfo({ metar_raw: raw });
}

let v = info("METAR VAAH 121530Z 00000KT 4000 FU NSC 22/13 Q1014 NOSIG");
check("metric 4000 -> 4 km", v && near(v.km, 4) && v.level === "mist");

v = info("METAR VIDP 121530Z 27005KT CAVOK 24/10 Q1014");
check("CAVOK -> 10 km", v && near(v.km, 10) && v.level === "good");

v = info("METAR VABB 121530Z 09004KT 9999 SCT020 27/20 Q1012");
check("9999 -> 10 km", v && near(v.km, 10));

v = info("METAR VILK 121530Z 00000KT 0800 FG VV002 12/12 Q1015");
check("0800 -> 0.8 km fog", v && near(v.km, 0.8) && v.level === "fog" && v.label === "800m");

v = info("METAR VECC 121530Z 00000KT 0000 FG VV001 11/11 Q1016");
check("0000 -> <50 m", v && near(v.km, 0.05) && v.label === "<50m");

v = info("METAR KAAA 121530Z 00000KT 10SM CLR 22/10 A3000");
check("10SM -> 16.09 km", v && near(v.km, 16.09344, 1e-6));

v = info("METAR KBBB 121530Z 00000KT 1/2SM FG 05/05 A3000");
check("1/2SM -> 0.80 km", v && near(v.km, 0.804672, 1e-6) && v.level === "fog");

v = info("METAR KCCC 121530Z 00000KT 1 1/2SM BR 05/05 A3000");
check("1 1/2SM -> 2.41 km", v && near(v.km, 2.414016, 1e-6) && v.level === "mist");

v = info("METAR KDDD 121530Z 00000KT M1/4SM FG 05/05 A3000");
check("M1/4SM -> 0.40 km", v && near(v.km, 0.402336, 1e-6));

v = info("METAR VEEE 121530Z 00000KT RMK 0800");
check("no visibility before RMK -> null", v === null);

check("SIGMET TS colour", sigmetColor("TS") === "#dc2626");
check("SIGMET unknown colour", sigmetColor("XYZ") === "#6b7280");

const sig = JSON.parse(fs.readFileSync(nodePath.join(ROOT, "data", "sigmet.json"), "utf8"));
check("SIGMET collection has features", Array.isArray(sig.features) && sig.features.length > 0);
for (const f of sig.features) {
  const ring = f.geometry.coordinates[0];
  check("closed ring " + f.properties.fir, ring[0][0] === ring[ring.length - 1][0] && ring[0][1] === ring[ring.length - 1][1]);
  check("India window " + f.properties.fir, ring.some((c) => c[0] >= 60 && c[0] <= 102 && c[1] >= 0 && c[1] <= 42));
  check("hazard colour " + f.properties.hazard, /^#[0-9a-f]{6}$/.test(sigmetColor(f.properties.hazard)));
}

if (fail) {
  console.log("\n" + fail + " FAILED");
  process.exit(1);
}
console.log("\nALL PASS");
