"""Fetch the latest RTMA rapid-update satwnd BUFR, decode it with NCEPLIBS-bufr,
and write data/satwnd.geojson for the browser."""

import csv
import io
import json
import os
import re
import subprocess
import urllib.request
from datetime import datetime, timedelta, timezone

from obsproc import prune as _prune_cache

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
CACHE = os.path.join(DATA, "cache")
OUT = os.path.join(DATA, "satwnd.geojson")
META = os.path.join(DATA, "satwnd_meta.json")
TABLES = os.path.join(ROOT, "pipeline", "share", "bufr-tables")
UA = {"User-Agent": "metar-html/1.0 (personal project)"}

BASE = "https://nomads.ncep.noaa.gov/pub/data/nccf/com/obsproc/prod/rtma_ru.%s/"
NAME_RE = re.compile(r"(rtma_ru\.t(\d{4})z\.satwnd\.tm00\.bufr_d)")


def http_text(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.read().decode("utf-8", "replace")


def decoder_path():
    env = os.environ.get("SATWND_DUMP")
    if env and os.path.exists(env):
        return env
    names = ("dump_satwnd.exe",) if os.name == "nt" else ("dump_satwnd",)
    for name in names:
        p = os.path.join(ROOT, "pipeline", "bin", name)
        if os.path.exists(p):
            return p
    raise RuntimeError(
        "satwnd decoder not found; run pipeline/build_bufr.ps1 (Windows) "
        "or pipeline/build_bufr.sh (Linux)"
    )


def find_latest():
    today = datetime.now(timezone.utc)
    for offset in (0, 1):
        day = (today - timedelta(days=offset)).strftime("%Y%m%d")
        url = BASE % day
        try:
            html = http_text(url)
        except Exception:
            continue
        hits = NAME_RE.findall(html)
        if not hits:
            continue
        name, hhmm = max(hits, key=lambda h: h[1])
        return day, name, hhmm, url + name
    raise RuntimeError("no satwnd files listed on NOMADS")


def num(value):
    value = (value or "").strip()
    if not value or set(value) <= set("*"):
        return None
    try:
        f = float(value)
    except ValueError:
        return None
    if abs(f) >= 9e10:
        return None
    return f


def latlon(row):
    lat = num(row.get("clat"))
    lon = num(row.get("clon"))
    if lat is None:
        lat = num(row.get("clath"))
    if lon is None:
        lon = num(row.get("clonh"))
    return lat, lon


def decode(path):
    exe = decoder_path()
    env = dict(os.environ)
    env["BUFR_TABLES"] = TABLES + os.sep
    proc = subprocess.run([exe, path], capture_output=True, env=env, timeout=600)
    if proc.returncode != 0:
        raise RuntimeError("decoder failed: " + proc.stderr.decode("utf-8", "replace")[:400])
    return proc.stdout.decode("utf-8", "replace")


def update(log=print, force=False):
    day, name, hhmm, file_url = find_latest()

    if not force and os.path.exists(META) and os.path.exists(OUT):
        try:
            with open(META, encoding="utf-8") as fh:
                meta = json.load(fh)
            if meta.get("source_file") == name:
                return "satwnd: already current (%s)" % name
        except Exception:
            pass

    os.makedirs(CACHE, exist_ok=True)
    # Key by day as well: the bare name repeats daily (t0830z every day), so a
    # filename-only cache would reuse yesterday's file at the same cycle time.
    local = os.path.join(CACHE, "%s.%s" % (day, name))
    if not os.path.exists(local):
        req = urllib.request.Request(file_url, headers=UA)
        with urllib.request.urlopen(req, timeout=300) as resp, open(local, "wb") as fh:
            fh.write(resp.read())

    text = decode(local)
    rows = list(csv.DictReader(io.StringIO(text)))
    features = []
    for row in rows:
        subset = (row.get("subset") or "").strip()
        if not subset.startswith("NC"):
            continue
        lat, lon = latlon(row)
        if lat is None or lon is None:
            continue
        pressure = num(row.get("prlc"))
        direction = num(row.get("wdir"))
        speed = num(row.get("wspd"))
        said = num(row.get("said"))
        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [round(lon, 2), round(lat, 2)]},
            "properties": {
                "sid": int(said) if said is not None else None,
                "sub": subset,
                "p": int(round(pressure / 100.0)) if pressure is not None else None,
                "dir": int(round(direction)) if direction is not None else None,
                "spd": round(speed, 1) if speed is not None else None,
                "t": "%s:%sZ" % (row.get("hour", "").strip().zfill(2), row.get("minu", "").strip().zfill(2)),
            },
        })

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    payload = {
        "type": "FeatureCollection",
        "generated_at": stamp,
        "source_file": name,
        "count": len(features),
        "features": features,
    }

    os.makedirs(DATA, exist_ok=True)
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, separators=(",", ":"))
    os.replace(tmp, OUT)

    with open(META, "w", encoding="utf-8") as fh:
        json.dump({"source_file": name, "generated_at": stamp, "count": len(features)}, fh)

    _prune_cache(CACHE, lambda fn: "satwnd" in fn and fn.endswith("bufr_d"), keep=4)

    msg = "satwnd: %s -> %d vectors" % (name, len(features))
    log(msg)
    return msg


if __name__ == "__main__":
    print(update(force=True))
