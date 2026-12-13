"""Decode the GFS gpsipw dump into Indian GPS precipitable-water sites (data/gpsipw.json)."""

import csv
import io
import json
import os
import subprocess
from datetime import datetime, timezone

import obsproc

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
CACHE = os.path.join(DATA, "cache")
OUT = os.path.join(DATA, "gpsipw.json")
META = os.path.join(DATA, "gpsipw_meta.json")
TABLES = os.path.join(ROOT, "pipeline", "share", "bufr-tables")
PATTERN = r"gfs\.t(\d{2})z\.gpsipw\.tm00\.bufr_d\.nr"
# Same India box as the station inventory (see journey.md).
LAT_MIN, LAT_MAX, LON_MIN, LON_MAX = 5.0, 38.0, 66.0, 98.0


def decoder_path():
    env = os.environ.get("OBSPROC_DUMP")
    if env and os.path.exists(env):
        return env
    names = ("dump_obs.exe",) if os.name == "nt" else ("dump_obs",)
    for name in names:
        p = os.path.join(ROOT, "pipeline", "bin", name)
        if os.path.exists(p):
            return p
    raise RuntimeError(
        "obs decoder not found; run pipeline/build_bufr.ps1 (Windows) "
        "or pipeline/build_bufr.sh (Linux)"
    )


def run_decoder(path):
    env = dict(os.environ)
    env["BUFR_TABLES"] = TABLES + os.sep
    proc = subprocess.run(
        [decoder_path(), "gpsipw", path], capture_output=True, env=env, timeout=600
    )
    if proc.returncode != 0:
        raise RuntimeError(
            "gpsipw decoder failed: " + proc.stderr.decode("utf-8", "replace")[:300]
        )
    return proc.stdout.decode("utf-8", "replace")


def num(value):
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    if abs(f) >= 90000000000.0:
        return None
    return f


def latlon(row):
    lat = num(row.get("clat"))
    lon = num(row.get("clon"))
    if lat is None:
        lat = num(row.get("clath"))
    if lon is None:
        lon = num(row.get("clonh"))
    if lon is not None and lon > 180.0:
        lon -= 360.0
    return lat, lon


def sites(rows):
    """Indian sites with a valid TPWT; the dump repeats each site, keep the latest."""
    by_name = {}
    for row in rows:
        name = (row.get("name") or "").strip()
        pw = num(row.get("tpwt"))
        if not name or pw is None:
            continue
        lat, lon = latlon(row)
        if lat is None or lon is None:
            continue
        if not (LAT_MIN <= lat <= LAT_MAX and LON_MIN <= lon <= LON_MAX):
            continue
        hour = (row.get("hour") or "").strip().zfill(2)
        minu = (row.get("minu") or "").strip().zfill(2)
        year = num(row.get("year"))
        mnth = num(row.get("mnth"))
        days = num(row.get("days"))
        when = (
            days or 0,
            num(row.get("hour")) or 0,
            num(row.get("minu")) or 0,
        )
        stamp = "%s:%s UTC" % (hour, minu)
        if None not in (year, mnth, days):
            # Include the date: a bare "06:00 UTC" reads like yesterday's data.
            stamp = "%04d-%02d-%02d %s" % (int(year), int(mnth), int(days), stamp)
        cur = by_name.get(name)
        if cur is not None and cur[0] >= when:
            continue
        by_name[name] = (
            when,
            {
                "name": name,
                "lat": round(lat, 3),
                "lon": round(lon, 3),
                "pw_mm": round(pw, 1),
                "time": stamp,
            },
        )
    return [by_name[name][1] for name in sorted(by_name)]


def _current(name):
    if not (os.path.exists(META) and os.path.exists(OUT)):
        return False
    try:
        with open(META, encoding="utf-8") as fh:
            meta = json.load(fh)
        return meta.get("source_file") == name and (meta.get("count") or 0) > 0
    except Exception:
        return False


def update(log=print, force=False):
    # Newest cycle first; fall back to earlier cycles if it has no Indian site
    # (e.g. the file is still being uploaded when listed).
    found = obsproc.candidates(PATTERN)
    if not found:
        raise RuntimeError("no gpsipw file matching %s on NOMADS" % PATTERN)

    chosen = None
    last_error = None
    for day, name, hh, url in found:
        if not force and _current(name):
            return "gpsipw: already current (%s)" % name
        path = obsproc.download(url, name, CACHE, day)
        try:
            stations = sites(list(csv.DictReader(io.StringIO(run_decoder(path)))))
        except Exception as exc:
            last_error = exc
            continue
        if stations:
            chosen = (name, hh, stations)
            break
        last_error = RuntimeError("no Indian gpsipw sites in %s" % name)

    if chosen is None:
        raise last_error or RuntimeError("no gpsipw sites decoded")
    name, hh, stations = chosen

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    payload = {
        "generated_at": stamp,
        "source_file": name,
        "cycle": "%02dz" % hh,
        "count": len(stations),
        "stations": stations,
    }

    os.makedirs(DATA, exist_ok=True)
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, separators=(",", ":"))
    os.replace(tmp, OUT)

    with open(META, "w", encoding="utf-8") as fh:
        json.dump(
            {"source_file": name, "generated_at": stamp, "count": len(stations)}, fh
        )

    msg = "gpsipw: %s -> %d Indian sites" % (name, len(stations))
    log(msg)
    return msg


if __name__ == "__main__":
    update(force=True)
