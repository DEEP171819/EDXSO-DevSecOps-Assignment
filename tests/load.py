import asyncio
import json
import os
import statistics
import sys
import time
import uuid
from pathlib import Path
import httpx
from app.auth import token_for

BASE = os.getenv("TEST_URL","http://127.0.0.1:8000")

async def main(label):
    async with httpx.AsyncClient(base_url=BASE,timeout=65,trust_env=False,limits=httpx.Limits(max_connections=60,max_keepalive_connections=50)) as client:
        async def request(i):
            headers={"Authorization":"Bearer "+token_for(f"load{i:02}"),"Idempotency-Key":uuid.uuid4().hex}
            start=time.perf_counter()
            response=await client.post("/api/generate",headers=headers,json={"prompt":"synthetic catalog video"})
            return response.status_code,(time.perf_counter()-start)*1000,response.json().get("job_id")
        start=time.perf_counter()
        tasks=[asyncio.create_task(request(i)) for i in range(50)]
        admin={"Authorization":"Bearer "+token_for("admin")}
        peak=0
        while not all(t.done() for t in tasks):
            try:
                metric=(await client.get("/api/ops",headers=admin)).json()
                peak=max(peak,metric["queue_length"])
            except (KeyError,httpx.HTTPError):
                pass
            await asyncio.sleep(.05)
        results=await asyncio.gather(*tasks)
        elapsed=time.perf_counter()-start
        latencies=sorted(r[1] for r in results)
        metric=(await client.get("/api/ops",headers=admin)).json()
        peak=max(peak,metric["queue_length"])
        queue_after=metric["queue_length"]
        accepted=sum(r[0]==202 for r in results)
        until=time.monotonic()+65
        while time.monotonic()<until and metric["queue_length"]+metric["running"]>0:
            await asyncio.sleep(.2)
            metric=(await client.get("/api/ops",headers=admin)).json()
        report={"label":label,"users":50,"accepted":accepted,"failed_requests":50-accepted,
            "request_phase_s":round(elapsed,3),"throughput_requests_per_s":round(50/elapsed,2),
            "mean_ms":round(statistics.mean(latencies),2),"p95_ms":round(latencies[47],2),
            "max_ms":round(max(latencies),2),"peak_observed_queue":peak,"queue_after_requests":queue_after,
            "drain_total_s":round(time.perf_counter()-start,3),"succeeded":metric["succeeded"],
            "failed_jobs":metric["failed"],"remaining":metric["running"]+metric["queue_length"]}
        print(json.dumps(report,indent=2))
        Path("evidence",label+".json").write_text(json.dumps(report,indent=2)+"\n")

if __name__=="__main__":
    asyncio.run(main(sys.argv[1]))
