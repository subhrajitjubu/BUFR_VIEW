"""Shared helpers for NCEP obsproc (GFS observation dumps)."""

import os
import re
import urllib.request
from datetime import datetime, timedelta, timezone

BASE = "https://nomads.ncep.noaa.gov/pub/data/nccf/com/obsproc/prod/gfs.%s/"
UA = {"User-Agent": "metar-html/1.0 (personal project)"}


def http_text(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.read().decode("utf-8", "replace")


def candidates(pattern, days=(0, 1)):
    """Return [(day, name, hh, url), ...] for every matching file, newest first."""
    rx = re.compile(pattern)
    now = datetime.now(timezone.utc)
    out = []
    seen = set()
    for offset in days:
        day = (now - timedelta(days=offset)).strftime("%Y%m%d")
        try:
            html = http_text(BASE % day)
        except Exception:
            continue
        for m in rx.finditer(html):
            name = m.group(0)
            url = (BASE % day) + name
            # NOMADS lists each file twice (href and link text); dedupe so a
            # failed decode does not retry the same file.
            if url in seen:
                continue
            seen.add(url)
            out.append((day, name, int(m.group(1)), url))
    out.sort(key=lambda c: (c[0], c[2]), reverse=True)
    return out


def latest_file(pattern):
    """Return (day, name, hh, url) for the newest matching file on NOMADS."""
    found = candidates(pattern)
    if found:
        return found[0]
    raise RuntimeError("no obsproc file matching %s on NOMADS" % pattern)


def prune(cache_dir, predicate, keep):
    """Delete all but the `keep` most recently modified files matching predicate."""
    try:
        entries = [
            os.path.join(cache_dir, fn)
            for fn in os.listdir(cache_dir)
            if predicate(fn) and os.path.isfile(os.path.join(cache_dir, fn))
        ]
    except OSError:
        return
    entries.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    for path in entries[keep:]:
        try:
            os.remove(path)
        except OSError:
            pass


def download(url, name, cache_dir, day=None):
    os.makedirs(cache_dir, exist_ok=True)
    # Key the cache by day too: "gfs.t00z..." exists every day, and a bare
    # filename would silently reuse yesterday's file for today's cycle.
    local = "%s.%s" % (day, name) if day else name
    path = os.path.join(cache_dir, local)
    if os.path.exists(path):
        return path
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=300) as resp, open(path, "wb") as fh:
        fh.write(resp.read())
    parts = name.split(".")
    if len(parts) >= 3:
        kind = parts[2]
        prune(cache_dir, lambda fn: (".%s." % kind) in fn, keep=3)
    return path
