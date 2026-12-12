"""Local dashboard server: serves the map and refreshes METAR, satellite winds,
radiosondes (adpupa), GPS precipitable water (gpsipw), aircraft reports
(aircft) and SIGMETs.

Run:  python server.py          (default http://127.0.0.1:8000/)
Env:  HOST=127.0.0.1 (use 0.0.0.0 in a container), PORT=8000,
      METAR_INTERVAL=600, SATWND_INTERVAL=900, OBS_INTERVAL=3600,
      SIGMET_INTERVAL=600
"""

import inspect
import json
import os
import sys
import threading
import time
import traceback
from datetime import datetime, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))

import aircraft  # noqa: E402
import fetch_metar  # noqa: E402
import gpsipw  # noqa: E402
import raob  # noqa: E402
import satwnd  # noqa: E402
import sigmet  # noqa: E402

HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8000"))
METAR_INTERVAL = int(os.environ.get("METAR_INTERVAL", "600"))
SATWND_INTERVAL = int(os.environ.get("SATWND_INTERVAL", "900"))
OBS_INTERVAL = int(os.environ.get("OBS_INTERVAL", "3600"))
SIGMET_INTERVAL = int(os.environ.get("SIGMET_INTERVAL", "600"))

status = {
    "metar": {"at": None, "message": "pending"},
    "satwnd": {"at": None, "message": "pending"},
    "adpupa": {"at": None, "message": "pending"},
    "gpsipw": {"at": None, "message": "pending"},
    "aircraft": {"at": None, "message": "pending"},
    "sigmet": {"at": None, "message": "pending"},
}
status_lock = threading.Lock()


def log(message):
    stamp = datetime.now(timezone.utc).strftime("%H:%M:%SZ")
    print("[%s] %s" % (stamp, message), flush=True)


def run_job(name, func, force=False):
    try:
        if "force" in inspect.signature(func).parameters:
            message = func(log=log, force=force)
        else:
            message = func(log=log)
    except Exception as exc:
        message = "%s failed: %s" % (name, exc)
        log(message)
        log(traceback.format_exc().strip().splitlines()[-1])
    with status_lock:
        status[name]["at"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        status[name]["message"] = message


def refresher():
    jobs = [
        ("metar", fetch_metar.update, METAR_INTERVAL),
        ("satwnd", satwnd.update, SATWND_INTERVAL),
        ("adpupa", raob.update, OBS_INTERVAL),
        ("gpsipw", gpsipw.update, OBS_INTERVAL),
        ("aircraft", aircraft.update, OBS_INTERVAL),
        ("sigmet", sigmet.update, SIGMET_INTERVAL),
    ]
    last = {name: 0.0 for name, func, interval in jobs}
    # One thread per due job, guarded so a job never runs twice concurrently
    # (its output file is replaced atomically, but two runs would race on it).
    locks = {name: threading.Lock() for name, func, interval in jobs}

    def run(name, func, force):
        try:
            run_job(name, func, force=force)
        finally:
            last[name] = time.time()
            locks[name].release()

    first = True
    while True:
        now = time.time()
        for name, func, interval in jobs:
            if first or now - last[name] >= interval:
                if locks[name].acquire(blocking=False):
                    threading.Thread(
                        target=run, args=(name, func, first), daemon=True
                    ).start()
        first = False
        time.sleep(30)


class Handler(SimpleHTTPRequestHandler):
    def end_headers(self):
        if self.path.startswith("/data/"):
            self.send_header("Cache-Control", "no-store, max-age=0")
        super().end_headers()

    def do_GET(self):
        if self.path.split("?")[0] == "/status.json":
            with status_lock:
                payload = json.dumps(status, indent=2).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        super().do_GET()

    def log_message(self, fmt, *args):
        if self.command == "GET" and "/data/" in (self.path or ""):
            return
        super().log_message(fmt, *args)


def main():
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    thread = threading.Thread(target=refresher, daemon=True)
    thread.start()

    handler = partial(Handler, directory=ROOT)
    server = ThreadingHTTPServer((HOST, PORT), handler)
    log("serving %s at http://%s:%d/" % (ROOT, HOST, PORT))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log("stopped")


if __name__ == "__main__":
    main()
