# AI assistance disclosure

ChatGPT assisted with interpreting the assignment, proposing a single-host queue architecture, drafting the FastAPI application, worker, proxy, monitoring, tests, diagrams and documentation, and executing local test scripts. Its output was checked against the supplied assignment and actual process output. I must review the source, reproduce the important tests on my machine, and record only what I independently verify before submitting. I will not claim that I independently wrote or tested code that I have not reviewed. No AI service credentials, customer data or paid generation were used.

Candidate independent verification (complete before submitting):
- [ ] Explain the queue transaction, idempotency key, lease and credit accounting in my own words.
- [ ] Run the Docker Compose deployment and one 30-second job, retry and failed job.
- [ ] Run CI scans, k6 burst test and capture browser dashboard/alert screenshots.
- [ ] Review the postmortem actions and findings; update any remaining limitations based on measurements.
