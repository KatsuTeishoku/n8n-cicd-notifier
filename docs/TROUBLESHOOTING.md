# Troubleshooting & FAQ — Project 10: n8n CI/CD Pipeline Notifier (v1.0.0)

## Common Issues & Fixes

### 1. Webhook returns HTTP 401 Unauthorized
- **Cause:** `X-Hub-Signature-256` (GitHub) or `X-Gitlab-Token` (GitLab) does not match `GITHUB_WEBHOOK_SECRET` / `GITLAB_WEBHOOK_TOKEN` stored in `cicd.notifier_config`, or the payload was modified in transit.
- **Fix:** Confirm your GitHub/GitLab webhook secret matches `.env`, then re-sync config into Postgres via `bash scripts/apply-config.sh` (Linux) or `.scriptswindowsimport-workflows.ps1` (Windows 11).

### 2. Webhook returns HTTP 404 Not Found after importing workflows
- **Cause:** n8n registers newly published production webhooks on startup or reload; if `n8n` was not restarted after CLI `publish:workflow`, routes may not be active yet.
- **Fix:** Run `docker restart n8n` (or `cicd-n8n` in standalone mode) and wait ~15 seconds for healthcheck `healthy`.

### 3. Port conflict on 3002, 8100, or 5680
- **Cause:** Another local service is bound to those loopback ports.
- **Fix:** Override `GRAFANA_HOST_PORT`, `MOCK_HOST_PORT`, or `STANDALONE_N8N_PORT` in `.env` and run `docker compose up -d`.

### 4. Grafana shows "No data" or datasource error
- **Cause:** `grafana_ro` password out of sync or database has no runs yet.
- **Fix:** Run `bash scripts/apply-schema.sh` (Linux) or trigger sample events via `.scriptswindowssend-sample-events.ps1`. Note that `grafana_ro` is intentionally blocked from reading `cicd.notifier_config`.

### 5. Outbox items stuck in `pending` during Slack or GitHub outage
- **Cause:** Target endpoint is returning HTTP 5xx or timing out.
- **Behavior:** This is expected! `CI - 04 Outbox Retry Watchdog` retries automatically every 15 seconds with exponential backoff (2 s to 60 s, up to 40 tries). Inspect pending items with:
  `docker exec cicd-postgres psql -U cicdadmin -d cicdnotifier -c "SELECT id,target,action,status,tries,last_error FROM cicd.notification_outbox ORDER BY id DESC LIMIT 10;"`

### 6. Windows 11 PowerShell execution policy blocks `.ps1` scripts
- **Fix:** Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` in PowerShell 7 (`pwsh`).

## Frequently Asked Questions (FAQ)

- **Q: Does Project 10 require Project 1?**
  **A:** No. By default it attaches to Project 1's `n8n` container (`https://localhost:8443`), but passing `-Standalone` (Windows) or `docker compose --profile standalone up -d` launches a self-contained `cicd-n8n` container on `http://localhost:5680`.
- **Q: How do I switch from local mock mode to real Slack, GitHub, and GitLab?**
  **A:** Edit `.env`: set `NOTIFIER_MODE=real`, fill in `SLACK_WEBHOOK_URL`, `GITHUB_TOKEN` (repo/issues scope), and/or `GITLAB_TOKEN` (api scope), then run `scripts/apply-config.sh` (or `import-workflows.ps1`). No workflow JSON edits are required.
- **Q: How do GitHub.com or GitLab.com reach my local Windows 11 machine?**
  **A:** Expose n8n's webhook URL over HTTPS using Cloudflare Tunnel (`cloudflared`), Tailscale Funnel, or ngrok, and paste `https://<your-tunnel>/webhook/cicd-github` or `/webhook/cicd-gitlab` into your repository's Webhook settings.
- **Q: Why does a repeat failure not open a second GitHub/GitLab issue?**
  **A:** Failures are fingerprinted by `sha256(provider | repo | branch | workflow_name)`. The first failure opens one issue; subsequent failures append comments to that same issue; the next green build on that branch/workflow comments and auto-closes it.
