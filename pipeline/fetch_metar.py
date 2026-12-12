"""Fetch live METAR/TAF for the Indian station inventory and write data/metar.json."""

import json
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INVENTORY = os.path.join(ROOT, "stations_india.json")
OUT = os.path.join(ROOT, "data", "metar.json")
UA = {"User-Agent": "metar-html/1.0 (personal project)"}


def http_json(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read().decode("utf-8"))


def utc_string(epoch):
    return datetime.fromtimestamp(float(epoch), tz=timezone.utc).strftime("%Y-%m-%d %H:%M")


def latest_by(records, key, time_field):
    out = {}
    for rec in records:
        ident = rec.get(key)
        if not ident:
            continue
        cur = out.get(ident)
        if cur is None or rec.get(time_field, 0) > cur.get(time_field, 0):
            out[ident] = rec
    return out


def latest_taf(records):
    """Newest issued TAF per station (issueTime, then validity end as tiebreak).

    Keying on validTimeTo alone can prefer an older long-validity TAF over a
    newer amended one with a shorter window.
    """
    out = {}
    for rec in records:
        ident = rec.get("icaoId")
        if not ident:
            continue
        cur = out.get(ident)
        key = (rec.get("issueTime") or "", rec.get("validTimeTo") or 0)
        if cur is None or key > ((cur.get("issueTime") or ""), cur.get("validTimeTo") or 0):
            out[ident] = rec
    return out


def update(log=print):
    with open(INVENTORY, encoding="utf-8-sig") as fh:
        inventory = json.load(fh)

    ids = [row["icao"] for row in inventory if row.get("icao")]
    id_list = ",".join(ids)

    metars = http_json(
        "https://aviationweather.gov/api/data/metar?ids=%s&format=json&hours=6"
        % urllib.parse.quote(id_list)
    )
    tafs = http_json(
        "https://aviationweather.gov/api/data/taf?ids=%s&format=json"
        % urllib.parse.quote(id_list)
    )

    metar_by = latest_by(metars, "icaoId", "obsTime")
    taf_by = latest_taf(tafs)
    now = time.time()

    stations = []
    for row in inventory:
        ident = row.get("icao")
        if not ident:
            continue
        m = metar_by.get(ident)
        t = taf_by.get(ident)
        metar_active = bool(m and (now - m.get("obsTime", 0)) <= 3 * 3600)
        taf_valid = bool(t and t.get("validTimeTo", 0) > now)

        stations.append({
            "icao": ident,
            "iata": row.get("iata") or "",
            "name": row.get("name") or "",
            "fir": row.get("fir") or "",
            "state": row.get("state") or "",
            "lat": row.get("lat"),
            "lon": row.get("lon"),
            "elev_m": row.get("elev_m"),
            "catalogue_metar": bool(row.get("catalogue_metar")),
            "catalogue_taf": bool(row.get("catalogue_taf")),
            "metar_active": metar_active,
            "metar_obs_utc": utc_string(m["obsTime"]) if m else "",
            "metar_raw": m.get("rawOb", "") if m else "",
            "taf_valid": taf_valid,
            "taf_issued_utc": t.get("issueTime", "") if t else "",
            "taf_valid_to": utc_string(t["validTimeTo"]) if t else "",
            "taf_raw": t.get("rawTAF", "") if t else "",
            "temp_c": m.get("temp") if m else None,
            "dewp_c": m.get("dewp") if m else None,
            "weather": m.get("wxString", "") if m else "",
            "fltcat": m.get("fltCat", "") if m else "",
        })

    payload = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
        "count": len(stations),
        "reporting": sum(1 for s in stations if s["metar_active"]),
        "stations": stations,
    }

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, separators=(",", ":"))
    os.replace(tmp, OUT)

    msg = "METAR: %d stations, %d reporting" % (payload["count"], payload["reporting"])
    log(msg)
    return msg


if __name__ == "__main__":
    print(update())
