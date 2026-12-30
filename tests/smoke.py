import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
import httpx
from app.auth import token_for

def run():
    os.environ["TOKEN_SECRET"]=secrets.token_hex(32)
    with tempfile.TemporaryDirectory() as tmp:
        env=os.environ|{"DB_PATH":tmp+"/smoke.db","GENERATION_SECONDS":"30","WORKER_SLOTS":"4"}
        with open("evidence/smoke-api.log","w") as alog, open("evidence/smoke-worker.log","w") as wlog:
            api=subprocess.Popen([sys.executable,"-m","uvicorn","app.main:app","--host","127.0.0.1","--port","8001","--no-access-log"],env=env,stdout=alog,stderr=alog)
            worker=None
            try:
                with httpx.Client(base_url="http://127.0.0.1:8001",trust_env=False,timeout=5) as c:
                    for _ in range(100):
                        try:
                            if c.get("/api/probe").status_code==200:break
                        except httpx.HTTPError:pass
                        time.sleep(.1)
                    worker=subprocess.Popen([sys.executable,"-m","app.worker"],env=env,stdout=wlog,stderr=wlog)
                    h={"Authorization":"Bearer "+token_for("smoke"),"Idempotency-Key":uuid.uuid4().hex}
                    start=time.monotonic()
                    r=c.post("/api/generate",headers=h,json={"prompt":"Synthetic 30 second smoke job"})
                    assert r.status_code==202,r.text
                    jid=r.json()["job_id"]
                    accepted=round(time.monotonic()-start,3)
                    balance=c.get("/api/account",headers=h).json()
                    assert balance=={"credits":10,"reserved":1}
                    while time.monotonic()-start<45:
                        status=c.get("/api/jobs/"+jid,headers=h).json()
                        if status["status"]=="succeeded":break
                        time.sleep(2)
                    else:raise RuntimeError("Job did not finish")
                    final=c.get("/api/account",headers=h).json()
                    assert final=={"credits":9,"reserved":0}
                    report={"generation_seconds":30,"accepted_seconds":accepted,"completed_observed_seconds":round(time.monotonic()-start,3),"before_completion":balance,"after_completion":final,"status":status["status"]}
                    Path("evidence/smoke.json").write_text(json.dumps(report,indent=2)+"\n")
                    print(json.dumps(report,indent=2))
            finally:
                for p in (worker,api):
                    if p:
                        p.terminate();p.wait(timeout=10)
if __name__=="__main__":run()
