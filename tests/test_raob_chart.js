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
eval(slice("function parseWindToken", "function visText"));
eval(slice("var SND_SERIES", "var MANDATORY"));

let fail = 0;
function check(name, cond) { console.log((cond ? "PASS" : "FAIL"), name); if (!cond) fail++; }
function groupInner(svg, name) {
  const m = svg.match(new RegExp('data-series="' + name + '"[^>]*>([\\s\\S]*?)</g>'));
  return m ? m[1] : null;
}

// skew: same temperature at 1000 and 10 hPa should lean right going up
let svg = soundingChart([[1000, 20, 20], [10, 20, 20]]);
let path = svg.match(/<path d="([^"]+)"/)[1];
let pts = [...path.matchAll(/[ML]([\d.]+) ([\d.]+)/g)].map(m => [parseFloat(m[1]), parseFloat(m[2])]);
console.log("skew points (bottom->top):", JSON.stringify(pts));
check("isotherm leans right going up (skew)", pts[1][0] > pts[0][0] + 30);
check("surface at bottom (larger y)", pts[0][1] > pts[1][1]);

// isobar labels still surface-bottom
function labelY(s, p) {
  const m = s.match(new RegExp('y="([\\d.]+)"[^>]*>' + p + "</text>"));
  return m ? parseFloat(m[1]) : null;
}
check("1000 label below 20 label", labelY(svg, 1000) > labelY(svg, 20));

// series groups present
for (const name of ["t", "td", "wind", "labels"]) {
  check("group exists: " + name, groupInner(svg, name) !== null);
}

// state off at build renders display:none
SND_SERIES.td = false;
svg = soundingChart([[1000, 20, 15], [500, 0, -5], [100, -60, -70]]);
check("td hidden at build when state off", /data-series="td" style="display:none"/.test(svg));
check("t still visible when td off", !/data-series="t" style="display:none"/.test(svg));
SND_SERIES.td = true;

// wind barbs + labels at mandatory levels (speeds in m/s as stored)
const levels = [
  [1000, 20, 15, 270, 5],
  [850, 12, 8, 300, 10],
  [700, 5, 0, 240, 15],
  [500, 0, -5, null, null],
  [300, -30, -35, 260, 30],
  [100, -65, -75, 90, 3],
];
svg = soundingChart(levels);
const wind = groupInner(svg, "wind");
console.log("wind group snippet:", wind.slice(0, 320));
check("wind group has barbs (lines)", (wind.match(/<line/g) || []).length >= 4);
check("wind group has station circles", (wind.match(/<circle/g) || []).length === 5); // 500 missing wind
const labels = groupInner(svg, "labels");
const labelTexts = [...labels.matchAll(/>(-?[\d.]+°)<\/text>/g)].map(m => m[1]);
console.log("temp labels:", labelTexts.join(" "));
check("labels at surface+850+700+500+300+100", labelTexts.length === 6);
check("labels off state respected", (() => { SND_SERIES.labels = false; const s2 = soundingChart(levels); SND_SERIES.labels = true; return /data-series="labels" style="display:none"/.test(s2); })());

// no-wind sounding: wind group has only separator line
const calm = soundingChart([[1000, 20, 15, null, null], [500, 0, -5, null, null]]);
const calmWind = groupInner(calm, "wind");
check("no-wind: separator only, no circles", !calmWind.includes("<circle"));

// barbShapes mini geometry
const mini = barbShapes(270, 25, 0, 0, 14, "#6d28d9");
check("mini barb 25kt = staff+2full+1half", (mini.match(/<line/g) || []).length === 4);
check("mini barb west wind points left (tip x<0)", parseFloat(mini.match(/x2="(-?[\d.]+)"/)[1]) < 0);

// pickSoundingLevels: surface included, nearest within 60
const picked = pickSoundingLevels(levels);
check("picked pressures", JSON.stringify(picked.map(l => l[0])) === JSON.stringify([1000, 850, 700, 500, 300, 100]));

console.log(fail ? `\n${fail} FAILURES` : "\nALL PASS");
process.exit(fail ? 1 : 0);
