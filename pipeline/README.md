# Live pipeline

Everything the page needs is written to `../data/` as plain JSON, so the same page works
locally, in the Docker image and on a static host with no code changes.

| File | Purpose |
|---|---|
| `fetch_metar.py` | Pulls live METAR/TAF for the 179 stations and writes `data/metar.json` |
| `satwnd.py` | Finds the newest `rtma_ru.t*z.satwnd.tm00.bufr_d` on NOMADS, decodes it, writes `data/satwnd.geojson` |
| `obsproc.py` | Shared helpers: list/download the newest GFS obsproc BUFR cycle on NOMADS |
| `raob.py` | Decodes `gfs.t*z.adpupa…` into Indian radiosonde profiles (`data/adpupa.json`), falling back to earlier cycles when the newest has no Indian ascent |
| `gpsipw.py` | Decodes `gfs.t*z.gpsipw…nr` into Indian GPS precipitable-water sites (`data/gpsipw.json`) |
| `aircraft.py` | Decodes `gfs.t*z.aircft…nr` into aircraft wind/temperature reports (`data/aircraft.json`). Note: this NCEP feed carried no South-Asia AMDAR in the cycles checked, so reports are kept worldwide rather than boxed to India (see the module docstring) |
| `sigmet.py` | Pulls active international SIGMET polygons from aviationweather.gov and keeps those overlapping the India window (`data/sigmet.json`) |
| `dump_satwnd.f` | Fortran decoder (NCEPLIBS-bufr) used by `satwnd.py` |
| `dump_obs.f` | Fortran decoder (`adpupa`/`gpsipw`/`aircft` modes) used by `raob.py` / `gpsipw.py` / `aircraft.py` |
| `regen_fallback.py` | Refreshes the `FALLBACK_STATIONS` snapshot embedded in `index.html` from `data/metar.json` (for `file://` use) |
| `build_site.py` | Assembles the static deployable site (`dist/`: `index.html` + `data/`) |
| `build_bufr.ps1` / `build_bufr.sh` | Build NCEPLIBS-bufr + the decoders (Windows / Linux) |
| `bin/` | Compiled decoder |
| `share/bufr-tables/` | Only the master tables this feed uses (WMO 36 + local 0-7-1) |

## Why the decoder exists

The satwnd feed uses NCEP local BUFR sequence 3-61-195, which ecCodes does not ship.
NCEPLIBS-bufr is the reference decoder, so we build it and read the fields GSI uses
(`SAID`, `CLAT/CLATH`, `PRLC`, `WDIR`, `WSPD`, `HAMD/EHAM`).

## Local use

```powershell
python server.py
# http://127.0.0.1:8000/
```

`server.py` refreshes METAR every 10 min, satwnd every 15 min, the obsproc
feeds (adpupa + gpsipw + aircft) hourly, and SIGMETs every 10 min in a
background thread. Status is available at `/status.json`.

## Deployment

**Render (configured):** `render.yaml` builds the multi-stage `Dockerfile` and runs
`python3 server.py`; the container refreshes the feeds itself, so the host needs
no compiler and no external cron. See [`../DEPLOY.md`](../DEPLOY.md).

**Static hosts:** `pipeline/build_site.py` produces `dist/`, but the refresh job
(where the Fortran decoders run) must live elsewhere — GitHub Actions, a cron
machine or another container. `.github/workflows/ci.yml` only verifies the Linux
decoder build and the static assembly on pushes; it does not deploy.
