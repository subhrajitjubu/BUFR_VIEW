# Deploying the dashboard

The important split: **decoding is build time, serving is static**.

| Stage | Needs | Produces |
|---|---|---|
| Refresh (METAR/TAF, satwnd, adpupa, gpsipw) | Python 3 + compiled BUFR decoders | `data/*.json`, `data/*.geojson` |
| Assemble | Python 3 | `dist/` (`index.html` + `data/`) |
| Live host | a static file server, or Python for `server.py` | the map |

The Fortran decoders are only invoked by the refresh step. The files a browser
downloads are plain JSON, so the machine answering requests never compiles
anything. `pipeline/build_site.py` builds the deployable folder:

```powershell
python pipeline/build_site.py
python -m http.server -d dist 8002   # static preview, no refresh
```

## Which host fits

| Host | What runs there | Compiler there? | How data refreshes |
|---|---|---|---|
| **Render — Docker web service** | `server.py`, which also serves the files | build stage only | in-process loop |
| **VPS — Docker** | same as Render | build stage only | in-process loop |
| **GitHub Pages** | static files | never | Actions workflow (already wired) |
| **Vercel** | static files | never | external: Actions deploying `dist/`, or data commits |
| **nginx / S3 / any static host** | static files | never | external: Actions or cron + `rsync` |

Render is the closest fit to what already exists: it builds this Dockerfile, and
the running service is Python + compiled binaries (plus the libgfortran runtime
the decoders link against; the image checks for it during the build). Vercel
cannot run the refresh loop or the decoders, so it needs a separate worker
(GitHub Actions is enough).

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

## Option B — Render (Docker web service)

`render.yaml` is a Render Blueprint for this repository. In Render:
**New → Blueprint → connect the GitHub repo**. Render reads `render.yaml`, builds
the Dockerfile (compilers only in the build stage) and starts `server.py`, which
refreshes the feeds on startup and every 10/15/60 minutes after that.

- The service listens on Render's `PORT` (the app already reads it) and on
  `0.0.0.0` (`HOST` is set in the blueprint).
- Health check is `/status.json`, which answers immediately even while the first
  refresh is running.
- **Free plan:** the filesystem is ephemeral and the service sleeps after about
  15 minutes of inactivity, so the first request after a pause can take ~1
  minute while it wakes and refreshes. No data is lost permanently — the start
  refresh repopulates everything.
- **Paid:** add a disk mounted at `/app/data` to keep the feeds and BUFR cache
  across restarts, and use a paid instance to avoid spin-down.
- Updating: push to GitHub; `autoDeploy` rebuilds the image.

Render's native static-site runtime is also possible, but then Render cannot run
the refresh; use it the same way as Vercel below (external worker + upload the
files or commit them).

## Option C — Vercel (static frontend + external refresh)

Vercel is a static/serverless platform. The dashboard itself deploys cleanly,
but three things do **not** work there:

- `server.py` needs a long-running process; Vercel has no persistent server.
- The BUFR decoders need a compiler at build time and a writable data directory.
- Vercel Cron on the Hobby plan is daily-only, far too slow for METAR.

So keep the refresh in GitHub Actions (it already builds the decoders there) and
deploy the assembled `dist/` to Vercel from the workflow:

```yaml
# after: python3 pipeline/build_site.py
- name: Deploy to Vercel
  run: npx --yes vercel@latest deploy dist --prod --yes --token "$VERCEL_TOKEN"
  env:
    VERCEL_TOKEN: ${{ secrets.VERCEL_TOKEN }}
    VERCEL_ORG_ID: ${{ secrets.VERCEL_ORG_ID }}
    VERCEL_PROJECT_ID: ${{ secrets.VERCEL_PROJECT_ID }}
```

Get the two IDs once with `vercel link` locally (`.vercel/project.json`), then add
all three as repository secrets. Schedule the workflow at **15–30 minutes**, not
10: Vercel's Hobby plan has a daily deployment cap (around 100) and every refresh
is a deployment, so 10-minute updates would exceed it or leave no headroom for
code pushes. Pro removes the concern.

The alternative is Vercel's Git integration: let the Action **commit** the
refreshed `data/` and `index.html` and let Vercel rebuild on each push. It needs
no secrets, but it adds a commit (and ~2 MB object) every cycle and hits the same
deployment cap. `vercel.json` already sets the build command
(`python3 pipeline/build_site.py`) and output directory (`dist`) for this route,
plus `no-store` for `/data/*`.

## Option D — Docker on a VPS (no compiler in the running container)

The Dockerfile is multi-stage. Stage 1 installs gfortran/cmake and compiles the
decoders; stage 2 is Ubuntu + Python + libgfortran5 (the decoders dynamically
link the Fortran runtime) and contains only the compiled binaries. The image
build fails on an `ldd` check if a decoder library is missing, so a broken
runtime is caught at build time instead of your first refresh. On the server you
need Docker, nothing else:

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

## Option E — any static host + external refresh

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
