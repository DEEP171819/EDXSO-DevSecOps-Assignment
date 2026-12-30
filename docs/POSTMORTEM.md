# Incident postmortem
**Fictional incident from EDXSO's assignment | Author: Deepak Singh (draft for review)**

## Summary and impact
A manually deployed frontend pointed at localhost instead of the production API. Sign-ups continued but video generation failed, and credits were deducted. The old version was restored at 14:10 IST. The reported impact is 312 failed generations, with refunds still outstanding at rollback. We do not know whether there were 312 distinct users or the monetary value. The incident record does not establish whether credits were charged by another reachable endpoint, so confirm the debit path from server and ledger records rather than assuming.
 
## Timeline (IST)
| Time | Event |
|---|---|
| 10:05 | Frontend manually deployed. |
| 10:20 | Generation failures and credit deductions begin. |
| 12:40 | First customer complaint via WhatsApp. |
| 13:30 | Developer locates incorrect localhost API URL. |
| 14:10 | Previous frontend restored manually; refunds pending. |

The gap between first failure and first complaint was 2h 20m. The failure interval from 10:20 to rollback was 3h 50m.

## Root cause and contributing factors
The immediate cause was an invalid production frontend API base. A user's browser resolves localhost to their own computer. The deployment process did not prevent a development endpoint from reaching production. A lack of end-to-end synthetic checks and credit reconciliation allowed the fault to persist. This is a system/process failure, not an individual failure. The scenario does not establish exact transaction or timeout mechanics; investigate these during reconciliation.

## Corrective actions
| Priority | Owner (role) | Action and acceptance test |
|---|---|---|
| P0 | Release engineer | Validate environment config at build and smoke test same-origin generation route before promotion. Reject localhost. |
| P0 | Backend engineer | Reserve credit at enqueue, debit exactly once after success, release on terminal failure. Test duplicate requests and expired leases. |
| P0 | Operations | Run synthetic frontend/API check every 5 seconds; alert within 5 minutes. For production deliver alerts to on-call channel. |
| P0 | Finance/support | Identify affected transactions and reconcile idempotently. Confirm balance ledger and notify affected users. |
| P1 | Platform engineer | Version image builds, stage rollout, automate rollback on failed smoke checks, document migrations. |
| P1 | Security engineer | Add dependency, secret and image checks to release gate; test authorizations. |
| P1 | Product engineer | Add user-facing status, retries without duplicate charges, and incident communication. |

## Recovery and refund
Freeze further debits for the affected generation path until health is confirmed. Preserve deployment records, API logs, job IDs and ledger entries. Query failed or missing-completion jobs in the incident window, join debit/reservation entries by job ID and user, then distinguish successful, duplicated, failed and ambiguous transactions. Keep the count of 312 as a reconciliation target, not a list of assumed users. 
For each confirmed failed debit, create a reversal entry referencing the original transaction with a unique refund key (for example refund:<original_debit_id>). Use one database transaction to insert the refund and increase balance; skip a duplicate key and manually review ambiguous transactions. For reservations only, release rather than refund. Run a dry-run summary, obtain authorized approval, execute in batches and compare pre/post balances. Check that total confirmed reversals equal total affected debits; preserve audit records. Contact affected users via approved channels and provide a support reference.
 
## Validation and remaining limitations
The local demo intentionally detects the invalid API configuration before a user pays. The monitor checks the frontend metadata and API reachability, rather than only server-side 5xx errors (a browser calling the wrong host may never reach our API). The worker claims jobs in a durable transaction with a lease; stale workers cannot finish the same job twice. Terminal failure releases a reservation. The system does not model a separate payment processor or append-only real-money ledger. Production refund handling would need a real ledger, approvals, backup and reconciliation tooling. 
