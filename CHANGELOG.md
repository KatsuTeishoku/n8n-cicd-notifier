# Changelog

All notable changes to **Project 10: n8n CI/CD Pipeline Notifier** are documented in this file.

## [1.0.0] - 2026-12-21
### Fixed (2026-12-23)
- PDF report: Windows commands now print in full. `build-pdf.py` had dropped some backslashes and letters.
- Redrew the architecture diagrams so text stays inside its boxes and connector lines no longer cut through them. The deck and PDF report use the corrected versions.
- The PDF report now shows the three diagrams in full. They were cropped to the top-left corner, because `build-diagrams.py` captured only part of each drawing.

### Verified on Windows 11 (2026-12-23)
- `verify.sh` passed 15/15 against the standalone stack (n8n 3.5.8, Docker Desktop, mock mode): `test-evidence/verify-windows-standalone-2026-12-23-0024.txt`.
- `verify.ps1` was not run on this PC because PowerShell 7 is not installed.

### Added
- Initial release of **n8n CI/CD Pipeline Notifier** (Project 10, 100% free self-hosted stack).
- Docker Compose stack (`cicd-postgres`, `cicd-mock-hub`, `cicd-grafana`, optional `--profile standalone` `cicd-n8n`) on loopback-only ports `127.0.0.1:3002`, `127.0.0.1:8100`, `127.0.0.1:5680`.
- PostgreSQL 16 schema `cicd` with `pgcrypto` constant-time HMAC-SHA256 / token verification, idempotent webhook ingestion, failure-fingerprint issue deduplication & auto-close on recovery, and transactional `FOR UPDATE SKIP LOCKED` notification outbox.
- Six n8n workflows (`CI - 01` through `CI - 06`): GitHub Actions webhook, GitLab CI webhook, Slack & Issue dispatcher, 15 s outbox retry watchdog, 08:00 PHT daily CI/CD digest, and authenticated demo simulator.
- Monochrome 12-panel Grafana CI/CD observability dashboard (`grafana_ro` read-only role) and local Slack + Issue Tracker mock hub with HTTP 503 fault injection.
- Full Windows 11 PowerShell 7 script suite (`scripts/windows/*.ps1`), Linux verification/benchmark suite, monochrome SVG/PNG diagrams (2400×1350), Playwright demo (MP4, GIF, 5 PNGs), and formal WeasyPrint PDF documentation.

### Defects Found & Fixed During Live Verification
1. **Defect #1 — Sub-workflow publish order in `import-workflows.sh`**: Publishing `CI - 01` and `CI - 02` before `CI - 03` (`cicddisp00000003`) failed because n8n requires referenced sub-workflows to be published first. **Fix:** Two-pass import (import all 6 JSONs first, then publish `03` before `04`, `05`, `01`, `02`, `06`) in both `scripts/import-workflows.sh` and `scripts/windows/import-workflows.ps1`.
2. **Defect #2 — `psql` variable substitution inside dollar-quoted block in `db/init/02-grafana-role.sh`**: `psql` does not expand `:'grafana_pw'` inside `DO $$ ... $$`, aborting Postgres initialization before `03-n8n-helpers.sql` executed. **Fix:** Pass password via `SELECT set_config('app.grafana_pw', :'grafana_pw', false);` and `EXECUTE format('CREATE/ALTER ROLE grafana_ro ... %L', current_setting('app.grafana_pw'))`.
3. **Defect #3 — `fetch is not defined` in n8n JS Task Runner**: n8n 3.5.6's sandboxed `JsTaskRunner` VM does not expose global `fetch`, causing `CI - 03`, `CI - 04`, `CI - 05`, and `CI - 06` to return HTTP 500. **Fix:** Migrated all outbound HTTP calls in Code nodes to `this.helpers.httpRequest({ ..., returnFullResponse: true, ignoreHttpStatusErrors: true, timeout: 8000 })` with `json: false` for raw HMAC-signed bodies.
4. **Defect #4 — Concurrent outbox duplicate sends under 4-worker load**: Initial `cicd.claim_outbox()` used plain `SELECT` without row leasing, allowing concurrent `CI - 03` instances to claim the same pending rows (324 Slack sends and 38 issues for 120 events). **Fix:** Added `'processing'` status + `claimed_at` lease column and rewrote `cicd.claim_outbox()` with atomic `FOR UPDATE SKIP LOCKED` + 60 s stale-lease reclamation. Re-running the 120-event load test produced exact 120 Slack sends, exact 12 deduplicated issues (75.0% reduction across mixed load, 90.9% in burst test), and 0 duplicates.
