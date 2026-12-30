import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
from pathlib import Path
import httpx
from playwright.sync_api import sync_playwright
from tests.render_metrics import render

from app.auth import token_for

ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
secret=secrets.token_hex(32)
os.environ["TOKEN_SECRET"]=secret
os.environ["NO_PROXY"]="127.0.0.1,localhost"
procs=[]
def launch(args,env,log):
    f=open(log,"w")
    p=subprocess.Popen(args,env=env,stdout=f,stderr=subprocess.STDOUT)
    procs.append((p,f))
    return p
def stop(p):
    p.terminate()
    try:p.wait(timeout=5)
    except subprocess.TimeoutExpired:p.kill();p.wait()
def api(env,label):
    p=launch([sys.executable,"-m","uvicorn","app.main:app","--host","127.0.0.1","--port","8000","--no-access-log"],env,f"evidence/{label}-api.log")
    for _ in range(100):
        try:
            if httpx.get("http://127.0.0.1:8000/api/probe",timeout=.5,trust_env=False).status_code==200:return p
        except httpx.HTTPError:pass
        time.sleep(.1)
    raise RuntimeError("API did not start")

def snapshot(name):
    metrics=httpx.get("http://127.0.0.1:8000/api/ops",headers={"Authorization":"Bearer "+token_for("admin")},trust_env=False).json()
    Path(f"evidence/{name}.json").write_text(json.dumps(metrics,indent=2)+"\n")
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH","/usr/bin/chromium"),args=["--no-sandbox"])
            page=browser.new_page(viewport={"width":1150,"height":900},device_scale_factor=1)
            page.goto("http://127.0.0.1:8000/ops")
            page.locator("#token").fill(token_for("admin"))
            page.get_by_role("button",name="Refresh dashboard").click()
            page.wait_for_selector(".tile")
            page.screenshot(path=f"evidence/{name}.png",full_page=True)
            browser.close()
    except Exception as exc:
        print("Browser unavailable; rendering measured API snapshot:",type(exc).__name__,flush=True)
        render(metrics,f"evidence/{name}.png")

try:
    with tempfile.TemporaryDirectory() as tmp:
        for label in ("before","after"):
            env=os.environ.copy()|{"DB_PATH":f"{tmp}/{label}.db","GENERATION_SECONDS":"0.2","WORKER_SLOTS":"4","SYNC_BASELINE":"1" if label=="before" else "0","PUBLIC_API_BASE":"/api"}
            server=api(env,label)
            worker=launch([sys.executable,"-m","app.worker"],env,f"evidence/{label}-worker.log")
            monitor=launch([sys.executable,"-m","app.monitor"],env,f"evidence/{label}-probe.log")
            time.sleep(1)
            subprocess.run([sys.executable,"-m","tests.load",label],env=env,check=True)
            if label=="after":
                snapshot("dashboard-normal")
                subprocess.run([sys.executable,"-m","tests.security"],env=env,check=True)
                snapshot("dashboard-security-alerts")
                stop(server)
                bad=env|{"PUBLIC_API_BASE":"http://localhost:8000/api"}
                started=time.monotonic()
                server=api(bad,"incident")
                headers={"Authorization":"Bearer "+token_for("admin")}
                for _ in range(60):
                    d=httpx.get("http://127.0.0.1:8000/api/ops",headers=headers,trust_env=False).json()
                    if d["alerts"][0]["firing"] and "same-origin" in d["probe"]: break
                    time.sleep(.25)
                else:raise RuntimeError("Incident alert did not fire")
                elapsed=time.monotonic()-started
                Path("evidence/incident-alert.json").write_text(json.dumps({"detected_in_seconds":round(elapsed,2),"probe":d["probe"],"alert":d["alerts"][0]},indent=2)+"\n")
                snapshot("dashboard-incident-alert")
            stop(server);stop(worker);stop(monitor)
finally:
    for p,f in procs:
        if p.poll() is None:stop(p)
        f.close()
