# Video Studio: DevSecOps assignment

A small fictional video generation service for EDXSO Assignment 1. It queues jobs and simulates video generation without paid APIs. It demonstrates reliability, safe credit handling, secure object access, monitoring, and security checks.

## How it works
1. User submits a video brief with an idempotency key. The API authenticates the user and stores a queued job and a one-credit reservation in the same transaction.
2. The API immediately returns a job ID. A separate worker atomically claims queued jobs using a time-limited lease, then sleeps for 30 seconds by default.
3. The browser polls the job status. On success, the worker commits the result and deducts the reserved credit in one transaction. A failed job retries once; terminal failure releases the reservation. Expired leases are reclaimed; stale workers cannot commit.
4. A synthetic monitor checks the frontend API configuration and health endpoint every five seconds. The dashboard is accessible using an operator token and shows metrics and alerts.

![Architecture](docs/architecture.png)

## Quick start (Docker Desktop)
Use Docker Compose v2. Copy .env.example to .env and replace the TOKEN_SECRET placeholder:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
docker compose up --build -d
docker compose ps
docker compose exec api python -m app.auth alice
docker compose exec api python -m app.auth admin
```

Open http://localhost:8080 (user token) and http://localhost:8080/ops (admin token). Submit a synthetic prompt. Select retry or fail to exercise other states. Do not upload real data. For a second user generate bob's token. Use the same key for duplicate API requests and a new key for a new job.

### Local execution without Docker
From the project directory, install requirements-test.txt in a Python 3.12 virtual environment. Set the same DB_PATH in each terminal (default data/studio.db) and a random TOKEN_SECRET in the API terminal. Start three separate processes:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
python -m app.worker
python -m app.monitor
```

Use http://127.0.0.1:8000. For Windows PowerShell set variables with `$env:TOKEN_SECRET = "your-generated-value"`; use the same value when running `python -m app.auth alice`. Do not commit or share the secret. The API and worker are separate processes; the queue is database-backed rather than Redis. No Docker runtime or Redis was available in this workspace. If a package version is unavailable in your Python environment, resolve compatible versions and rerun all tests.

## Test / evidence
```bash
python -m unittest discover -s tests -p 'test_*.py' -v
```

For a repeatable local 50-user burst plus security and incident evidence run `python -m tests.run_evidence` in a clean environment (port 8000 must be free). Install requirements-evidence.txt first. This script uses temporary databases, generates synthetic tokens, accelerates the worker to 0.2 seconds for the comparison, and records JSON, logs and dashboard evidence. It needs Pillow and Playwright; if Chromium is unavailable it renders a visual snapshot from the actual metrics JSON instead. Included evidence is from the local process implementation, not Docker, and is not an internet benchmark.

To run the supplied k6 script, generate tokens from your actual local secret (50 synthetic users), not a committed token file. In a shell with TOKEN_SECRET set:
```bash
python -c "from app.auth import token_for; import json; open('tests/tokens.local.json','w').write(json.dumps([token_for('load%02d'%i) for i in range(50)]))"
k6 run tests/load.k6.js
```
Run only against your own demo. Wait for queue drain and delete the token file when done. The bundled k6 script was not run here; the HTTPX harness was used to measure a true 50-concurrent-user burst.

## Assignment coverage
| Task | Main files / evidence |
|---|---|
| 1: queue/credits | app/db.py, worker.py, main.py; unit-tests.txt |
| 2: infrastructure | compose.yaml, Dockerfile, infra/nginx.conf, docs/RUNBOOK.md |
| 3: monitoring | app/monitor.py, app/ops.html, evidence/dashboard-*.json and PNG |
| 4: load test | tests/load.py, tests/load.k6.js, docs/TEST_REPORT.md, evidence/before.json and after.json |
| 5: postmortem | docs/POSTMORTEM.md and PDF |
| 6: security/IP | docs/SECURITY.md, docs/security.png, tests/security.py, evidence/security.json |
| 7: CI security | .github/workflows/checks.yml, docs/RUNBOOK.md and SECURITY.md |

The use of a SQLite WAL durable queue avoids a dedicated message broker and keeps the demo compact. It supports a separate worker and atomic reservations, but sacrifices multi-host reliability and database-native RLS. The Nginx edge configuration and external CI scanners are supplied, not tested in this workspace. Alert displays are real, but no external paging integration exists. 
Read docs/AI_DISCLOSURE.md, independently verify work before submitting, and retain the limitations. Do not submit screenshots containing tokens. Publish the reviewed source to a public GitHub repository only after removing local secret/data files.
