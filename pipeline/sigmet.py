"""Fetch active international SIGMETs for the India region and write
data/sigmet.json for the browser.

Source: https://aviationweather.gov/api/data/isigmet (public, no key).
The feed is global; we keep every polygon whose bounding box overlaps the
India window so hazards just outside the border still show when they affect
Indian airspace.

Run:  python pipeline/sigmet.py
"""

import hashlib
import json
import os
import urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(DATA, "sigmet.json")
META = os.path.join(DATA, "sigmet_meta.json")
UA = {"User-Agent": "metar-html/1.0 (personal project)"}

URL = "https://aviationweather.gov/api/data/isigmet?format=json"

# India window with a margin for adjacent seas and neighbour FIRs.
LAT_MIN, LAT_MAX = 2.0, 40.0
LON_MIN, LON_MAX = 62.0, 100.0

HAZARDS = {
    "TS": "Thunderstorm",
    "TURB": "Turbulence",
    "ICE": "Icing",
    "VA": "Volcanic ash",
    "TC": "Tropical cyclone",
    "MTW": "Mountain wave",
    "DS": "Duststorm",
    "SS": "Sandstorm",
    "OTH": "Other",
}


def http_json(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.load(resp)


def points(coords):
    """Return [(lat, lon), ...] from the several shapes the API uses."""
    out = []
    for item in coords or []:
        if isinstance(item, dict):
            lat, lon = item.get("lat"), item.get("lon")
            if lat is not None and lon is not None:
                out.append((float(lat), float(lon)))
        elif isinstance(item, (list, tuple)):
            if len(item) == 2 and all(isinstance(v, (int, float)) for v in item):
                a, b = float(item[0]), float(item[1])
                # The API normally uses dicts; if it ever sends pairs, assume
                # [lat, lon] unless that is impossible for this region.
                if abs(a) <= 90 and abs(b) <= 180:
                    out.append((a, b))
                else:
                    out.append((b, a))
            else:
                out.extend(points(item))
    return out


def overlaps_india(pts):
    if not pts:
        return False
    lats = [p[0] for p in pts]
    lons = [p[1] for p in pts]
    return (
        max(lats) >= LAT_MIN
        and min(lats) <= LAT_MAX
        and max(lons) >= LON_MIN
        and min(lons) <= LON_MAX
    )


def iso_utc(epoch):
    try:
        dt = datetime.fromtimestamp(int(epoch), tz=timezone.utc)
    except (TypeError, ValueError, OSError):
        return ""
    return dt.strftime("%Y-%m-%d %H:%M UTC")


def feature(item):
    pts = points(item.get("coords"))
    if len(pts) < 3:
        return None
    ring = [[round(lon, 3), round(lat, 3)] for lat, lon in pts]
    if ring[0] != ring[-1]:
        ring.append(ring[0])
    hazard = (item.get("hazard") or "OTH").upper()
    return {
        "type": "Feature",
        "geometry": {"type": "Polygon", "coordinates": [ring]},
        "properties": {
            "icao": item.get("icaoId") or "",
            "fir": item.get("firName") or item.get("firId") or "",
            "series": item.get("seriesId") or "",
            "hazard": hazard,
            "hazard_name": HAZARDS.get(hazard, hazard),
            "qualifier": item.get("qualifier") or "",
            "valid_from": iso_utc(item.get("validTimeFrom")),
            "valid_to": iso_utc(item.get("validTimeTo")),
            "base_ft": item.get("base"),
            "top_ft": item.get("top"),
            "movement": " ".join(
                part for part in (item.get("dir"), item.get("spd")) if part
            ).strip(),
            "raw": (item.get("rawSigmet") or "").strip(),
        },
    }


def update(log=print, force=False):
    items = http_json(URL)
    features = []
    seen = set()
    for item in items:
        feat = feature(item)
        if feat is None:
            continue
        props = feat["properties"]
        if not overlaps_india([(c[1], c[0]) for c in feat["geometry"]["coordinates"][0]]):
            continue
        key = (props["fir"], props["series"], props["raw"])
        if key in seen:
            continue
        seen.add(key)
        features.append(feat)

    features.sort(key=lambda f: (f["properties"]["valid_to"], f["properties"]["fir"]))
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    signature = hashlib.sha1(
        json.dumps(features, sort_keys=True).encode("utf-8")
    ).hexdigest()

    if not force and os.path.exists(META) and os.path.exists(OUT):
        try:
            with open(META, encoding="utf-8") as fh:
                meta = json.load(fh)
            if meta.get("signature") == signature:
                return "sigmet: no change (%d active)" % len(features)
        except Exception:
            pass

    payload = {
        "type": "FeatureCollection",
        "generated_at": stamp,
        "count": len(features),
        "features": features,
    }
    os.makedirs(DATA, exist_ok=True)
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, separators=(",", ":"))
    os.replace(tmp, OUT)
    with open(META, "w", encoding="utf-8") as fh:
        json.dump(
            {
                "generated_at": stamp,
                "count": len(features),
                "signature": signature,
            },
            fh,
        )

    msg = "sigmet: %d active polygons" % len(features)
    log(msg)
    return msg


if __name__ == "__main__":
    update(force=True)
