# Operations runbook

## Setup and deployment
1. Copy .env.example to .env. Generate a random TOKEN_SECRET locally (32+ characters). Keep it private. The demo uses signed synthetic user tokens, not a real sign-up/login system.
2. Run `docker compose up --build -d`. Check `docker compose ps` and `docker compose logs -f api worker probe`. Only the edge is bound to loopback on port 8080. 
3. Generate a demo token: `docker compose exec api python -m app.auth alice`. For the operator use admin instead of alice. Paste into the respective UI; do not share tokens in screenshots or GitHub.
4. Open http://localhost:8080 and http://localhost:8080/ops. Run one successful job (default 30 seconds), a failed job (two attempts) and a retry job. Watch credits and job status.
5. Deploy only after CI, health check and synthetic journey checks pass. To deploy versioned builds, set STUDIO_TAG to the Git commit, build/save the image and use the same tag for api/worker/probe. Keep a known-good release tag. Do not expose this HTTP-only demo publicly.

## Rollback
Stop writes if the UI fails and preserve logs. Set PUBLIC_API_BASE=/api and restore the previous known-good config and image tag; restart services without deleting the data volume. Run a generation smoke test and verify credits. No irreversible migrations are implemented in this demo; for future migrations use tested backups and compatible schema changes. Never use docker compose down -v during recovery. 

## Incident response
- Triage: inspect alerts, recent deployment, request IDs, job IDs, status and queue age. A failed synthetic probe can indicate wrong frontend configuration even if API errors stay low.
- Contain: stop promotion, disable affected generation, limit suspicious traffic, revoke/rotate secrets or tokens if exposed. Keep legitimate users informed.
- Preserve: retain timestamped logs, security events and snapshots of the SQLite database via a consistent SQLite backup; restrict access. Do not copy real user secrets.
- Remediate: fix configuration or authorization, deploy via tested release, replay safe jobs with the same key, reconcile failed or expired jobs. The worker retries expired leases on its next claim and releases credits after the second failed attempt.
- Recover: confirm synthetic probe healthy, queue draining, successful job debits once and no duplicate refunds. Review ledger and notify affected users.
- Communicate: name incident lead, status, affected functions, next update and postmortem. Do not speculate about unconfirmed impact.

## Alert response
| Alert | Action |
|---|---|
| Broken generation journey | Check frontend /api base and probe logs; rollback. |
| Worker missing | Check worker process and database lock; restart with persisted volume. |
| API server errors | Inspect request ID logs and recent deploys; investigate exceptions. |
| Queue backlog | Check capacity/latency; tune slots, avoid overloading DB. |
| Repeated access denials | Review request events, investigate abnormal access and token exposure. |
| Rate limit triggered | Review edge and application throttle; avoid unnecessarily blocking legitimate users. |

Alerts appear in dashboard; external paging integration is not configured. Poll it during the demo. In production send the same signals to an authenticated on-call channel; stale metrics should itself alert.

## Known limitations
SQLite is a durable queue and account store in a single shared host volume. It is not suitable for multi-host high availability. The container OS identities share the DB file, so they do not provide database-role isolation. Use PostgreSQL RLS with least-privilege service roles and a dedicated Redis queue for multi-host growth. Rate limits are in-memory per process, and the Nginx edge config is untested here; deploy distributed limits and managed WAF/bot controls for real traffic. TLS and identity-provider sessions are omitted for local testing. Token expiry/revocation and per-job result storage are future work. No external services, paid APIs, or real data are used.
