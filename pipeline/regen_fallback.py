"""Refresh the FALLBACK_STATIONS snapshot embedded in index.html from data/metar.json.

The page falls back to this snapshot when opened via file:// or served without
the live JSON. Run after fetch_metar.py:  python pipeline/regen_fallback.py
"""

import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(ROOT, "index.html")
METAR = os.path.join(ROOT, "data", "metar.json")


def main():
    with open(METAR, encoding="utf-8") as fh:
        payload = json.load(fh)
    stations = payload["stations"]
    blob = json.dumps(stations, separators=(",", ":"), ensure_ascii=False)
    if "</script>" in blob:
        raise RuntimeError("station data unexpectedly contains </script>")

    with open(INDEX, encoding="utf-8") as fh:
        html = fh.read()

    new_html, n = re.subn(
        r"const FALLBACK_STATIONS = .*?(?=;\n)",
        "const FALLBACK_STATIONS = " + blob,
        html,
        count=1,
        flags=re.S,
    )
    if n != 1:
        raise RuntimeError("FALLBACK_STATIONS line not found in index.html")
    new_html, n = re.subn(
        r"Data joined .*? UTC",
        "Data joined %s UTC" % payload.get("generated_at", ""),
        new_html,
        count=1,
    )
    if n != 1:
        raise RuntimeError("'Data joined' line not found in index.html")

    with open(INDEX, "w", encoding="utf-8") as fh:
        fh.write(new_html)
    print(
        "fallback refreshed: %d stations from %s (%s)"
        % (len(stations), METAR, payload.get("generated_at"))
    )


if __name__ == "__main__":
    main()
