# Track — metar_html

Status key: `[ ]` todo · `[~]` in progress · `[x]` done · `[!]` blocked

## Phase 0 — Setup
- [x] Create `metar_html/` working folder
- [x] Create `journey.md` (narrative log)
- [x] Create `track.md` (this checklist)

## Phase 1 — Station inventory (India)
- [x] Define inclusion rule for "Indian station" (ICAO VA/VE/VI/VO)
- [x] Identify authoritative source (`stations.cache.json`, `country = IN`)
- [x] Pull catalogue: 9,968 records → 179 Indian stations
- [x] Validate flags against live bulk METAR/TAF queries
- [x] Count: 152 METAR, 157 TAF, 132 both
- [x] Save inventory → `stations_india.csv`, `stations_india.json`, `stations_india.md`
- [x] Record caveats (legacy codes, stale TAFs, name typos)

## Phase 2 — Decoders
- [x] METAR decode: wind, gusts, variability, RVR, visibility, weather, clouds, temp/dewpoint, QNH, trend, remarks
- [x] TAF decode: header + initial / FM / BECMG / TEMPO / PROB30-40 groups
- [x] Raw message available behind a toggle in the popup

## Phase 3 — HTML map
- [x] Data embedded so the page opens from `file://`
- [x] Plot all 179 stations, no region/status filters
- [x] METAR / TAF tabs inside one popup
- [x] Wide popup with card-style decoded message and original-message card
- [x] Map mode switch: temperature badges or precipitation pills
- [x] Visibility / fog mode (third mode): parsed prevailing visibility, fog colour bands, below-5-km count; SIGMET polygon layer (`sigmet.py`, India-window filtered); aircraft AMDAR layer (`aircraft.py` + `dump_obs aircft` mode; NCEP feed has no South-Asia reports yet, reports kept worldwide)
- [x] Hide-inactive-stations toggle (179 → 105 when enabled)
- [x] Verified in headless Chrome (map, rain mode, TAF tab, toggle count, card layout)

## Phase 4 — Wrap-up
- [x] Update `journey.md` with inventory findings
- [x] Update `journey.md` with map decisions
- [x] Publish deliverables list

## Phase 5 — Live dashboard
- [x] Same-origin data files (`data/metar.json`, `data/satwnd.geojson`)
- [x] Local server with background refresh (METAR 10 min, satwnd 15 min)
- [x] satwnd BUFR pipeline: find latest on NOMADS, decode, GeoJSON
- [x] Decoder build scripts (Windows + Linux)
- [x] AMV wind-barb canvas overlay with click-to-inspect
- [x] adpupa radiosonde overlay: pipeline (`obsproc.py`/`raob.py`/`dump_obs.f`), profile popup with T/Td-vs-pressure chart
- [x] gpsipw GPS precipitable-water overlay: pipeline (`gpsipw.py`), mm pill markers
- [x] GitHub Actions CI (`ci.yml`: builds decoders, runs tests, assembles `dist/`) + initial git commit
- [x] Pushed to GitHub (`subhrajitjubu/BUFR_VIEW`); host switched from Pages to Render

## Phase 6 — Deployment
- [x] Static build script (`pipeline/build_site.py`) producing `dist/`
- [x] Workflows deploy the `dist/` artifact (no data commits every 10 min)
- [x] Multi-stage Dockerfile + `compose.yaml` (compiler only in the build stage)
- [x] `HOST` env for container binding; platform-aware decoder lookup
- [x] Linux decoder build verified under WSL, output byte-identical to Windows binaries
- [x] `DEPLOY.md` (Pages / Docker VPS / static host + external refresh)
- [x] Render Blueprint (`render.yaml`, Docker web service) and Vercel config (`vercel.json`)
- [x] Chosen host: Render Docker web service (Blueprint)
- [~] Run the first Render deploy (user connects the repo in the Render dashboard)
- [x] Runtime image includes `libgfortran5`; `ldd` check fails the build if a decoder library is missing
- [x] Pages workflows replaced by push-only `ci.yml` (no scheduled deploy)

## Ideas / not requested
- [ ] Rainfall accumulation layer from SYNOP/IMD (METAR has none)
- [ ] Wind barbs for model winds over India (AMV feed has a 30E-120E gap)
- [ ] Visibility overlay
