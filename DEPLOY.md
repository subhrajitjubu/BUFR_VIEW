# Deploying the dashboard

The important split: **decoding is build time, serving is static**.

| Stage | Needs | Produces |
|---|---|---|
| Refresh (METAR/TAF, satwnd, adpupa, gpsipw) | Python 3 + compiled BUFR decoders | `data/*.json`, `data/*.geojson` |
| Assemble | Python 3 | `dist/` (`index.html` + `data/`) |
| Live host | any static file server | the map |

The Fortran decoders are only invoked by the refresh step. The files a browser
downloads are plain JSON, so the machine answering requests never compiles or
runs anything. `pipeline/build_site.py` builds the deployable folder:

```powershell
python pipeline/build_site.py
python -m http.server -d dist 8002   # static preview, no refresh
```

## Option A — GitHub Pages (no server to run)

`.github/workflows/refresh-data.yml` runs every 10 minutes on a GitHub runner:
it builds the decoders (Fortran lives only there), refreshes the feeds,
regenerates the embedded fallback, assembles `dist/`, and deploys that artifact
to Pages. `.github/workflows/deploy-pages.yml` does the same assembly and deploy
on every push to `main` (using the committed data).

1. Create a GitHub repository and push this one:
   ```powershell
   git remote add origin https://github.com/<you>/<repo>.git
   git push -u origin main
   ```
2. Repository **Settings → Pages → Build and deployment → Source: GitHub Actions**.
3. Run **Actions → Refresh data and deploy → Run workflow** once.

Notes:

- No data commits: the refreshed files go straight into the Pages artifact, so
  the repository does not grow by ~2 MB every 10 minutes.
- Pages allows about 10 deployments per hour; the 10-minute schedule uses 6.
- Scheduled workflows in public repositories are disabled after roughly 60 days
  of repository inactivity. If updates stop after a long pause, run the workflow
  manually once (or push any commit) to re-enable the schedule.
- Pages caches assets for up to ~10 minutes; the page requests feeds with
  `cache: "no-store"` and refreshes every 5 minutes, so that is the effective
  staleness bound.

## Option B — Docker on a VPS (no compiler in the running container)

The Dockerfile is multi-stage. Stage 1 installs gfortran/cmake and compiles the
decoders; stage 2 is Ubuntu + Python and only ever contains the compiled
binaries. On the server you need Docker, nothing else:

```bash
git clone <your repo> metar && cd metar
docker compose up -d --build
curl -s http://127.0.0.1:8000/status.json
```

`compose.yaml` publishes port 8000 and binds `./data` so the latest feeds and
the BUFR download cache survive restarts. `server.py` listens on `0.0.0.0`
inside the container (`HOST` env) and refreshes all four feeds on startup and on
schedule.

Put a reverse proxy in front for HTTPS, for example Caddy:

```
weather.example.com {
    reverse_proxy 127.0.0.1:8000
}
```

To publish the container only to the proxy, change the port mapping to
`"127.0.0.1:8000:8000"`.

Updating: `git pull && docker compose up -d --build` (data stays in `./data`).

If you do not want Docker at all, the same works with a plain Python service:
run `pipeline/build_bufr.sh` once on any Linux machine (or in CI), copy
`pipeline/bin/dump_obs`, `pipeline/bin/dump_satwnd` and `pipeline/share/` to the
server, and run `python3 server.py` under systemd. The server needs Python, not
a compiler.

## Option C — static host + external refresh

If the live host is nginx/Apache/object storage and must stay read-only, run the
refresh elsewhere and upload only `dist/`. For example, on a schedule from
GitHub Actions or cron on a workstation with the decoders built:

```bash
python3 pipeline/fetch_metar.py
python3 pipeline/satwnd.py
python3 pipeline/raob.py
python3 pipeline/gpsipw.py
python3 pipeline/regen_fallback.py
python3 pipeline/build_site.py
rsync -az --delete dist/ user@host:/var/www/metar/
```

Any static host works (nginx, Caddy, S3/R2 + CDN, Netlify, Cloudflare Pages).
The refresh machine is the only place that needs the Fortran toolchain, and it
can be a laptop or a CI runner.

## If you truly cannot run compiled binaries anywhere

Then the three BUFR feeds cannot be decoded as-is; serve the existing JSON and
refresh the METAR/TAF feed only (that one is a plain JSON API). The alternative
is porting `dump_satwnd.f` / `dump_obs.f` to `eccodes` Python bindings and
re-validating row-for-row against the current output. That is a real project,
not a deployment tweak; the current architecture deliberately keeps the
verified decoder and confines it to refresh time.
