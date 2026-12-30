# AI assistance disclosure

I used ChatGPT to interpret the assignment, propose the architecture, draft the FastAPI application, worker, infrastructure configuration, monitoring, tests, diagrams and documentation, and execute the initial local-process tests.

I subsequently ran the Docker Compose deployment on my Windows laptop and tested normal generation, retry, terminal failure, credit handling, monitoring incident and recovery, and the 50-user k6 burst. I also ran bounded HTTP authorization and rate-limit checks. My terminal output and browser screenshots are included in the evidence folder. GitHub Actions completed a successful workflow run, whose logs ChatGPT helped inspect.

No real customer data, AI service credentials or paid generation APIs were used. The generation is simulated. AI assistance is not a substitute for my own understanding of the implementation.

## Verification checklist

- [x] Run the Docker deployment and exercise success, retry and failure.
- [x] Run k6, check the drained queue and capture browser monitoring/incident screenshots.
- [x] Verify owner isolation, authentication, admin access and rate limiting on the local demo.
- [x] Record the successful CI run and remaining scan findings.
- [ ] Personally review the source and explain queue transactions, idempotency, leases and credit accounting in my own words.
- [ ] Review the postmortem and remaining limitations before submission.
