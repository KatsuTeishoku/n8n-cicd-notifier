# Deck Brief Data — Project 10: n8n CI/CD Pipeline Notifier (v1.0.0)

Every figure below is sourced directly from verified evidence files in `test-evidence/`.

## Metadata
- **Project:** Project 10 — n8n CI/CD Pipeline Notifier
- **Version:** `1.0.0` (`VERSION`)
- **Author:** Jhaycee Anthony P. Acain
- **Date:** 2026-12-21 (Asia/Manila / PHT)
- **Cost:** ₱0 / $0 per month (100% free, open-source self-hosted stack)
- **Modes:** Attach to Project 1 n8n (`https://localhost:8443`) OR Standalone (`--profile standalone`, `http://localhost:5680`)

## Verified Quantitative Metrics
| Metric | Verified Value | Source File & Key |
|---|---|---|
| Mixed Load Capture Rate | 120 / 120 (100.0%) — 60 GitHub + 60 GitLab | `test-evidence/benchmark-results.json` -> `load_test.db_rows_captured`, `capture_rate_pct` |
| Throughput (4 workers) | 28.02 events/sec (4.28 s elapsed) | `test-evidence/benchmark-results.json` -> `load_test.throughput_events_per_sec` |
| Webhook HTTP Latency | p50 137.97 ms · p95 179.84 ms · mean 141.78 ms | `test-evidence/benchmark-results.json` -> `load_test.http_latency_ms` |
| Postgres Atomic Write Latency | p50 0.52 ms · p95 0.88 ms · mean 0.59 ms | `test-evidence/benchmark-results.json` -> `load_test.db_write_ms` |
| Signature & Token Verification | 6 / 6 PASS (valid=200; tampered/wrong/missing=401) | `test-evidence/benchmark-results.json` -> `signature_tests` |
| Webhook Idempotency | 5 / 5 replays marked duplicate, 0 extra DB rows | `test-evidence/benchmark-results.json` -> `idempotency_test` |
| Burst Issue Lifecycle & Dedupe | 11 failures -> 1 issue (90.9% reduction), 11 comments, auto-closed on green | `test-evidence/benchmark-results.json` -> `issue_lifecycle_test` |
| Mixed Load Issue Dedupe | 48 failures -> 12 issues (75.0% reduction), 120 Slack sends, 0 duplicates | `test-evidence/benchmark-results.json` -> `load_test.mock_hub_stats` |
| HTTP 503 Outage Recovery | 2 queued during 503 -> recovered via 15 s watchdog in 13.91 s, 0 duplicates | `test-evidence/benchmark-results.json` -> `outage_recovery_test` |
| Linux Verification Suite | 15 / 15 PASS | `test-evidence/verify-linux.txt` |
| Windows 11 pwsh Verification | 11 / 11 PASS | `test-evidence/verify-pwsh.txt` |
| PSScriptAnalyzer Lint | 0 findings across 8 `.ps1` scripts | `test-evidence/psscriptanalyzer.txt` |
| Security Checklist | 12 / 12 PASS | `test-evidence/security-checklist.json` |
| Secret Scans (Repo + Zip) | 0 hits | `test-evidence/secret-scan-repo.txt`, `secret-scan-zip.txt` |

## Container Resource Footprint (`test-evidence/docker-stats.txt`)
- `cicd-postgres` (Postgres 16 Alpine): **29.23 MiB** / 512 MiB cap (5.71%)
- `cicd-mock-hub` (Python 3.12 Slim, read-only rootfs): **30.74 MiB** / 128 MiB cap (24.01%)
- `cicd-grafana` (Grafana OSS 13.0.2): **122.4 MiB** / 384 MiB cap (31.87%)
- **Project 10 Stack Subtotal:** **182.37 MiB**
- Shared `n8n` (Project 1, v3.5.6): **388.9 MiB**

## 4 Real Defects Found & Fixed During Live Testing
1. **Sub-workflow publish order:** Publishing `CI - 01`/`CI - 02` before `CI - 03` failed -> fixed with two-pass import & sub-workflow-first publish order.
2. **`psql` variable in `DO $$ ... $$`:** `02-grafana-role.sh` failed on `:'grafana_pw'` -> fixed via `set_config` + `EXECUTE format(..., %L)`.
3. **`fetch is not defined` in n8n JsTaskRunner:** Sandboxed VM lacks global `fetch` -> migrated to `this.helpers.httpRequest(...)` with `json: false` for raw signed bodies.
4. **Concurrent outbox duplicate sends:** Plain `SELECT` caused 324 Slack sends / 38 issues under 4 workers -> fixed via `'processing'` lease + `FOR UPDATE SKIP LOCKED` -> exact 120 Slack sends & 12 issues (0 duplicates).

## Honest Limitations (Not Tested Live)
- Physical Windows 11 desktop with Docker Desktop GUI (PowerShell 7 scripts verified live via `pwsh` on Linux + 0 `PSScriptAnalyzer` findings).
- Real cloud Slack Incoming Webhooks, live GitHub.com Issues API, and live GitLab.com Issues API (verified against local `cicd-mock-hub` stand-in; real-mode API request formatting implemented and configurable via `NOTIFIER_MODE=real`).
- Public internet webhook ingress (Cloudflare Tunnel / Tailscale Funnel required when receiving webhooks from GitHub.com/GitLab.com to a home PC).

## Diagram & Screenshot Paths
- `docs/diagrams/n8n-cicd-workflow.png` (2400×1350)
- `docs/diagrams/system-architecture.png` (2400×1350)
- `docs/diagrams/windows11-architecture.png` (2400×1350)
- `demo/01-webhook-trigger.png`
- `demo/02-workflow-diagram.png`
- `demo/03-slack-and-issues-inbox.png`
- `demo/04-grafana-dashboard.png`
- `demo/05-issue-recovery-lifecycle.png`
- `demo/demo.mp4`, `demo/demo.gif`
