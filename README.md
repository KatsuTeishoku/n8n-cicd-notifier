# Project 10: n8n CI/CD Pipeline Notifier (`v1.0.0`)

**Author:** Jhaycee Anthony P. Acain  
**Stack:** n8n · PostgreSQL 16 (`pgcrypto`) · Grafana OSS 13 · Python 3.12 Mock Hub · Docker Compose · PowerShell 7 (Windows 11)  
**Cost:** **₱0 / $0 per month** (100% free & self-hosted)

Automated CI/CD build notification and failure-issue lifecycle engine for **GitHub Actions** and **GitLab CI**. Receives cryptographically verified webhooks, deduplicates retries and repeat failures in PostgreSQL, posts formatted alerts to **Slack**, automatically opens/updates/auto-closes **GitHub & GitLab issues**, and visualizes pipeline health in a 12-panel monochrome **Grafana** dashboard.

![n8n CI/CD Workflow Diagram](docs/diagrams/n8n-cicd-workflow.png)

## Verified Headline Results (Live on Box)
- **Webhook Capture Rate:** **120 / 120 (100.0%)** across mixed GitHub Actions (60) + GitLab CI (60) load at **28.02 events/sec** (4 concurrent workers)
- **Latency:** Webhook HTTP **p50 137.97 ms / p95 179.84 ms** · PostgreSQL atomic write **p50 0.52 ms / p95 0.88 ms**
- **Signature Verification:** **6 / 6 PASS** — valid GitHub `X-Hub-Signature-256` (HMAC-SHA256) and GitLab `X-Gitlab-Token` return HTTP 200; tampered/missing credentials return HTTP 401
- **Idempotency:** **5 / 5 replays** marked `duplicate: true` with **0 extra DB rows** and **0 duplicate sends**
- **Issue Deduplication & Auto-Close:**
  - Burst test (11 repeat failures + 1 recovery): **1 issue opened, 11 comments, auto-closed on green** (**90.9% issue noise reduction**)
  - Mixed 120-event load (48 failures across 6 repos × 2 bursts): **exact 12 issues opened & auto-closed (75.0% reduction)**, **exact 120 Slack sends**, **0 duplicates** (enforced via `FOR UPDATE SKIP LOCKED`)
- **HTTP 503 Outage Recovery:** Simulated Slack + GitHub 503 outage queued 2 outbox items and recovered automatically via the 15 s watchdog in **13.91 s** with **0 duplicate sends**
- **Verification & Security:** `verify.sh` **15/15 PASS**, Windows `verify.ps1` **11/11 PASS**, `PSScriptAnalyzer` **0 findings**, Security Checklist **12/12 PASS**, Secret Scans **0 hits**
- **Memory Footprint:** **182.37 MiB** for Project 10 stack (`cicd-postgres` 29.23 MiB, `cicd-mock-hub` 30.74 MiB, `cicd-grafana` 122.4 MiB) + shared `n8n` 388.9 MiB

## Prerequisites
- **Windows 11 (64-bit)** with **Docker Desktop** (WSL 2 backend) and **PowerShell 7+** (`pwsh`), OR Linux with Docker Engine + Compose v2 + Python 3.12
- **Git** (for cloning and version control)
- **Hardware:** 2 GB free RAM, 2 GB free disk space
- **Loopback Ports:** `127.0.0.1:3002` (Grafana), `127.0.0.1:8100` (Mock Hub), `127.0.0.1:5680` (optional standalone n8n), or Project 1 `https://localhost:8443`
- **Optional (Real Mode):** Slack Incoming Webhook URL, GitHub PAT (`repo`/`issues`), GitLab PAT (`api`), and an HTTPS tunnel (Cloudflare Tunnel / Tailscale Funnel) for public webhooks

## Quick Start on Windows 11 (PowerShell 7)

### Option A — Attach to Existing Project 1 n8n (Default)
```powershell
.\scripts\windows\setup.ps1
.\scripts\windows\start.ps1
.\scripts\windows\import-workflows.ps1
.\scripts\windows\verify.ps1
.\scripts\windows\open-dashboard.ps1
```

### Option B — Completely Standalone (No Project 1 Needed)
```powershell
.\scripts\windows\setup.ps1 -Standalone
.\scripts\windows\start.ps1 -Standalone
.\scripts\windows\import-workflows.ps1
.\scripts\windows\verify.ps1
.\scripts\windows\open-dashboard.ps1
```

## Quick Start on Linux
```bash
bash scripts/generate-env.sh
docker compose up -d --wait
bash scripts/import-workflows.sh
bash scripts/verify.sh
```

## Portfolio Demo & Documentation
- **Formal PDF Documentation:** [`docs/n8n-CICD-Notifier-Documentation.pdf`](docs/n8n-CICD-Notifier-Documentation.pdf)
- **Troubleshooting & FAQ:** [`docs/TROUBLESHOOTING.md`](docs/TROUBLESHOOTING.md)
- **Demo Video & GIF:** [`demo/demo.mp4`](demo/demo.mp4) · [`demo/demo.gif`](demo/demo.gif)
- **Diagrams:** `docs/diagrams/n8n-cicd-workflow.png`, `system-architecture.png`, `windows11-architecture.png`

## License
MIT License — see [`LICENSE`](LICENSE).
