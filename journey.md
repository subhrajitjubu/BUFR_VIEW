# Journey — metar_html

Chronological log of decisions, findings and dead ends. Newest entries at the bottom.

---

## 2026-12-12 — Session start

**Requested:** build METAR/TAF material over India in HTML form (`metar_html/`).

**First sub-goal:** establish how many Indian stations actually publish METAR and TAF, and list them.

**Method chosen:**
- Query `aviationweather.gov/api/data/metar` and `.../taf` with a bbox covering India so island stations (Lakshadweep, Andaman) are included.
- Filter to ICAO location indicators allocated to India: `VA`, `VE`, `VI`, `VO`.
- Reason for the prefix filter: neighbouring states use different blocks — VG (Bangladesh), VN (Nepal), VC (Sri Lanka), VR (Maldives), VQ (Bhutan), OP (Pakistan), OA (Afghanistan), VY (Myanmar). A bbox alone would wrongly include them.

---

## Station inventory — what actually happened

### Dead end 1: bbox parameter order
First call used `bbox=66,5,98,38` and returned Murmansk and Norwegian offshore platforms. The API expects `minLat,minLon,maxLat,maxLon`. Correct call is `bbox=5,66,38,98`.

### Dead end 2: bbox queries are incomplete
Even with the right bbox:
- METAR returned 202 reports total, only 25 unique Indian stations.
- TAF returned 35, only 25 Indian.
- A direct `ids=` query for all 179 Indian codes returned **106** stations reporting METAR within 6 h, and **153** returning a TAF.

Conclusion: the `bbox` filter on this API is not a reliable inventory tool. Use the station catalogue plus explicit ID queries.

### Authoritative source found
`https://aviationweather.gov/data/cache/stations.cache.json` — 9,968 records, each with `country`, `siteType` array (`METAR`/`TAF`), lat/lon, WMO id, IATA id. Filtering `country = IN` and dropping one junk record (`VEHO`, site name `UNK`, coordinates `-99.99/-99.99`) gives the catalogue below.

### Results (2026-12-12 04:44 UTC)

| Metric | Count |
|---|---|
| Indian stations in catalogue | 179 |
| Flagged METAR | 152 |
| Flagged TAF | 157 |
| Both METAR + TAF | 132 |
| Reporting METAR now (last 3 h) | 106 |
| TAF currently valid | 114 |
| Both live now | 78 |

### Data-quality caveats to carry into the HTML build
- The catalogue contains **legacy/superseded ICAO codes** that duplicate a live airport:
  - `VEPB` (Port Blair, old) vs `VOPB` (current)
  - `VABM` (Belgaum, old) vs `VOBM` (Belagavi, current)
  - `VARK` (Rajkot, old) vs `VAHS` (Rajkot Intl, current)
  - `VAGO` (Goa, old) vs `VOGO` (Dabolim) and `VOGA` (Mopa/Manohar)
  - `VABI` and `VEBU` (both Bilaspur, same coordinates)
  - `VIAL` and `VEAB` (both Allahabad/Bamhra)
  - `VIBN` and `VEBN` (both Varanasi)
  - `VIUD` and `VAUD` (both Udaipur/Dabok)
  - `VOBG` (HAL, old Bengaluru) vs `VOBL`
- Some TAFs in the feed are **stale** (e.g. `VAAM` last issued 18 Nov, `VABP` 08 Dec). Freshness must be checked per record with `issueTime` / `validTimeTo`, not assumed.
- Station names in the catalogue have typos (`Bangaluru`, `Bhantinda`, `Vizagapatam`) and occasional double spaces. Do not use them as a display-name source without cleaning.

**Next:** document METAR/TAF grammar for the decoder, then decide page architecture.

---

## 2026-12-12 — Map build (`index.html`)

**Goal:** plot all 179 stations over an India map in HTML + JS.

**Stack:** Leaflet 1.9.4 from unpkg, OpenStreetMap raster tiles, plain JS, no build step.

**Decision: embed the data inline.** `fetch()` of a local JSON file fails under `file://` (CORS), and the page should open by double-click. So the 179 records are injected into `const STATIONS = [...]` at generation time by `gen_map.ps1`.

### Dead end: CARTO basemap
First attempt used `{s}.basemaps.cartocdn.com/light_all/...`. Headless screenshot showed the whole map covered in "API KEY REQUIRED" watermark tiles — CARTO now gates that endpoint. Switched to `tile.openstreetmap.org`, which needs no key.

### Fix: initial zoom too far out
Hardcoded `INDIA_BOUNDS` (5.5-37.5 N, 66.5-98.5 E) plus 300 px sidebar padding forced zoom 4, showing Africa and China. Replaced with bounds computed from the actual station coordinates and a responsive `fitMap()`. Now lands on zoom 5 with India filling the frame; the Reset button calls the same function.

### Verification (headless Chrome screenshots)
- 179 markers render in the right places, colour-coded 78 green (both live), 28 blue (METAR only), 36 amber (TAF only), 37 grey (catalogue only).
- Popup for `VABB` checked: badges, observation time, raw METAR, TAF issue/validity, raw TAF, coordinates all correct.
- JS syntax checked with `node --check`; embedded payload parsed back out and re-validated in Node (179 records, bbox inside India, no out-of-range coordinates).

### Known limitations
- Tiles need internet. The page is otherwise self-contained.
- Legacy codes share coordinates with their replacements (`VEPB`/`VOPB`), so those markers stack; only the top one is clickable at low zoom.

**Next:** decoder for the raw METAR/TAF strings.

---

## 2026-12-12 — Map v2: temperature/rain badges + decoded popups

**Requested changes:** remove region-style filters and always show all stations; decode the report when a station is clicked, with an option to see the original message; replace plain dots with temperature and rainfall at each METAR location.

**Decisions:**
- Removed the status checkboxes, FIR checkboxes and search box. All 179 stations are always rendered; the panel now only holds the legend and a reset-view button.
- Markers are `divIcon` badges showing the rounded temperature in C. Fill comes from a multi-stop ramp (dark blue at -10 C, cyan at 10, yellow at 18, orange at 26, red at 34-45), with dark text auto-selected on light fills via luminance.
- Precipitation: **METAR does not contain rainfall accumulation**, only present weather. Implemented a dot whose size and shade follow the reported intensity (light / moderate / heavy). Current snapshot: 3 stations (Leh `-SN`, Dehradun `-RA`, Tirupati `-RA`). The legend says this explicitly so the map is not read as a rainfall-total map.
- Stations without a current METAR render as small grey dashes, at reduced size, so they do not clutter the temperature picture.
- Popup now decodes client-side. METAR: report type, station, time, wind (with gusts and variability), RVR, visibility, weather, cloud layers, temperature, dew point, QNH, trend, remarks. TAF: header plus per-group decoding for initial, FM, BECMG, TEMPO and PROB30/40. Each block has a "Show original ..." `<details>` toggle with the raw string.

**Verification:** headless Chrome screenshots at India-wide zoom and zoom 6 with the VABB popup open (decoded rows and both raw toggles confirmed); `node --check` on the inline script; embedded payload re-validated in Node (179 records, 105 with a current METAR).

**Caveat recorded:** precipitation on this map means "precipitation reported at observation time", not a rainfall total. Accumulation would need SYNOP/IMD data, which the METAR feed does not carry.

---

## 2026-12-12 — Map v3: popup tabs, map mode switch, inactive toggle

**Requested changes:** METAR and TAF in the same popup, switchable; a control to show either temperature or precipitation on the map; and an option to hide stations with no live data.

**Implementation:**
- Popup now has `METAR` / `TAF` tabs. Both panes are built on open, one is shown at a time, and each keeps its own "Show original" toggle. Tab clicks are handled by a delegated listener on `document` so it still works when Leaflet rebuilds the popup DOM.
- `Map shows` segmented control switches between **Temperature** and **Precipitation**:
  - Temperature: existing coloured badge with the rounded value.
  - Precipitation: a pill carrying the actual weather code (e.g. `-RA`, `-SN`) shaded light / moderate / heavy; active but dry stations become small neutral dots so precipitation stands out; inactive stations stay as grey dashes.
- `Hide stations without a live METAR` checkbox (default off, so everything is shown). Verified: toggling drops the visible count from 179 to 105 and the stats line updates.
- Markers live in one layer and are re-iconed in place on each mode change, so popup bindings survive.

**Verification:** headless Chrome screenshots for precipitation mode (Leh `-SN`, Dehradun `-RA`, Pantnagar `-RA` — note `VIPT` is Pantnagar, not Tirupati) and the TAF tab on the VABB popup; DOM dump confirms the inactive toggle updates the shown count. `node --check` passes.

---

## 2026-12-12 — Popup: wider layout and cards

**Requested changes:** widen the popup, and present the messages as cards.

**Implementation:**
- Popup content fixed at 520 px (`maxWidth` 600, `minWidth` 520) with `maxHeight` 560 so long TAFs scroll inside the popup instead of running off-screen. A media query drops the width on narrow viewports.
- METAR and TAF panes are now cards: a header strip (message type + observed time / valid-to) over a label-value grid, and the original message in a second card behind the existing "Show original" toggle.
- Label column widened to 118 px so fields line up across both cards.

**Bug found while testing:** calling `popup.update()` after a tab switch re-runs the content function, which rebuilt the HTML and reset the tab back to METAR. Replaced it with `popup._updateLayout()` + `popup._adjustPan()` so the popup repositions without re-rendering. These are Leaflet internals, so re-check if the Leaflet version is ever changed.

**Verification:** headless Chrome screenshots of the METAR card and the TAF card (groups visible, popup fully on-screen after switching tabs). `node --check` passes.

---

## 2026-12-12 — Decoding `rtma_ru.t0000z.satwnd.tm00.bufr_d`

**What it is:** binary BUFR (WMO FM-94), renamed `.txt` but not text. Name decodes as NCEP RTMA rapid-update cycle, 00 UTC run, `satwnd` = satellite winds, `tm00` = time offset 0.

**Dead end:** ecCodes 2.50 cannot read it. The messages reference NCEP local Table D sequence `3-61-195`, which is absent from WMO tables 36-44, so `unpack` fails with `HashArrayNoMatchError`. The local NCEP Table D file shipped with NCEPLIBS-bufr only defines 3-52-001/003, so the sequence lives in the library's own master tables.

**Working path:** built NCEPLIBS-bufr from source with the MinGW gfortran/cmake toolchain (patched `tables/CMakeLists.txt` to copy instead of symlink, since Windows lacks symlink privilege), then wrote a small fixed-form Fortran dumper using the same mnemonics as GSI's `read_satwnd.f90`: `SAID CLAT/CLATH ...` and `HAMD/EHAM PRLC WDIR WSPD`. Meteosat messages carry coordinates only in `CLATH/CLONH`, which is why the first dump showed them as missing.

**Result:** 14 BUFR messages, 8 with data, 11,310 atmospheric motion vectors, scan times 22:10 / 22:30 / 23:10 UTC on 2026-12-11, from Himawari (SAID 174, 7,556) and two Meteosat platforms (SAID 57: 3,600; SAID 56: 154). Pressure 125-997 hPa, wind speed 1-87 m/s. Longitude coverage has a gap from 30E to 120E, so **zero observations over India** in this file.

**Side effect:** `pip install --user eccodes` (2.50.1) was installed while probing; it turned out to be unusable for this file.

---

## 2026-12-12 — Live dashboard (local now, Pages-ready)

**Decision: same-origin JSON files.** The page fetches `data/metar.json` and `data/satwnd.geojson` relative to itself. A local server writes them now; a scheduled GitHub Action can write the same files later, so the page needs no change to go public.

**Why not fetch the APIs from the browser:** aviationweather.gov returns no `Access-Control-Allow-Origin` header (checked with and without an `Origin` request), so a static page cannot pull METAR/TAF directly. The server fetches, joins and republishes as same-origin JSON. BUFR also cannot be decoded in JS, so satwnd is decoded server-side.

**Correct live source found:** the satwnd files are under `nomads.ncep.noaa.gov/pub/data/nccf/com/obsproc/prod/rtma_ru.YYYYMMDD/`, not the `rtma/prod` tree (which only has GRIB analyses). New file every 15 minutes; `satwnd.py` picks the newest by HHMM, with a yesterday fallback.

**Pipeline:** `pipeline/fetch_metar.py` (179 stations joined with live METAR/TAF), `pipeline/satwnd.py` (find + download + decode + GeoJSON), `pipeline/dump_satwnd.f`, `build_bufr.ps1` / `.sh`, and `pipeline/share/bufr-tables` trimmed to the 6 files actually used (1.7 MB instead of 35 MB). `server.py` serves the folder and refreshes METAR every 10 min / satwnd every 15 min in a daemon thread; `/status.json` exposes the last run.

**Rendering change:** AMVs are vectors, so dots were replaced with a custom canvas `L.Layer` that draws meteorological wind barbs (staff points into the wind; half = 5 kt, full = 10 kt, pennant = 50 kt), coloured by speed and thinned by zoom (1:3 at z<4, 1:2 at z=4, all at z>=5). Click hit-tests the nearest drawn barb within 10 px and opens the decoded record. The canvas sits in `overlayPane`, so station markers stay clickable above it.

**Verified:** `/status.json` reports 179 stations / 106 reporting and 10,110 vectors from `rtma_ru.t0745z`; headless screenshots show the India dashboard with the live stamp and the barb field over the Atlantic (clear cyclonic circulation and jet streaks). The feed still carries no AMVs over India itself (30E-120E gap), which the barb layer makes obvious.

**Next (planned):** GitHub Action every 10 minutes runs `build_bufr.sh`, both pipeline scripts and commits `data/`; GitHub Pages serves the same page.

---

## 2026-12-12 — adpupa (radiosondes) + gpsipw (precipitable water) layers

**Recovered, not rebuilt from scratch:** a previous session had left `pipeline/bin/dump_obs.exe`, `data/adpupa.json` (count 0), `data/gpsipw.json` (7 sites) and `__pycache__` for `obsproc.py`/`raob.py`, but the Python and Fortran sources were gone. `obsproc.py`/`raob.py` were reconstructed from the `.pyc` disassembly; `gpsipw.py` was written following the same pattern (its module left no bytecode); `dump_obs.f` was reconstructed from the old binary's strings/formats and verified: rebuilt `dump_obs.exe` output is row-identical to the old binary on both cached feeds (63,022 adpupa rows, 4,679 gpsipw rows), and rebuilt `dump_satwnd.exe` is byte-identical.

**Traps found while reconstructing `dump_obs.f`:**
- Current NCEPLIBS-bufr `READLC` takes 3 args `(lunit, chr, str)` — no `iret`. Character elements: adpupa id = `RPID`, gpsipw name = `STSN` (20 chars; the old program's 8-char buffer truncated it, reproduced with `stsn(1:8)`).
- adpupa subsets are replicated soundings: read with `UFBINT(...,5,500,...)`, `iret` = level count, loop writes one row per level. Requesting 1 level prints incomplete-read warnings into stdout.
- gpsipw reads `TPWT` as the 10th header value in one `UFBINT` call.

**Why the old `adpupa.json` was empty:** the newest cycle (06Z) genuinely contains no usable Indian profile (file is complete at 101,560 bytes; Indian rows are wind-only with missing pressure/temperature — most Indian ascents are 00/12Z). `raob.update` now tries cycles newest-first and falls back to earlier ones; `gpsipw.update` does the same. Both treat a zero-count meta as not-current so a poisoned cache can't stick.

**Build-script fix:** `build_bufr.ps1`/`.sh` copied BUFR tables from the *install* dir, but upstream puts them in the *build* dir at configure time — the copy failed on a clean build. Now copies from `build/tables`.

**Rendering:** purple-dot markers for the ~33 Indian RAOB stations (IGRA list, `pipeline/igra_india.json`); popup shows an SVG T/Td-vs-log-pressure chart plus surface + mandatory-level table (wind converted to kt). GPS sites are mm-value pills coloured by precipitable water (7 Indian MG5 sites in the current dump). Both layers have panel toggles, default on, and poll every 5 min like the other feeds; `server.py` refreshes both hourly (`OBS_INTERVAL`).

---

## 2026-12-12 — Layer buttons, skew-T, TAF timeline, then hardening

- Per-dataset toggle buttons (METAR/TAF stations default on), skew-T sounding chart with series toggles (table hidden by default), METAR wind barb, and a TAF timeline graphic were added to the popup (see entries above in this session's work).
- **Cache fixes:** obsproc/satwnd cache files are day-keyed (bare names repeat daily and could reuse yesterday's file) and pruned to the newest few.
- **TAF freshness:** `fetch_metar.py` picks the newest *issued* TAF, not the longest validity.
- **Fallback snapshot** in `index.html` is regenerated by `pipeline/regen_fallback.py`; inline favicon added.
- **Tests** under `tests/` (Node, against real `data/`).
- **Fortran diagnostics** (`dump_satwnd.f`, `dump_obs.f`) now write to stderr (unit 0) so stdout stays pure CSV; rebuilt decoders verified row-identical to the previous binaries, NCEPLIBS-bufr pinned (`a48a6fb…`) in both build scripts.
- **Parallel refresh:** `server.py` runs due jobs in per-job threads guarded by locks (first pass completes in ~3 s spread instead of sequentially); debug scratch in `data/` (~18 MB) deleted.
- **Git:** repo initialised (`main`), `.gitignore` for caches/build output, Actions workflows for scheduled data refresh + Pages deploy added. Still needs: push to a GitHub remote and enable Pages.

---

## 2026-12-12 — Layer buttons, skew-T chart, TAF timeline, robustness fixes

- **Per-dataset toggle buttons** in a Layers section (METAR/TAF stations new, default on; satellite winds, radiosondes, GPS PW kept). All `aria-pressed` toggle buttons.
- **Sounding chart** is now skew-T style (surface at bottom after the axis flip, skewed isotherms) with mini wind barbs at standard levels and temperature labels; series toggle buttons (Temperature / Dew point / Wind / Values / Table) with the table hidden by default. METAR popup gained a station-model wind barb parsed from the raw report.
- **TAF timeline graphic**: prevailing/BECMG (hatched)/TEMPO/PROB segments on a validity time axis, coloured blue/amber/red by visibility-and-weather severity, TX/TN markers, hover tooltips; decoded groups remain below.
- **Cache correctness:** obsproc and satwnd cache files are now day-keyed (`20261212.gfs.t00z...`) — bare filenames repeat daily and could silently reuse yesterday's file at the same cycle time. Both caches prune to the newest few files (satwnd every 15 min otherwise grows ~57 MB/day).
- **TAF selection** in `fetch_metar.py` now picks the newest *issued* TAF (`latest_taf`) instead of the longest validity window, which could prefer a stale TAF over a newer amended one.
- **Fallback snapshot** (`FALLBACK_STATIONS` in `index.html`, used under `file://`) is regenerated by `pipeline/regen_fallback.py` from `data/metar.json` instead of drifting stale; inline SVG favicon added (was 404ing in logs).
- **Tests** moved into `tests/` (Node unit tests for the chart/barb/popup code against real `data/`), runnable from the repo root; see `tests/README.md`.

---

## 2026-12-12 - Deployment split: Fortran at build time, static at serve time

- **`pipeline/build_site.py`** assembles `dist/` (`index.html` + `data/`) so the deployable unit is explicit and about 2.1 MB.
- **Workflows deploy the artifact, not the repo:** `refresh-data.yml` builds the decoders on the runner, refreshes all feeds, assembles `dist/` and deploys to Pages; `deploy-pages.yml` does the assembly + deploy on pushes. Dropped the every-10-minute data commits (repo history no longer grows ~2 MB per cycle).
- **Dockerfile is multi-stage:** gfortran/cmake exist only in the `build` stage; the runtime image is Ubuntu + Python with the compiled binaries. `compose.yaml` publishes 8000 and mounts `./data` for persistence.
- **`server.py`** honours `HOST` (default `127.0.0.1`, `0.0.0.0` in the container). Decoder lookup now picks `.exe` only on Windows, so a Linux tree with stale Windows binaries is not silently chosen.
- **Verified the Linux path:** built both decoders under WSL with a userspace gfortran/cmake toolchain and compared their CSV against the verified Windows binaries on the same BUFR files - byte-identical after CRLF normalisation (63,023 adpupa / 4,785 gpsipw / 10,619 satwnd lines).
- **`DEPLOY.md`** covers GitHub Pages, Docker/VPS, static-host + external refresh, and the "no compiled binaries anywhere" fallback option.
- **Render:** `render.yaml` deploys the Dockerfile as a web service (compilers only in the build stage; `server.py` refreshes in-process). Free plan sleeps after ~15 min and has an ephemeral disk.
- **Vercel:** static-only, since it has no long-running process and Hobby cron is daily. `vercel.json` builds `dist/` for the Git-integration route; the recommended route is GitHub Actions deploying `dist/` with the Vercel CLI (15–30 min cadence to stay under the Hobby deployment cap).

---

## 2026-12-12 — Pushed to GitHub and chose Render

- **Repo:** `main` pushed to `https://github.com/subhrajitjubu/BUFR_VIEW` (existing remote `.dockerignore` merged first; no files overwritten).
- **Host decision:** Render Docker web service. `render.yaml` builds the multi-stage Dockerfile and runs `server.py`, so the refresh loop and the decoders stay on one platform.
- **Runtime bug found before the first deploy:** the decoders dynamically link `libgfortran.so.5`, but the runtime stage installed only `python3`. Render would have built the image and crashed on the first refresh. Added `libgfortran5` and an `ldd` check that fails the image build if either decoder has a missing library.
- **Pages removed:** the every-10-minute `refresh-data.yml` and `deploy-pages.yml` were replaced by `.github/workflows/ci.yml`, which builds the decoders, runs the Python/Node tests and assembles `dist/` on pushes (no scheduled deploy). This avoids a Pages workflow failing every 10 minutes on a hosting target that is no longer used.
- **Docs:** `DEPLOY.md`, `pipeline/README.md` and `track.md` now name Render as the configured host and explain the libgfortran dependency.

---

## 2026-12-12 - Visibility mode, SIGMET polygons, aircraft (AMDAR) layer

- **Visibility / fog mode:** third map mode beside Temperature/Precipitation, parsed client-side from the METAR visibility group (metric `0800`, `9999`, `CAVOK`, and USSM forms incl. fractions, capped at the `RMK` group). Badges coloured by band (<1 km fog red-dark, 1-2, 2-5, 5+, 10+ blue) with a legend; the stats line counts stations below 5 km in this mode.
- **International SIGMETs:** new `pipeline/sigmet.py` polls `aviationweather.gov/api/data/isigmet` every 10 min, keeps polygons overlapping the India window (lat 2-40, lon 62-100), dedupes, and writes `data/sigmet.json`. The map draws hazard-coloured polygons (TS red, TURB orange, VA purple, ICE blue, ...) with a popup showing FIR, validity, levels, movement and the raw SIGMET. Mumbai FIR had an embedded-TS SIGMET the day this landed. IMD remains India's official warning authority; the panel note says so.
- **Aircraft winds/temps (AMDAR):** `dump_obs.f` gained an `aircft` mode (NC004001/NC004002 subsets: `CLAT CLON YEAR MNTH DAYS HOUR MINU FLVL PSAL TMDB WDIR WSPD`, `RPID` via READLC). Verified against live `gfs.t12z.aircft` with a throwaway probe in WSL: FLVL/PSAL are stored in **metres** (10668 m = FL350), TMDB in K, WSPD in m/s. `pipeline/aircraft.py` converts (FL = metres/30.48, kt = m/s x 1.944, degC = K - 273.15), keeps reports with wind and/or temperature, and the map draws wind barbs coloured by flight level plus a temperature label; temperature-only reports draw as dots. Clicking a barb/dot opens callsign, time, level, wind and temperature.
- **Coverage caveat (important):** every GFS cycle checked (2026-12-11/12: 00z/06z/12z, plus aircar) carried **zero** reports in the India box - the NCEP obsproc aircft feed is North Atlantic / Europe / Americas / southwest Pacific only, and `aircar` (NC004004 MDCRS) was dictionary-only (23,696 bytes, 0 subsets) in all cycles. Air India/Qatar flights appear only over the Atlantic. Rather than ship an empty layer or invent data, `aircraft.py` keeps all reports worldwide and documents the gap; if the feed starts carrying South-Asia AMDAR it will show up without code changes. ecCodes cannot decode these files (NCEP local descriptors 063000/063255 missing from its tables; the embedded DX dictionary is required), which is why this rides the existing NCEPLIBS decoder.
- **Tests:** `tests/test_vis_sigmet.js` (visibility parsing incl. US statute-mile forms and the RMK cut-off, SIGMET ring closure/window/colours) and `tests/test_aircraft.js` (flight-level colours, speed conversion, popup cleanliness, payload sanity over all reports).
