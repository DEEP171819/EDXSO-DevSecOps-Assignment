# Test report

## Initial AI-assisted baseline environment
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

Raw evidence: before.json, after.json, associated API/worker JSON logs. The HTTPX test was executed in this initial environment; the separate Windows Docker k6 run is documented below.

## Security and functional evidence
- Four queue unit tests passed (idempotency, credit conservation, failed retries, expired lease fencing, owner isolation and over-reservation).
- Authenticated owner read: HTTP 200. Other user: HTTP 404. Anonymous: HTTP 401. Normal user on admin metrics: HTTP 403. Unexpected input field: HTTP 422.
- Object baseline: a test-only unscoped SQL lookup returned a synthetic job. The scoped API denied a second user's access.
- Bounded read comparison: unguarded fixture accepted 35/35; actual secured endpoint accepted 29/35 and throttled 6/35 (one preceding read consumed a slot).
- Duplicate idempotency key returned the same job without creating a second reservation.
- The deliberately wrong frontend API base was detected by the live probe and corresponding alert within 0.76 seconds of restart in this run; interval is 5 seconds. This is under the requested five minutes. It is a local simulated deployment, not the real incident.
- Dashboard and alert visuals were rendered from measured live /api/ops JSON. The Chromium binary was unavailable; they are **not browser screenshots**. Actual browser screenshots were subsequently captured during the Windows Compose run; see the numbered evidence files.
- Local `pip check` showed no broken installed dependencies. This is not vulnerability scanning. CI includes pip-audit, Gitleaks and Trivy, but Docker and access to scanner databases were not available here. The later GitHub Actions results are recorded below.
- Local HTML source inspection: no committed token, secret, or remote provider URL; JS calls same-origin API only when configuration is valid. Browser-based network inspection is still pending. No actual customer data, real model or object storage exists.

## Reproduction
Run tests/run_evidence.py via `python -m tests.run_evidence` with Python dependencies, Pillow, and Playwright installed. Keep evidence files from your own run. See README for the actual k6 and Compose commands. Do not overwrite evidence with fabricated values.

### Real-duration smoke test
A separate run with the default 30-second simulated work duration accepted the job in 0.012 seconds and observed completion at 30.191 seconds. The initial account remained at 10 credits with 1 reserved; after success it showed 9 credits and 0 reserved. Evidence: smoke.json and smoke-api/worker.log. The separate queue and worker therefore worked with the requested real simulation duration as well as the accelerated load test.

## Windows Docker verification (30 December 2026)

The candidate ran the Docker Compose stack locally with the API healthy, worker, Nginx edge and probe running. The configured worker delay was 30 seconds with four slots. These measurements are separate from the accelerated Linux baseline.

### Functional checks

| Scenario | Observed result |
|---|---|
| Normal generation | Succeeded in one attempt |
| Retry once | Succeeded in two attempts; balance 7 to 6, reserved 0 afterward |
| Fail after retries | Failed after two attempts; balance remained 6, reserved 0 afterward |

Evidence: numbered screenshots 01–07 and [failed job verification](../evidence/15_failed_job_verification.txt).

### k6 concurrent request burst

| Metric | Windows Docker result |
|---|---:|
| Virtual users / iterations | 50 / 50 |
| Accepted checks | 50/50 (100%) |
| HTTP requests failed | 0/50 |
| Mean request latency | 785.43 ms |
| Median request latency | 771.92 ms |
| p95 request latency | 876.88 ms |
| Maximum request latency | 877.23 ms |
| Request throughput | 56.68 requests/sec |
| Request phase | approximately 0.9 s |

The 0.9 seconds is the request submission phase, not video generation time. The dashboard after queue drain showed 54 cumulative successful jobs, compared with 4 beforehand, no queued or running jobs, and one healthy worker. Its cumulative failure rate of 3.57% includes the two earlier intentional failures; the dashboard counts indicate 50 additional successful jobs. Do not compare this request latency directly to the accelerated Linux baseline: the runtime, edge and worker settings differ.

Evidence: [k6 output](../evidence/14_k6_load_test_results.txt), [queue drained](../evidence/12_k6_dashboard_queue_drained.webp).

### Incident and access control

- A deliberately incorrect frontend API base caused the broken generation journey alert to fire. Restoring the same-origin /api configuration returned the alert to OK. Exact detection latency was not measured for this Windows run; the earlier local probe measurement is reported separately.
- Owner: 200. Different authenticated user: 404. Missing authentication: 401. Non-admin accessing operations metrics: 403.
- In a bounded 35-request owner read test, 29 returned 200 and 6 returned 429.

Evidence: [incident](../evidence/10_incident_alert_firing.webp), [recovery](../evidence/11_incident_recovery.webp), [security output](../evidence/13_security_test_results.png).

## GitHub Actions verification

[Successful workflow run](https://github.com/DEEP171819/EDXSO-DevSecOps-Assignment/actions/runs/52715241669) at commit `15fc139b49a801a09c4b052aa3501c5beb9f8025` was inspected after the candidate uploaded the project.

- Four queue unit tests passed.
- pip-audit reported no known vulnerabilities in the audited Python dependencies.
- Gitleaks reported no leaks.
- Docker image build succeeded.
- Trivy's configured HIGH/CRITICAL gate passed with unfixed findings excluded. The nonblocking LOW/MEDIUM report contained 72 low and 92 medium finding entries across the reported targets; these are not unique CVE counts. This does not mean the image has no vulnerabilities.

This supersedes the initial workspace's pending CI checks. The local single-host design still lacks multi-host failover, database-native row-level security, a managed WAF/bot challenge and external paging. Browser network inspection has not been independently demonstrated. The video generation remains synthetic, and no production capacity or security guarantee is claimed.
