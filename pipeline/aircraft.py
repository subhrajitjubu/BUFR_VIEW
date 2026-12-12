"""Decode the GFS aircft dump into aircraft wind/temperature reports
(data/aircraft.json) for the browser.

The dump carries AIREP/PIREP subsets (NC004001/NC004002): coarse lat/lon,
report time, flight level (stored by NCEPLIBS in metres), dry-bulb
temperature (K) and wind (degrees / m/s) in the AFRID/AFTMP/AFWND sequences.

Coverage note: in the cycles checked (2026-12-11/12, every GFS cycle) this
NCEP obsproc feed carried no South-Asia AMDAR at all -- reports were over
the North Atlantic, Europe, the Americas and the southwest Pacific. Indian
AMDAR either is not exchanged to NCEP GTS in this form or is filtered out
upstream. We therefore keep every report worldwide instead of an India box:
the layer still shows real tracks when zoomed out, and India coverage will
appear automatically if the feed starts carrying it. Do not "fix" this by
inventing points.
"""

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
OUT = os.path.join(DATA, "aircraft.json")
META = os.path.join(DATA, "aircraft_meta.json")
TABLES = os.path.join(ROOT, "pipeline", "share", "bufr-tables")
PATTERN = r"gfs\.t(\d{2})z\.aircft\.tm00\.bufr_d\.nr"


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
        [decoder_path(), "aircft", path], capture_output=True, env=env, timeout=600
    )
    if proc.returncode != 0:
        raise RuntimeError(
            "aircft decoder failed: " + proc.stderr.decode("utf-8", "replace")[:300]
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


def flight_level(height_m):
    """FLVL/PSAL arrive in metres; one flight-level unit is 100 ft = 30.48 m."""
    if height_m is None:
        return None
    return int(round(height_m / 30.48))


def reports(rows):
    """Reports with a position and at least one of wind/temperature."""
    out = []
    seen = set()
    for row in rows:
        lat = num(row.get("clat"))
        lon = num(row.get("clon"))
        if lat is None or lon is None:
            continue
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            continue
        wdir = num(row.get("wdir"))
        wspd = num(row.get("wspd"))
        temp_k = num(row.get("tmdb_k"))
        if wdir is None and temp_k is None:
            continue
        tail = (row.get("rpid") or "").strip()
        year = num(row.get("year"))
        mnth = num(row.get("mnth"))
        days = num(row.get("days"))
        hour = num(row.get("hour"))
        minu = num(row.get("minu"))
        if None not in (year, mnth, days, hour, minu):
            when = "%04d-%02d-%02d %02d:%02d UTC" % (
                int(year), int(mnth), int(days), int(hour), int(minu))
            sort_key = (int(year), int(mnth), int(days), int(hour), int(minu))
        else:
            when = ""
            sort_key = (0, 0, 0, 0, 0)
        fl = flight_level(num(row.get("flvl_m")))
        if fl is None:
            fl = flight_level(num(row.get("psal_m")))
        key = (tail, when, round(lat, 3), round(lon, 3), fl)
        if key in seen:
            continue
        seen.add(key)
        out.append((
            sort_key,
            {
                "tail": tail,
                "type": (row.get("subset") or "").strip(),
                "lat": round(lat, 3),
                "lon": round(lon, 3),
                "time": when,
                "fl": fl,
                "hpa": None,
                "dir": int(round(wdir)) if wdir is not None else None,
                "spd_kt": round(wspd * 1.94384, 1) if wspd is not None else None,
                "temp_c": round(temp_k - 273.15, 1) if temp_k is not None else None,
            },
        ))
    out.sort(key=lambda item: item[0])
    return [rep for _, rep in out]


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
    # Newest cycle first; fall back to earlier cycles if it yields nothing
    # (e.g. the file is still being uploaded when listed).
    found = obsproc.candidates(PATTERN)
    if not found:
        raise RuntimeError("no aircft file matching %s on NOMADS" % PATTERN)

    chosen = None
    last_error = None
    for day, name, hh, url in found:
        if not force and _current(name):
            return "aircraft: already current (%s)" % name
        path = obsproc.download(url, name, CACHE, day)
        try:
            reps = reports(list(csv.DictReader(io.StringIO(run_decoder(path)))))
        except Exception as exc:
            last_error = exc
            continue
        if reps:
            chosen = (name, hh, reps)
            break
        last_error = RuntimeError("no aircraft reports in %s" % name)

    if chosen is None:
        raise last_error or RuntimeError("no aircraft reports decoded")
    name, hh, reps = chosen

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    payload = {
        "generated_at": stamp,
        "source_file": name,
        "cycle": "%02dz" % hh,
        "count": len(reps),
        "reports": reps,
    }

    os.makedirs(DATA, exist_ok=True)
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, separators=(",", ":"))
    os.replace(tmp, OUT)

    with open(META, "w", encoding="utf-8") as fh:
        json.dump(
            {"source_file": name, "generated_at": stamp, "count": len(reps)}, fh
        )

    msg = "aircraft: %s -> %d reports" % (name, len(reps))
    log(msg)
    return msg


if __name__ == "__main__":
    update(force=True)
