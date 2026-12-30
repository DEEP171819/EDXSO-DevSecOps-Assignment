import json
import os
import re
import time
from urllib.request import urlopen
from app import db

BASE = os.getenv("PROBE_URL", "http://127.0.0.1:8000").rstrip("/")

def probe():
    try:
        with urlopen(BASE + "/", timeout=3) as response:
            html = response.read().decode()
        match = re.search(r'<meta name="api-base" content="([^"]+)"', html)
        if not match or match.group(1) != "/api":
            return False, "Frontend API base is not same-origin /api"
        with urlopen(BASE + "/api/probe", timeout=3) as response:
            if json.load(response).get("status") != "ok":
                return False, "API probe response invalid"
        return True, "Frontend configuration and API reachable"
    except Exception as exc:
        return False, "Synthetic probe failed: " + type(exc).__name__

def main():
    db.init()
    while True:
        ok, detail = probe()
        with db.connection(True) as conn:
            conn.execute("INSERT INTO probes VALUES(?,?,?)", (time.time(), int(ok), detail))
            cutoff = time.time()-86400
            for table in ("requests","probes","security_events"):
                conn.execute(f"DELETE FROM {table} WHERE at<?", (cutoff,))
        print(json.dumps({"event":"synthetic_probe","ok":ok,"detail":detail}), flush=True)
        time.sleep(5)

if __name__ == "__main__":
    main()
