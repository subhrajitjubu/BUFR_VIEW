# Tests

Run from the repository root:

```powershell
python -m py_compile server.py pipeline/*.py
node tests/test_wind_chart.js   # sounding chart orientation/skew, wind barb geometry, METAR wind parsing
node tests/test_raob_chart.js   # skew-T series groups, wind column, value labels, series state
node tests/test_popup.js        # RAOB + GPS popup HTML for every station in data/*.json
node tests/test_vis_sigmet.js   # visibility parsing (metric/US) and SIGMET polygons/colours
node tests/test_aircraft.js     # aircraft colours/popup and data/aircraft.json sanity
python pipeline/build_site.py   # static deploy folder (index.html + data/)
```

The Node tests extract the relevant functions from `index.html` and run them
against the real generated data in `data/`, so they need `data/metar.json`,
`data/adpupa.json`, `data/gpsipw.json`, `data/sigmet.json` and
`data/aircraft.json` to exist (run the pipeline first if they are missing). Browser/CDP interaction tests are not kept
here; the server smoke test is `python server.py`, then check `/status.json`.
