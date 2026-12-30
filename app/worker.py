import json
import os
import socket
import time
from concurrent.futures import ThreadPoolExecutor
from app import db

DELAY = float(os.getenv("GENERATION_SECONDS", "30"))
SLOTS = int(os.getenv("WORKER_SLOTS", "4"))

def work(job):
    print(json.dumps({"event":"job_started","job_id":job["id"],"attempt":job["attempts"]}), flush=True)
    time.sleep(DELAY)
    success = job["mode"] == "success" or (job["mode"] == "retry" and job["attempts"] > 1)
    committed = db.finish(job, success)
    print(json.dumps({"event":"job_finished","job_id":job["id"],"success":success,"committed":committed}), flush=True)

def main():
    db.init()
    active = set()
    with ThreadPoolExecutor(max_workers=SLOTS) as pool:
        last = 0
        while True:
            if time.monotonic()-last > 2:
                db.heartbeat(socket.gethostname() + "-" + str(os.getpid()))
                last = time.monotonic()
            for future in list(active):
                if future.done():
                    active.remove(future)
                    if future.exception():
                        print(json.dumps({"event":"worker_error","type":type(future.exception()).__name__}), flush=True)
            if len(active) < SLOTS:
                job = db.claim(max(10, DELAY+15))
                if job:
                    active.add(pool.submit(work, job))
                    continue
            time.sleep(.08)

if __name__ == "__main__":
    main()
