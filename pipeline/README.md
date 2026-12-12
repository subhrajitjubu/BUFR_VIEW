# Live pipeline

Everything the page needs is written to `../data/` as plain JSON, so the same page works
locally and on GitHub Pages with no code changes.

| File | Purpose |
|---|---|
| `fetch_metar.py` | Pulls live METAR/TAF for the 179 stations and writes `data/metar.json` |
| `satwnd.py` | Finds the newest `rtma_ru.t*z.satwnd.tm00.bufr_d` on NOMADS, decodes it, writes `data/satwnd.geojson` |
| `obsproc.py` | Shared helpers: list/download the newest GFS obsproc BUFR cycle on NOMADS |
| `raob.py` | Decodes `gfs.t*z.adpupa…` into Indian radiosonde profiles (`data/adpupa.json`), falling back to earlier cycles when the newest has no Indian ascent |
| `gpsipw.py` | Decodes `gfs.t*z.gpsipw…nr` into Indian GPS precipitable-water sites (`data/gpsipw.json`) |
| `dump_satwnd.f` | Fortran decoder (NCEPLIBS-bufr) used by `satwnd.py` |
| `dump_obs.f` | Fortran decoder (`adpupa`/`gpsipw` modes) used by `raob.py` / `gpsipw.py` |
| `regen_fallback.py` | Refreshes the `FALLBACK_STATIONS` snapshot embedded in `index.html` from `data/metar.json` (for `file://` use) |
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

`server.py` refreshes METAR every 10 min, satwnd every 15 min and the obsproc
feeds (adpupa + gpsipw) hourly in a background thread.
Status is available at `/status.json`.

## GitHub Actions later

Run both scripts on a schedule and commit `data/`:

```yaml
on:
  schedule: [{ cron: "*/10 * * * *" }]
jobs:
  refresh:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: sudo apt-get update && sudo apt-get install -y gfortran cmake
      - run: bash pipeline/build_bufr.sh
      - run: python pipeline/fetch_metar.py && python pipeline/satwnd.py && python pipeline/raob.py && python pipeline/gpsipw.py
      - run: |
          git config user.name live-bot
          git config user.email live-bot@example.com
          git add data/
          git commit -m "data: refresh" || true
          git push
```

Then deploy the repository root with GitHub Pages. The page fetches `data/*.json`
same-origin, so no proxy or CORS workaround is needed.
