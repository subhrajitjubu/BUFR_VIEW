"""Assemble the deployable static site into dist/.

The live host only ever needs the contents of dist/: index.html plus the JSON
feeds under data/. Nothing here needs Python, Fortran or the pipeline at run
time; this script is run wherever the data was refreshed (CI or a dev box).

Usage:  python pipeline/build_site.py
"""

import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
DIST = os.path.join(ROOT, "dist")

# Optional files copied verbatim when present (custom domain, custom 404).
EXTRAS = ("CNAME", "404.html")


def main():
    if not os.path.isfile(os.path.join(ROOT, "index.html")):
        raise SystemExit("index.html missing")
    if not os.path.isdir(DATA):
        raise SystemExit("data/ missing; run the pipeline first")

    if os.path.isdir(DIST):
        shutil.rmtree(DIST)
    shutil.copytree(DATA, os.path.join(DIST, "data"), ignore=shutil.ignore_patterns("cache", "_*"))

    shutil.copy2(os.path.join(ROOT, "index.html"), DIST)
    copied = ["index.html"]
    for name in EXTRAS:
        src = os.path.join(ROOT, name)
        if os.path.isfile(src):
            shutil.copy2(src, DIST)
            copied.append(name)

    feeds = sorted(os.listdir(os.path.join(DIST, "data")))
    if not any(name.endswith(".json") for name in feeds):
        raise SystemExit("dist/data has no JSON feeds; run the pipeline first")

    total = sum(
        os.path.getsize(os.path.join(base, name))
        for base, _, names in os.walk(DIST)
        for name in names
    )
    print("site: %d feed file(s), %.1f MB -> %s" % (len(feeds), total / 1e6, DIST))
    print("      " + ", ".join(copied + ["data/" + name for name in feeds]))


if __name__ == "__main__":
    main()
