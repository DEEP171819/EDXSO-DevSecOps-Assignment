# Test report

## Environment
Local workspace, Linux 6.18.64 x86_64, glibc 2.41, SQLite 3.55.0, Python 3.12.16, FastAPI 0.141.1, Uvicorn 0.52.1, HTTPX 0.28.1, SQLite WAL. One API process, one separate worker process (four concurrent slots) and a separate monitor. Fresh database per run, 50 synthetic identities, all requests sent concurrently on loopback. No external services or real data. For the load comparison the simulated generation delay was 0.2 seconds instead of 30 seconds to allow the queue to drain quickly.

The baseline uses the same queue, data store and worker but keeps the HTTP request open until the job finishes. The improved implementation returns 202 immediately. It measures the wait bottleneck, not actual AI model performance or a production capacity limit.

| Metric | Before (synchronous wait) | After (async return) |
|---|---:|---:|
| Users / requests | 50 | 50 |
| Accepted | 50 | 50 |
| Failed HTTP requests | 0 | 0 |
| Mean response (ms) | 1952.40 | 288.99 |
| p95 response (ms) | 3279.14 | 319.48 |
| Maximum response (ms) | 3509.64 | 324.29 |
| Throughput (requests/sec) | 14.10 | 124.20 |
| Peak sampled queued jobs | 46 | 46 |
| Queued at end of requests | 0 | 46 |
| Total time to finish (sec) | 3.559 | 3.627 |
| Jobs succeeded | 50 | 50 |
| Jobs failed / remaining | 0 / 0 | 0 / 0 |

The p95 response was about 90% lower, while total drain time did not improve: worker capacity is the underlying bottleneck and the improvement decouples request latency from generation latency. Nothing crashed in this controlled local run; the synchronous wait was the first observed constraint. The queue peaked at 46 sampled pending jobs with four worker slots. A real 30-second generator would drain far more slowly, and the edge proxy may have its own limits.

Raw evidence: before.json, after.json, associated API/worker JSON logs. The HTTPX test was executed; the included k6 script was not executed here because k6 is not installed.

## Security and functional evidence
- Four queue unit tests passed (idempotency, credit conservation, failed retries, expired lease fencing, owner isolation and over-reservation).
- Authenticated owner read: HTTP 200. Other user: HTTP 404. Anonymous: HTTP 401. Normal user on admin metrics: HTTP 403. Unexpected input field: HTTP 422.
- Object baseline: a test-only unscoped SQL lookup returned a synthetic job. The scoped API denied a second user's access.
- Bounded read comparison: unguarded fixture accepted 35/35; actual secured endpoint accepted 29/35 and throttled 6/35 (one preceding read consumed a slot).
- Duplicate idempotency key returned the same job without creating a second reservation.
- The deliberately wrong frontend API base was detected by the live probe and corresponding alert within 0.76 seconds of restart in this run; interval is 5 seconds. This is under the requested five minutes. It is a local simulated deployment, not the real incident.
- Dashboard and alert visuals were rendered from measured live /api/ops JSON. The Chromium binary was unavailable; they are **not browser screenshots**. Capture actual browser screenshots after running the Compose stack on your machine.
- Local `pip check` showed no broken installed dependencies. This is not vulnerability scanning. CI includes pip-audit, Gitleaks and Trivy, but Docker and access to scanner databases were not available here. Inspect GitHub Actions logs independently.
- Local HTML source inspection: no committed token, secret, or remote provider URL; JS calls same-origin API only when configuration is valid. Browser-based network inspection is still pending. No actual customer data, real model or object storage exists.

## Reproduction
Run tests/run_evidence.py via `python -m tests.run_evidence` with Python dependencies, Pillow, and Playwright installed. Keep evidence files from your own run. See README for the actual k6 and Compose commands. Do not overwrite evidence with fabricated values.

### Real-duration smoke test
A separate run with the default 30-second simulated work duration accepted the job in 0.012 seconds and observed completion at 30.191 seconds. The initial account remained at 10 credits with 1 reserved; after success it showed 9 credits and 0 reserved. Evidence: smoke.json and smoke-api/worker.log. The separate queue and worker therefore worked with the requested real simulation duration as well as the accelerated load test.
