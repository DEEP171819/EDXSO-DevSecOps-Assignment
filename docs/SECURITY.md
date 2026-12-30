# Application security assessment

Scope: the synthetic local demo only. No third-party systems were tested. The user interface and JavaScript are public to anonymous visitors; authorization is enforced server-side. Browser agents can read public assets and their own JSON, and can automate permitted operations within limits. They cannot retrieve another user's job through the API or obtain operator metrics without the appropriate signed identity.

| Asset/surface | Threat | Control | Evidence / limitation |
|---|---|---|---|
| / and /ops | Public frontend inspection | No secret or proprietary generation workflow in HTML/JS; no private storage | Source inspected; runtime browser network inspector unavailable here |
| /api/generate | Unauthorized requests, malformed body, duplicate billing | Bearer token, schema, size limits, idempotency, credit reservation | Unit tests and HTTP invalid/duplicate tests |
| /api/jobs/{id} | Cross-user object access | Parameterized query scoped by owner; 404 even if other user's ID exists | security.json |
| /api/account | Other user's balance | Owner derived from bearer token, no owner query parameter | Unit credit tests |
| /api/ops | Private operational information | Admin token role; anonymous shell only | HTTP 403 to normal user |
| Data volume | Direct DB access, tampering | Private volume, mode 0600, non-root container; constraints and transactions | SQLite file; no DB-native RLS, shared service UID |
| Edge | Bulk extraction, request abuse | Nginx IP/body/method rules plus per-user API throttling | Bounded local read test returned 429; edge config not executed |
| Worker / business logic | Client extraction or stale double debit | Logic server-side, durable job leases and atomic finish | Expired lease test |
| CI / repo | Dependency flaws, leaked keys, vulnerable images | pip-audit, Gitleaks, Trivy release gates | Workflow configured; external scans not executed |

## Findings register
| ID | Severity | Asset | Business impact | Recommended/implemented fix | Owner | Retest |
|---|---|---|---|---|---|---|
| F1 | High | Job API | Another user could read private data if a lookup omits owner | Filter by owner and job ID; return scoped fields | Backend | Passed: unsafe fixture returned record; HTTP bob 404, alice 200 |
| F2 | Medium | Read APIs | Automated bulk access could exhaust resources | Limit reads per signed identity; IP throttle at edge | API/Platform | Passed: bounded 35-request after-test; compare test-only unguarded fixture |
| F3 | High | Release/config | Same-origin API misconfiguration causes failed user journey | Validate relative base, synthetic probe and rollback | Platform | Failed probe alert verified locally |
| F4 | Medium | Database | Shared service file access means compromised worker can read all local rows | Restrict OS access; migrate to least-privilege Postgres roles/RLS | Platform | Partially mitigated; RLS not available in SQLite |
| F5 | Medium | Auth/edge | Long-lived bearer token theft and distributed scraping | Use real login, short-lived tokens, TLS, distributed quotas and managed challenge/WAF | Security | Open, local-only demo |
| F6 | Medium | CI | Unknown third-party dependency/image vulnerabilities | Run configured scans in GitHub, triage and block critical/high according to gate | DevSecOps | Pending external CI |

Before fixtures are deliberately isolated test-only examples. They are not a previously deployed vulnerable application, and no third-party traffic was generated. The rate limit test sends a small bounded number of requests to local synthetic data only; it does not attempt bypass or denial of service.

## IP protection and edge controls
The frontend can reveal any code shipped to the browser; obfuscation is not an access-control mechanism. Sensitive prompts, model credentials and generation logic belong on the server. The demo returns a generic result and does not ship secrets, paid API keys, proprietary prompts or model internals. Auth is required to read jobs; object-level checks apply even when a caller knows the ID. No file/object storage is implemented, so there is no public bucket to test.

Nginx enforces basic request controls, not a full signature WAF or bot challenge. A real edge could use managed WAF rules, scoped rate limits and challenge suspicious clients. These controls reduce automated extraction but do not stop all bots or authorized users from copying content they can legitimately view. A production product would combine per-user quotas, data minimization, logging and authorization; review false positives and privacy.

## Release gates
CI fails on runtime dependency advisories, secret findings, fixed HIGH/CRITICAL image vulnerabilities, failing unit tests and failed image build. The second Trivy step reports lower severity as warnings. Unfixed vulnerabilities still need explicit review and compensating controls. Never mark a scan as passed unless its actual output is available. CI configuration and scans require Docker and network access. 
