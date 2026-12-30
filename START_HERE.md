# Start here

The assignment asks you to demonstrate a small production-ready video-generation workflow, not actually generate AI video. The demo is synthetic, with 10 test credits per user.

## Before submitting
1. Read README.md and the architecture diagrams in docs/.
2. On Windows, install Docker Desktop, open the folder in VS Code and run `Copy-Item .env.example .env` in PowerShell.
3. Generate a private secret using `python -c "import secrets; print(secrets.token_hex(32))"`, edit .env, and replace the placeholder.
4. Run `docker compose up --build -d` and check `docker compose ps`.
5. Generate the user token with `docker compose exec api python -m app.auth alice`. Generate an admin token with `docker compose exec api python -m app.auth admin`. Paste them into http://localhost:8080 and http://localhost:8080/ops respectively.
6. Submit a generation, watch the state go from queued to running to succeeded, and verify that only one credit is deducted on success. Try retry and fail simulations. Save genuine screenshots (hide tokens).
7. Produce a real alert screenshot: edit PUBLIC_API_BASE in .env temporarily to http://localhost:8000/api and run `docker compose up -d --force-recreate api`. Wait for the "Broken generation journey" alert. Restore /api, recreate API, verify the alert clears. This is your own local demo only.
8. Run the unit tests, k6 test and security CI. Update the reports with your own results and note any checks you could not run. Review and complete the AI disclosure.

## Publish
Create a new empty GitHub public repository after reviewing the code and making sure no .env, local token file, database, private emails or real customer data is included.
```bash
git init
git add .
git commit -m "Build reliable video job demo with security controls"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPOSITORY.git
git push -u origin main
```
Wait for the GitHub Actions checks. Fix any real findings; do not mark them passed merely because the workflow exists. Submit the public repo URL and requested screenshots/reports using the separate assignment submission form. Do not submit credentials. 
