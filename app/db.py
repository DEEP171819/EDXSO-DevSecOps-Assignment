import os
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

DB = os.getenv("DB_PATH", "data/studio.db")
SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts(
  owner TEXT PRIMARY KEY, credits INTEGER NOT NULL CHECK(credits >= 0),
  reserved INTEGER NOT NULL DEFAULT 0 CHECK(reserved >= 0 AND reserved <= credits)
);
CREATE TABLE IF NOT EXISTS jobs(
  id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES accounts(owner),
  idem TEXT NOT NULL, prompt TEXT NOT NULL, mode TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'queued', attempts INTEGER NOT NULL DEFAULT 0,
  lease TEXT, lease_until REAL, result TEXT,
  created REAL NOT NULL, updated REAL NOT NULL, UNIQUE(owner, idem)
);
CREATE INDEX IF NOT EXISTS jobs_queue ON jobs(status, created);
CREATE INDEX IF NOT EXISTS jobs_owner ON jobs(owner, id);
CREATE TABLE IF NOT EXISTS requests(
  at REAL, path TEXT, status INTEGER, ms REAL
);
CREATE INDEX IF NOT EXISTS requests_at ON requests(at);
CREATE TABLE IF NOT EXISTS heartbeats(worker TEXT PRIMARY KEY, at REAL);
CREATE TABLE IF NOT EXISTS probes(at REAL, ok INTEGER, detail TEXT);
CREATE TABLE IF NOT EXISTS security_events(at REAL, kind TEXT);
"""

@contextmanager
def connection(write=False):
    conn = sqlite3.connect(DB, timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=10000")
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        if write:
            conn.execute("BEGIN IMMEDIATE")
        yield conn
        if write:
            conn.commit()
    except Exception:
        if write:
            conn.rollback()
        raise
    finally:
        conn.close()

def init():
    Path(DB).parent.mkdir(parents=True, exist_ok=True)
    with connection() as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA)
    os.chmod(DB, 0o600)

def create_job(owner, key, prompt, mode):
    now = time.time()
    with connection(True) as conn:
        old = conn.execute("SELECT * FROM jobs WHERE owner=? AND idem=?", (owner, key)).fetchone()
        if old:
            if (old["prompt"], old["mode"]) != (prompt, mode):
                raise ValueError("Idempotency key already used for another request")
            return old["id"], False
        conn.execute("INSERT OR IGNORE INTO accounts(owner, credits) VALUES(?, 10)", (owner,))
        changed = conn.execute(
            "UPDATE accounts SET reserved=reserved+1 WHERE owner=? AND credits-reserved>=1", (owner,)
        ).rowcount
        if not changed:
            raise ValueError("No available credits")
        job_id = uuid.uuid4().hex
        conn.execute(
            "INSERT INTO jobs(id,owner,idem,prompt,mode,created,updated) VALUES(?,?,?,?,?,?,?)",
            (job_id, owner, key, prompt, mode, now, now)
        )
        return job_id, True

def get_job(owner, job_id):
    with connection() as conn:
        row = conn.execute(
            "SELECT id,status,attempts,result FROM jobs WHERE owner=? AND id=?", (owner, job_id)
        ).fetchone()
        return dict(row) if row else None

def account(owner):
    with connection() as conn:
        row = conn.execute("SELECT credits,reserved FROM accounts WHERE owner=?", (owner,)).fetchone()
        return dict(row) if row else {"credits": 10, "reserved": 0}

def claim(lease_seconds):
    now = time.time()
    with connection(True) as conn:
        expired = conn.execute("SELECT * FROM jobs WHERE status='running' AND lease_until<?", (now,)).fetchall()
        for job in expired:
            fail_or_retry(conn, job, now)
        job = conn.execute("SELECT * FROM jobs WHERE status='queued' ORDER BY created LIMIT 1").fetchone()
        if not job:
            return None
        lease = uuid.uuid4().hex
        conn.execute(
            "UPDATE jobs SET status='running', attempts=attempts+1, lease=?, lease_until=?, updated=? WHERE id=?",
            (lease, now+lease_seconds, now, job["id"])
        )
        return dict(job) | {"lease": lease, "attempts": job["attempts"]+1}

def fail_or_retry(conn, job, now):
    status = "queued" if job["attempts"] < 2 else "failed"
    conn.execute("UPDATE jobs SET status=?,lease=NULL,lease_until=NULL,updated=? WHERE id=?", (status, now, job["id"]))
    if status == "failed":
        conn.execute("UPDATE accounts SET reserved=reserved-1 WHERE owner=?", (job["owner"],))

def finish(job, success):
    with connection(True) as conn:
        current = conn.execute("SELECT * FROM jobs WHERE id=? AND status='running' AND lease=?", (job["id"], job["lease"])).fetchone()
        if not current or current["lease_until"] < time.time():
            return False
        if success:
            conn.execute("UPDATE jobs SET status='succeeded', result=?, lease=NULL, lease_until=NULL,updated=? WHERE id=?",
                         ("Synthetic video generated", time.time(), job["id"]))
            conn.execute("UPDATE accounts SET credits=credits-1,reserved=reserved-1 WHERE owner=?", (job["owner"],))
        else:
            fail_or_retry(conn, current, time.time())
        return True

def heartbeat(worker):
    with connection(True) as conn:
        conn.execute("INSERT INTO heartbeats VALUES(?,?) ON CONFLICT(worker) DO UPDATE SET at=excluded.at", (worker,time.time()))

def record_request(path, status, ms):
    with connection(True) as conn:
        conn.execute("INSERT INTO requests VALUES(?,?,?,?)", (time.time(),path,status,ms))

def security_event(kind):
    with connection(True) as conn:
        conn.execute("INSERT INTO security_events VALUES(?,?)", (time.time(),kind))
