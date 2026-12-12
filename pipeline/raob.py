"""Decode the GFS adpupa dump into Indian radiosonde profiles (data/adpupa.json)."""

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
OUT = os.path.join(DATA, "adpupa.json")
META = os.path.join(DATA, "adpupa_meta.json")
IGRA = os.path.join(ROOT, "pipeline", "igra_india.json")
TABLES = os.path.join(ROOT, "pipeline", "share", "bufr-tables")
PATTERN = r"gfs\.t(\d{2})z\.adpupa\.tm00\.bufr_d"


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
        [decoder_path(), "adpupa", path], capture_output=True, env=env, timeout=600
    )
    if proc.returncode != 0:
        raise RuntimeError(
            "adpupa decoder failed: " + proc.stderr.decode("utf-8", "replace")[:300]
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


def profiles(rows):
    with open(IGRA, encoding="utf-8") as fh:
        stations = {s["wmo"]: s for s in json.load(fh)}

    by_station = {}
    for row in rows:
        ident = (row.get("id") or "").strip()
        if not ident.isdigit():
            continue
        wmo = int(ident)
        meta = stations.get(wmo)
        if not meta:
            continue
        prof = by_station.get(wmo)
        if prof is None:
            stamp = "%s-%s-%s %s:00 UTC" % (
                (row.get("year") or "").strip(),
                (row.get("mnth") or "").strip().zfill(2),
                (row.get("days") or "").strip().zfill(2),
                (row.get("hour") or "").strip().zfill(2),
            )
            prof = {
                "wmo": wmo,
                "name": meta["name"],
                "lat": meta["lat"],
                "lon": meta["lon"],
                "elev_m": meta["elev_m"],
                "time": stamp,
                "levels": [],
            }
            by_station[wmo] = prof

        pres = num(row.get("pres_hpa"))
        temp = num(row.get("temp_k"))
        dewp = num(row.get("dewp_k"))
        wdir = num(row.get("wdir"))
        wspd = num(row.get("wspd"))
        if pres is None or pres <= 0 or pres > 1100 or temp is None:
            continue
        prof["levels"].append(
            [
                round(pres, 1),
                round(temp - 273.15, 1),
                round(dewp - 273.15, 1) if dewp is not None else None,
                int(round(wdir)) if wdir is not None else None,
                round(wspd, 1) if wspd is not None else None,
            ]
        )

    out = []
    for prof in by_station.values():
        prof["levels"].sort(key=lambda lv: -lv[0])
        dedup = []
        last_p = None
        for lv in prof["levels"]:
            if last_p is not None and abs(lv[0] - last_p) <= 0.05:
                continue
            dedup.append(lv)
            last_p = lv[0]
        prof["levels"] = dedup[:300]
        if len(prof["levels"]) >= 3:
            out.append(prof)
    out.sort(key=lambda p: p["wmo"])
    return out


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
    # Newest cycle first. Indian ascents are mostly 00/12Z, so a 06Z/18Z dump
    # can carry no usable Indian profile; fall back to earlier cycles then.
    found = obsproc.candidates(PATTERN)
    if not found:
        raise RuntimeError("no adpupa file matching %s on NOMADS" % PATTERN)

    chosen = None
    last_error = None
    for day, name, hh, url in found:
        if not force and _current(name):
            return "adpupa: already current (%s)" % name
        path = obsproc.download(url, name, CACHE, day)
        try:
            stations = profiles(
                list(csv.DictReader(io.StringIO(run_decoder(path))))
            )
        except Exception as exc:  # file may still be uploading; try previous cycle
            last_error = exc
            continue
        if stations:
            chosen = (name, hh, stations)
            break
        last_error = RuntimeError("no Indian soundings in %s" % name)

    if chosen is None:
        raise last_error or RuntimeError("no adpupa soundings decoded")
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

    msg = "adpupa: %s -> %d Indian soundings" % (name, len(stations))
    log(msg)
    return msg


if __name__ == "__main__":
    print(update(force=True))
