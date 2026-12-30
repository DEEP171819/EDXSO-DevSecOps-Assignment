import asyncio
import html
import json
import os
import time
import threading
import uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Depends, Header
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal
from app import db, auth

@asynccontextmanager
async def lifespan(app):
    auth.secret()
    db.init()
    yield

app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
windows = defaultdict(deque)
rate_lock = threading.Lock()
ROOT = Path(__file__).parent

@app.middleware("http")
async def telemetry(request, call_next):
    start = time.monotonic()
    request_id = uuid.uuid4().hex
    request.state.request_id = request_id
    path = request.url.path
    try:
        if int(request.headers.get("content-length", "0")) > 4096:
            response = JSONResponse({"detail":"Request too large"}, status_code=413)
        elif request.method == "POST" and path == "/api/generate":
            body = await request.body()
            if len(body) > 4096:
                response = JSONResponse({"detail":"Request too large"}, status_code=413)
            else:
                response = await call_next(request)
        else:
            response = await call_next(request)
    except Exception:
        response = JSONResponse({"detail":"Internal error"}, status_code=500)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"
    if path.startswith("/api/") and path not in ("/api/probe", "/api/ops"):
        ms = round((time.monotonic()-start)*1000, 2)
        route = "/api/jobs/{id}" if path.startswith("/api/jobs/") else (path if path in ("/api/generate","/api/account") else "/api/other")
        db.record_request(route, response.status_code, ms)
        print(json.dumps({"event":"request","request_id":request_id,"job_id":getattr(request.state,"job_id",None),"path":route,"status":response.status_code,"ms":ms}), flush=True)
    return response

def user(request: Request):
    owner = auth.identify(request.headers.get("authorization",""))
    if not owner:
        db.security_event("auth_failure")
        raise HTTPException(401, "Authentication required")
    return owner

def rate(owner, bucket, limit):
    now = time.monotonic()
    with rate_lock:
        window = windows[(owner,bucket)]
        while window and now-window[0] >= 60:
            window.popleft()
        if len(window) >= limit:
            db.security_event("rate_limit")
            raise HTTPException(429, "Rate limit exceeded", headers={"Retry-After":"60"})
        window.append(now)

class Generation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    prompt: str = Field(min_length=1, max_length=500)
    mode: Literal["success","fail","retry"] = "success"

@app.get("/", response_class=HTMLResponse)
def home():
    base = html.escape(os.getenv("PUBLIC_API_BASE","/api"), quote=True)
    return (ROOT/"index.html").read_text().replace("__API_BASE__", base)

@app.get("/ops", response_class=HTMLResponse)
def ops():
    return (ROOT/"ops.html").read_text()

@app.get("/api/probe")
def probe():
    with db.connection() as conn:
        conn.execute("SELECT 1").fetchone()
    return {"status":"ok"}

@app.post("/api/generate", status_code=202)
async def generate(data: Generation, request: Request, owner=Depends(user), key: str=Header(alias="Idempotency-Key",min_length=8,max_length=100)):
    rate(owner,"generate",15)
    if owner == "admin":
        raise HTTPException(403,"Use a regular demo user")
    try:
        job_id, created = db.create_job(owner,key,data.prompt,data.mode)
    except ValueError as exc:
        raise HTTPException(402 if str(exc)=="No available credits" else 409,str(exc))
    request.state.job_id = job_id
    if os.getenv("SYNC_BASELINE") == "1":
        until = time.monotonic()+60
        while time.monotonic()<until:
            if db.get_job(owner,job_id)["status"] in ("succeeded","failed"):
                break
            await asyncio.sleep(.05)
    return {"job_id":job_id,"created":created}

@app.get("/api/jobs/{job_id}")
def job(job_id: str, request: Request, owner=Depends(user)):
    rate(owner,"read",30)
    request.state.job_id = job_id
    result = db.get_job(owner,job_id)
    if not result:
        db.security_event("object_denial")
        raise HTTPException(404,"Job not found")
    return result

@app.get("/api/account")
def account(owner=Depends(user)):
    rate(owner,"read",30)
    return db.account(owner)

@app.get("/api/ops")
def metrics(owner=Depends(user)):
    if owner != "admin":
        db.security_event("auth_failure")
        raise HTTPException(403,"Operator access required")
    now = time.time()
    with db.connection() as conn:
        req = conn.execute("SELECT status,ms FROM requests WHERE at>?",(now-60,)).fetchall()
        jobs = {row["status"]:row["n"] for row in conn.execute("SELECT status,count(*) n FROM jobs GROUP BY status")}
        workers = conn.execute("SELECT count(*) FROM heartbeats WHERE at>?",(now-10,)).fetchone()[0]
        probe = conn.execute("SELECT * FROM probes ORDER BY at DESC LIMIT 1").fetchone()
        sec = {row["kind"]:row["n"] for row in conn.execute("SELECT kind,count(*) n FROM security_events WHERE at>? GROUP BY kind",(now-60,))}
    durations = sorted(row["ms"] for row in req)
    errors = sum(row["status"] >= 500 for row in req)
    completed = jobs.get("failed",0)+jobs.get("succeeded",0)
    auth_denied = sec.get("auth_failure",0)+sec.get("object_denial",0)
    probe_ok = bool(probe and probe["ok"] and now-probe["at"]<20)
    alerts = [
        {"name":"Broken generation journey","firing":not probe_ok,"action":"Check frontend API base / edge; roll back"},
        {"name":"Worker missing","firing":workers==0,"action":"Check worker logs and restart; reconcile leases"},
        {"name":"API server errors","firing":len(req)>=3 and errors/len(req)>=.05,"action":"Inspect request logs and recent deployments"},
        {"name":"Queue backlog","firing":jobs.get("queued",0)>=20,"action":"Check worker capacity and database locks"},
        {"name":"Repeated access denials","firing":auth_denied>=3,"action":"Review request IDs and user authorization"},
        {"name":"Rate limit triggered","firing":sec.get("rate_limit",0)>=3,"action":"Review access patterns and edge rate limits"}
    ]
    return {"request_rate":round(len(req)/60,2),"error_rate":round(errors/max(1,len(req))*100,2),
            "p95_ms":durations[min(len(durations)-1,int(.95*len(durations)))] if durations else 0,
            "queue_length":jobs.get("queued",0),"running":jobs.get("running",0),"succeeded":jobs.get("succeeded",0),
            "failed":jobs.get("failed",0),"job_failure_rate":round(100*jobs.get("failed",0)/max(1,completed),2),
            "workers":workers,"probe":probe["detail"] if probe else "No probe yet","alerts":alerts,
            "access_denials":auth_denied,"rate_limits":sec.get("rate_limit",0)}
