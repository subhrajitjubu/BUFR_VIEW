const fs = require("fs");
const nodePath = require("path");
const ROOT = nodePath.join(__dirname, "..");
const html = fs.readFileSync(nodePath.join(ROOT, "index.html"), "utf8");
function slice(a, b) {
  const s = html.indexOf(a), e = html.indexOf(b);
  if (s < 0 || e < 0 || e <= s) { console.error("slice fail", a, b, s, e); process.exit(1); }
  return html.slice(s, e);
}
global.document = { addEventListener: function () {} };
eval(slice("var SND_SERIES", "var MANDATORY"));
eval(slice("function windText", "function visText"));

let fail = 0;
function check(name, cond) { console.log((cond ? "PASS" : "FAIL"), name); if (!cond) fail++; }

// --- chart orientation: surface (1000 hPa) at bottom, 10 hPa at top ---
const levels = [[1000, 20, 15], [850, 12, 8], [500, 0, -5], [100, -60, -70]];
const svg = soundingChart(levels);
const path = svg.match(/<path d="([^"]+)"/)[1];
const pts = [...path.matchAll(/[ML]([\d.]+) ([\d.]+)/g)].map(m => [parseFloat(m[1]), parseFloat(m[2])]);
console.log("path points:", JSON.stringify(pts));
check("surface point below top point (larger screen y)", pts[0][1] > pts[pts.length - 1][1]);
check("every step rises upward (y decreases as p drops)", pts.every((p, i) => i === 0 || p[1] < pts[i - 1][1]));
function labelY(p) {
  const m = svg.match(new RegExp('y="([\\d.]+)"[^>]*>' + p + "</text>"));
  return m ? parseFloat(m[1]) : null;
}
console.log("label1000 y:", labelY(1000), "label20 y:", labelY(20));
check("1000 hPa label below 20 hPa label", labelY(1000) > labelY(20));

// --- wind token parsing ---
let w = parseWindToken("30006KT");
check("30006KT", w.dir === 300 && w.spdKt === 6 && w.gustKt === null);
w = parseWindToken("24012G25KT");
check("24012G25KT gust", w.dir === 240 && w.spdKt === 12 && w.gustKt === 25);
w = parseWindToken("VRB03KT");
check("VRB03KT variable", w.dir === null && w.spdKt === 3);
w = parseWindToken("05003MPS");
check("05003MPS -> kt", w.dir === 50 && w.spdKt === 6);
w = parseWindToken("00000KT");
check("calm", w.dir === 0 && w.spdKt === 0);
check("junk token null", parseWindToken("Q1014") === null);

// --- metarWind from raw ---
w = metarWind("METAR VABB 120600Z 30006KT 4000 FU NSC 26/12 Q1014 NOSIG");
check("metarWind basic", w && w.dir === 300 && w.spdKt === 6);
w = metarWind("METAR XXXX 120600Z 28015G30KT 200V300 9999 NSC 20/10 Q1000");
check("metarWind gust+vary", w && w.gustKt === 30 && w.vary === "200 to 300 degrees");

// real station from feed
const feed = JSON.parse(fs.readFileSync(nodePath.join(ROOT, "data", "metar.json"), "utf8"));
const vabb = feed.stations.find(s => s.icao === "VABB");
w = metarWind(vabb.metar_raw);
console.log("VABB raw:", vabb.metar_raw);
console.log("VABB wind:", JSON.stringify(w));
check("VABB wind parsed", w && w.dir !== null && w.spdKt >= 0);

// --- barb svg ---
let b = windBarbSvg({ dir: 300, spdKt: 6, gustKt: null });
console.log("6kt barb:", b.slice(0, 300));
check("6kt: staff + half barb lines", (b.match(/<line/g) || []).length === 2);
check("6kt: no pennant", !b.includes("<polygon"));
b = windBarbSvg({ dir: 270, spdKt: 55, gustKt: null });
check("55kt: pennant polygon", b.includes("<polygon"));
check("55kt: staff+full+pennant lines", (b.match(/<line/g) || []).length >= 2);
b = windBarbSvg({ dir: 0, spdKt: 0, gustKt: null });
check("calm: circle only, no staff", b.includes("<circle") && !b.includes("<line"));
b = windBarbSvg({ dir: null, spdKt: 3, gustKt: null });
check("VRB: circle only", !b.includes("<line"));
b = windBarbSvg({ dir: 90, spdKt: 25, gustKt: null });
check("25kt: staff + 2 full + 1 half barb", (b.match(/<line/g) || []).length === 4);

console.log(fail ? `\n${fail} FAILURES` : "\nALL PASS");
process.exit(fail ? 1 : 0);
