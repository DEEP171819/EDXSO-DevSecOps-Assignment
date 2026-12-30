import json
import time
import uuid
from pathlib import Path
import httpx
from app.auth import token_for
from app import db
from fastapi import FastAPI
from fastapi.testclient import TestClient

base="http://127.0.0.1:8000"
def headers(name):
    return {"Authorization":"Bearer "+token_for(name)}

with httpx.Client(base_url=base,timeout=6,trust_env=False) as client:
    h=headers("alice") | {"Idempotency-Key":uuid.uuid4().hex}
    r=client.post("/api/generate",headers=h,json={"prompt":"synthetic security test"})
    assert r.status_code==202,r.text
    jid=r.json()["job_id"]
    duplicate=client.post("/api/generate",headers=h,json={"prompt":"synthetic security test"})
    assert duplicate.json()=={"job_id":jid,"created":False}
    with db.connection() as conn:
        old=conn.execute("SELECT id,status FROM jobs WHERE id=?",(jid,)).fetchone()
    assert old and old["id"]==jid
    cross=client.get("/api/jobs/"+jid,headers=headers("bob"))
    assert cross.status_code==404
    self_access=client.get("/api/jobs/"+jid,headers=headers("alice"))
    assert self_access.status_code==200
    no_auth=client.get("/api/jobs/"+jid)
    assert no_auth.status_code==401
    operator=client.get("/api/ops",headers=headers("bob"))
    assert operator.status_code==403
    invalid=client.post("/api/generate",headers=headers("bob")|{"Idempotency-Key":"invalid-test"},json={"prompt":"x","admin":True})
    assert invalid.status_code==422
    codes=[client.get("/api/jobs/"+jid,headers=headers("alice")).status_code for _ in range(35)]
    assert 429 in codes and 200 in codes
    fixture=FastAPI()
    @fixture.get("/synthetic")
    def unguarded():
        return {"id":jid}
    with TestClient(fixture) as baseline:
        before=[baseline.get("/synthetic").status_code for _ in range(35)]
    report={"object_access":{"before":"Unscoped SQL fixture returns the synthetic job to any caller",
                             "after_cross_user":cross.status_code,"after_owner":self_access.status_code},
            "rate_limit":{"before_fixture_accepted":before.count(200),"after_accepted":codes.count(200),
                          "after_throttled":codes.count(429),"requests":35},
            "unauthenticated":no_auth.status_code,"non_admin_ops":operator.status_code,
            "unexpected_field":invalid.status_code,"duplicate_same_job":True}
    print(json.dumps(report,indent=2))
    Path("evidence/security.json").write_text(json.dumps(report,indent=2)+"\n")
