#!/usr/bin/env python3
"""Project 10: Build formal monochrome PDF documentation via WeasyPrint."""

import json
import os
import weasyprint

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
bm = json.load(open(os.path.join(ROOT, "test-evidence/benchmark-results.json"), encoding="utf-8"))
sec = json.load(open(os.path.join(ROOT, "test-evidence/security-checklist.json"), encoding="utf-8"))

lt = bm["load_test"]
lc = bm["issue_lifecycle_test"]
ot = bm["outage_recovery_test"]

sec_rows = "".join(
    f"<tr><td><strong>{c['id']}</strong></td><td>{c['name']}</td><td><strong>{'PASS' if c['passed'] else 'FAIL'}</strong></td></tr>"
    for c in sec["checks"]
)
ram_rows = "".join(
    f"<tr><td><code>{c['name']}</code></td><td>{c['cpu']}</td><td>{c['mem_usage']}</td><td>{c['mem_pct']}</td></tr>"
    for c in bm["container_stats"]
)

html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>n8n CI/CD Pipeline Notifier — Formal Technical Documentation (v1.0.0)</title>
<style>
  @page {{
    size: A4;
    margin: 18mm 16mm 18mm 16mm;
    @bottom-left {{ content: "Project 10: n8n CI/CD Pipeline Notifier (v1.0.0) · Jhaycee Anthony P. Acain"; font-size: 8pt; color: #555; }}
    @bottom-right {{ content: "Page " counter(page) " of " counter(pages); font-size: 8pt; color: #555; }}
  }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; color: #111111; font-size: 9.5pt; line-height: 1.48; }}
  .cover {{ border-top: 4px solid #111; border-bottom: 2px solid #111; padding: 24px 0 20px; margin-bottom: 20px; }}
  .kicker {{ font-size: 8.5pt; text-transform: uppercase; letter-spacing: 0.12em; color: #555; font-weight: 700; }}
  h1 {{ margin: 6px 0 8px; font-size: 22pt; letter-spacing: -0.02em; }}
  .subtitle {{ font-size: 11pt; color: #333; margin-bottom: 14px; }}
  .meta-grid {{ display: table; width: 100%; border-top: 1px solid #DDD; padding-top: 10px; font-size: 8.5pt; color: #444; }}
  .meta-cell {{ display: table-cell; width: 25%; }}
  h2 {{ font-size: 13pt; border-bottom: 1.5px solid #111; padding-bottom: 3px; margin: 18px 0 8px; page-break-after: avoid; }}
  h3 {{ font-size: 10.5pt; margin: 12px 0 5px; page-break-after: avoid; }}
  p {{ margin: 0 0 8px; }}
  ul, ol {{ margin: 0 0 10px 18px; padding: 0; }}
  li {{ margin-bottom: 3px; }}
  table {{ width: 100%; border-collapse: collapse; margin: 8px 0 12px; font-size: 8.6pt; }}
  th, td {{ border: 1px solid #CCC; padding: 5px 7px; text-align: left; vertical-align: top; }}
  th {{ background: #111; color: #FFF; font-weight: 700; }}
  tr:nth-child(even) td {{ background: #FAFAFA; }}
  code {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 8.3pt; background: #F2F2F2; padding: 1px 3px; }}
  pre {{ background: #F5F5F5; border: 1px solid #CCC; padding: 8px 10px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 8pt; line-height: 1.4; white-space: pre-wrap; margin: 6px 0 10px; }}
  .kpis {{ display: table; width: 100%; margin: 10px 0 14px; border-spacing: 8px 0; }}
  .kpi {{ display: table-cell; width: 25%; border: 1.5px solid #111; padding: 8px 10px; background: #FFF; }}
  .kpi-v {{ font-size: 15pt; font-weight: 700; }}
  .kpi-l {{ font-size: 7.5pt; text-transform: uppercase; color: #555; letter-spacing: 0.05em; }}
  .fig {{ margin: 10px 0 14px; page-break-inside: avoid; }}
  .fig img {{ width: 100%; border: 1px solid #CCC; }}
  .cap {{ font-size: 8pt; color: #555; margin-top: 3px; text-align: center; }}
  .callout {{ border-left: 3px solid #111; background: #F8F8F8; padding: 8px 12px; margin: 8px 0 12px; }}
  .pb {{ page-break-before: always; }}
</style>
</head>
<body>

<div class="cover">
  <div class="kicker">Portfolio Project 10 · Formal Technical Documentation</div>
  <h1>n8n CI/CD Pipeline Notifier</h1>
  <div class="subtitle">Cryptographically Verified GitHub Actions &amp; GitLab CI Webhooks, Transactional Slack Alerting, Deduplicated Failure-Issue Lifecycle &amp; Monochrome Grafana Observability</div>
  <div class="meta-grid">
    <div class="meta-cell"><strong>Author:</strong><br/>Jhaycee Anthony P. Acain</div>
    <div class="meta-cell"><strong>Version:</strong><br/>v1.0.0 (2026-12-21)</div>
    <div class="meta-cell"><strong>Deployment:</strong><br/>Windows 11 + Docker + n8n</div>
    <div class="meta-cell"><strong>Operating Cost:</strong><br/>₱0 / $0 per month</div>
  </div>
</div>

<h2>1. Executive Summary</h2>
<p><strong>n8n CI/CD Pipeline Notifier (Project 10)</strong> is a 100% free, self-hosted DevOps automation platform built on <strong>n8n</strong>, <strong>PostgreSQL 16</strong>, and <strong>Grafana OSS 13</strong>. It ingests build and pipeline webhooks from <strong>GitHub Actions</strong> (<code>workflow_run</code> / <code>workflow_job</code>) and <strong>GitLab CI</strong> (<code>Pipeline Hook</code>), verifies request authenticity using constant-time HMAC-SHA256 / token comparison inside PostgreSQL (<code>pgcrypto</code>), posts structured notifications to <strong>Slack</strong>, and automates the complete failure-issue lifecycle: opening one deduplicated issue on the first failure, commenting on repeat failures without creating duplicate tickets, and automatically commenting and closing the issue when the next build on that branch succeeds.</p>

<div class="kpis">
  <div class="kpi"><div class="kpi-v">120 / 120</div><div class="kpi-l">Capture Rate (100.0%)</div></div>
  <div class="kpi"><div class="kpi-v">{lt['throughput_events_per_sec']} ev/s</div><div class="kpi-l">Mixed Load Throughput</div></div>
  <div class="kpi"><div class="kpi-v">{lc['dedupe_noise_reduction_pct']}%</div><div class="kpi-l">Burst Issue Noise Cut</div></div>
  <div class="kpi"><div class="kpi-v">0 dupes</div><div class="kpi-l">503 Watchdog Recovery</div></div>
</div>

<h2>2. Prerequisites &amp; Dependencies</h2>
<p>Install or verify the following tools before deploying Project 10 on Windows 11 (or Linux):</p>
<table>
  <thead><tr><th>Category</th><th>Requirement</th><th>Version / Minimum</th><th>Purpose</th></tr></thead>
  <tbody>
    <tr><td>Operating System</td><td>Windows 11 (64-bit) or Linux</td><td>Windows 11 22H2+ (WSL 2 enabled)</td><td>Host OS for Docker Desktop &amp; PowerShell 7</td></tr>
    <tr><td>Container Runtime</td><td>Docker Desktop (Windows) / Docker Engine</td><td>Docker 24+ &amp; Compose v2</td><td>Runs Postgres 16, Mock Hub, Grafana, optional n8n</td></tr>
    <tr><td>Shell</td><td>PowerShell 7 (<code>pwsh</code>) / Bash</td><td>pwsh 7.0+ (verified on 7.7.1)</td><td>Runs <code>scripts/windows/*.ps1</code> automation</td></tr>
    <tr><td>Version Control</td><td>Git</td><td>Git 2.40+</td><td>Clones repo &amp; tracks changes</td></tr>
    <tr><td>Container Images</td><td><code>postgres:16-alpine</code>, <code>python:3.12-slim</code>, <code>grafana/grafana-oss:13.0.2</code>, optional <code>n8nio/n8n:latest</code></td><td>Auto-pulled on first <code>docker compose up</code></td><td>Zero-cost self-hosted service stack</td></tr>
    <tr><td>Hardware</td><td>RAM &amp; Disk</td><td>2 GB free RAM · 2 GB free disk</td><td>Project 10 uses ~182 MiB RAM (+389 MiB n8n)</td></tr>
    <tr><td>Loopback Ports</td><td><code>127.0.0.1:3002</code>, <code>:8100</code>, <code>:5680</code> (or Project 1 <code>:8443</code>)</td><td>Must be free locally</td><td>Grafana UI, Mock Hub UI, n8n webhooks</td></tr>
    <tr><td>Optional (Real Mode)</td><td>Slack Webhook URL, GitHub/GitLab PAT, HTTPS Tunnel</td><td>Cloudflare Tunnel / Tailscale Funnel</td><td>Only needed when switching <code>NOTIFIER_MODE=real</code></td></tr>
  </tbody>
</table>

<h2 class="pb">3. System Architecture &amp; n8n Workflow Diagram</h2>
<p>Project 10 follows a strict separation of concerns: n8n handles HTTP webhook ingress, payload normalization, and outbound API dispatch, while PostgreSQL 16 owns cryptographic signature verification (<code>pgcrypto</code>), webhook idempotency (<code>UNIQUE delivery_id</code>), failure-issue state transitions, and concurrent-safe outbox leasing (<code>FOR UPDATE SKIP LOCKED</code>). Runtime secrets are stored in <code>cicd.notifier_config</code> because n8n hardens nodes with <code>N8N_BLOCK_ENV_ACCESS_IN_NODE=true</code>.</p>

<div class="fig">
  <img src="file://{ROOT}/docs/diagrams/n8n-cicd-workflow.png" alt="n8n 6-Workflow Diagram"/>
  <div class="cap">Figure 1: Six n8n Workflows (CI - 01 through CI - 06) — Signed Ingestion, Failure Issue State Machine, and Transactional Outbox</div>
</div>

<table>
  <thead><tr><th>Workflow</th><th>Trigger</th><th>Responsibility</th></tr></thead>
  <tbody>
    <tr><td><code>CI - 01 GitHub Actions Webhook</code></td><td><code>POST /webhook/cicd-github</code></td><td>Captures raw request bytes (<code>rawBody: true</code>), verifies <code>X-Hub-Signature-256</code> via Postgres <code>pgcrypto</code>, returns HTTP 401 on invalid HMAC or 200 + triggers <code>CI - 03</code>.</td></tr>
    <tr><td><code>CI - 02 GitLab CI Webhook</code></td><td><code>POST /webhook/cicd-gitlab</code></td><td>Verifies <code>X-Gitlab-Token</code> in constant time, deduplicates by delivery UUID/pipeline ID, updates issue state machine, returns 401/200 + triggers <code>CI - 03</code>.</td></tr>
    <tr><td><code>CI - 03 Slack &amp; Issue Dispatcher</code></td><td>Sub-workflow &amp; <code>/webhook/cicd-dispatch</code></td><td>Claims outbox rows via <code>FOR UPDATE SKIP LOCKED</code>, posts formatted Slack alerts and opens/comments/closes GitHub or GitLab issues in strict causal order.</td></tr>
    <tr><td><code>CI - 04 Outbox Retry Watchdog</code></td><td>Every 15 s &amp; <code>/webhook/cicd-watchdog</code></td><td>Retries failed/503 outbox items with exponential backoff (2 s–60 s, max 40 tries) and reclaims stale 60 s leases with zero duplicates.</td></tr>
    <tr><td><code>CI - 05 Daily CI/CD Digest</code></td><td>Daily 08:00 PHT &amp; <code>/webhook/cicd-digest</code></td><td>Queries 24-hour runs, pass rate, open/resolved issues, and top 5 flakiest workflows and posts a daily Slack summary.</td></tr>
    <tr><td><code>CI - 06 Demo CI/CD Simulator</code></td><td><code>POST /webhook/cicd-simulate</code> (<code>X-Sim-Key</code>)</td><td>Signs and fires a 5-event GitHub Actions + GitLab CI sequence (pass -> fail -> repeat fail -> recover -> GitLab fail) for instant demos and smoke tests.</td></tr>
  </tbody>
</table>

<div class="fig">
  <img src="file://{ROOT}/docs/diagrams/system-architecture.png" alt="System and Network Security Architecture"/>
  <div class="cap">Figure 2: System &amp; Network Security Architecture — Internal Bridge, Zero Exposed DB Ports, and Read-Only Grafana Role</div>
</div>

<h2 class="pb">4. Windows 11 + Docker Desktop Setup &amp; How It Works</h2>
<p>Project 10 is fully replicable on Windows 11 with Docker Desktop and PowerShell 7 (<code>pwsh</code>). It supports both <strong>Attach Mode</strong> (connecting to an existing Project 1 self-hosted n8n container) and <strong>Standalone Mode</strong> (<code>-Standalone</code>, launching a bundled <code>cicd-n8n</code> container on <code>http://localhost:5680</code>).</p>

<div class="fig">
  <img src="file://{ROOT}/docs/diagrams/windows11-architecture.png" alt="Windows 11 Deployment Guide"/>
  <div class="cap">Figure 3: Step-by-Step Windows 11 PowerShell Deployment (Attach Mode vs Standalone Profile)</div>
</div>

<h3>Step-by-Step Start Guide (Windows 11 PowerShell 7)</h3>
<pre># 1. Clone or unzip the repository and enter the folder
cd C:\Projects\\n8n-cicd-notifier

# 2. Generate .env with cryptographically random 48-hex secrets
#    (Add -Standalone if you do NOT have Project 1 running)
.\scripts\windows\setup.ps1              # or: .\scripts\windows\setup.ps1 -Standalone

# 3. Start the Docker Compose stack and wait for all healthchecks
.\scripts\windows\start.ps1              # or: .\scripts\windows\start.ps1 -Standalone

# 4. Import credentials &amp; all 6 workflows (publishes CI - 03 sub-workflow first) and sync config
.\scripts\windows\import-workflows.ps1

# 5. Run the 11-check live verification suite (auth 401, simulator, Slack, issues, digest, outbox)
.\scripts\windows\\verify.ps1

# 6. Open Grafana (127.0.0.1:3002) and the Slack &amp; Issue Tracker Mock Hub (127.0.0.1:8100)
.\scripts\windows\open-dashboard.ps1</pre>

<h3>How It Works End-to-End</h3>
<ol>
  <li><strong>Ingress &amp; Cryptographic Verification:</strong> GitHub Actions or GitLab CI POSTs a webhook to n8n. The Code node passes the exact raw body (base64) and signature/token header to PostgreSQL <code>cicd.ingest_webhook_b64()</code>. Invalid or missing signatures immediately return <code>HTTP 401</code> without touching the database tables.</li>
  <li><strong>Idempotent Storage &amp; Issue State Machine:</strong> Valid webhooks insert into <code>cicd.pipeline_runs</code> with <code>ON CONFLICT (delivery_id) DO NOTHING</code>. Failures are fingerprinted by <code>sha256(provider|repo|branch|workflow_name)</code>: the first failure opens one issue, repeat failures increment <code>failure_count</code> and enqueue a comment, and a subsequent green build on the same workflow auto-closes the open issue.</li>
  <li><strong>Transactional Outbox &amp; Watchdog:</strong> Slack and issue API actions are written atomically in the same transaction to <code>cicd.notification_outbox</code>. <code>CI - 03</code> claims pending rows via <code>FOR UPDATE SKIP LOCKED</code> (preventing duplicate sends under concurrency) and enforces causal ordering (<code>open_issue</code> completes before <code>comment_issue</code>/<code>close_issue</code>). Any HTTP 5xx outage is retried automatically by the 15 s <code>CI - 04</code> watchdog.</li>
</ol>

<h2 class="pb">5. Quantified Results, Findings &amp; Defects Fixed</h2>
<p>All tests were executed live against Project 1's n8n 3.5.6 container and Project 10's Docker Compose stack on <strong>2026-12-21 PHT</strong>. Evidence is archived in <code>test-evidence/benchmark-results.json</code>.</p>

<table>
  <thead><tr><th>Test / Benchmark</th><th>Measured Result</th><th>Interpretation</th></tr></thead>
  <tbody>
    <tr><td>Signature &amp; Token Auth (6 cases)</td><td><strong>6 / 6 PASS</strong> (valid=200; tampered/wrong/missing=401)</td><td><code>pgcrypto</code> HMAC-SHA256 and constant-time comparison reliably block forged webhooks.</td></tr>
    <tr><td>Webhook Idempotency (5 replays)</td><td><strong>5 / 5 duplicate</strong> · <strong>0</strong> extra DB rows · <strong>0</strong> duplicate sends</td><td><code>UNIQUE(delivery_id)</code> guarantees at-most-once processing on GitHub/GitLab webhook retries.</td></tr>
    <tr><td>Burst Issue Lifecycle (11 fail + 1 pass)</td><td><strong>1 issue opened</strong> · <strong>11 comments</strong> · <strong>auto-closed</strong> (<strong>{lc['dedupe_noise_reduction_pct']}%</strong> noise cut)</td><td>Eliminates ticket storms during broken-main streaks and closes issues automatically upon recovery.</td></tr>
    <tr><td>Mixed Load Test (120 events: 60 GH + 60 GL)</td><td><strong>{lt['db_rows_captured']}/120 (100.0%)</strong> · <strong>{lt['throughput_events_per_sec']} ev/s</strong> (4 workers)</td><td>Sustains high burst concurrency with zero dropped events and 0 failed outbox items.</td></tr>
    <tr><td>Webhook HTTP Latency (120 events)</td><td><strong>p50 {lt['http_latency_ms']['p50']} ms</strong> · <strong>p95 {lt['http_latency_ms']['p95']} ms</strong> · max {lt['http_latency_ms']['max']} ms</td><td>Well under GitHub's 10 s webhook timeout; fast HTTP 200 ACK decoupled from outbound API calls.</td></tr>
    <tr><td>PostgreSQL Atomic Write Latency</td><td><strong>p50 {lt['db_write_ms']['p50']} ms</strong> · <strong>p95 {lt['db_write_ms']['p95']} ms</strong> · mean {lt['db_write_ms']['mean']} ms</td><td>Sub-millisecond HMAC verification, deduplication, state transition, and outbox enqueue.</td></tr>
    <tr><td>Mixed Load Issue Dedupe &amp; Slack</td><td><strong>48 failures -&gt; {lt['issues_opened_total']} issues ({lt['issue_dedupe_reduction_pct']}% cut)</strong> · <strong>120 Slack sends</strong> · <strong>0 dupes</strong></td><td>Exact 1:1 Slack delivery and exact 12 issues across 6 repos × 2 bursts after <code>SKIP LOCKED</code> fix.</td></tr>
    <tr><td>HTTP 503 Outage Recovery</td><td><strong>{ot['pending_during_503']} queued</strong> -&gt; 15 s watchdog recovered in <strong>{ot['recovery_sec']} s</strong> · <strong>{ot['duplicate_sends']} dupes</strong></td><td>Proves resilience during transient Slack or GitHub API downtime with zero manual intervention.</td></tr>
    <tr><td>Verification &amp; Static Analysis</td><td><code>verify.sh</code> <strong>15/15</strong> · <code>verify.ps1</code> <strong>11/11</strong> · <code>PSScriptAnalyzer</code> <strong>0 findings</strong></td><td>End-to-end parity across Linux and Windows PowerShell 7 automation.</td></tr>
  </tbody>
</table>

<h3>Four Real Defects Found &amp; Fixed During Live Testing</h3>
<ol>
  <li><strong>Sub-workflow publish order:</strong> n8n refused to publish <code>CI - 01</code>/<code>CI - 02</code> before <code>CI - 03</code> was published. <em>Fix:</em> Two-pass import + sub-workflow-first publish order in both Bash and PowerShell import scripts.</li>
  <li><strong><code>psql</code> variable in <code>DO $$</code> block:</strong> <code>02-grafana-role.sh</code> failed on <code>:'grafana_pw'</code> inside dollar quotes, halting init before helpers ran. <em>Fix:</em> Used <code>set_config()</code> + <code>EXECUTE format(..., %L)</code>.</li>
  <li><strong><code>fetch is not defined</code> in n8n JsTaskRunner:</strong> n8n 3.5.6's task runner VM lacks global <code>fetch</code>. <em>Fix:</em> Switched all Code-node HTTP calls to <code>this.helpers.httpRequest()</code> (with <code>json: false</code> for raw HMAC-signed bodies).</li>
  <li><strong>Concurrent outbox race condition:</strong> Under 4-worker load, plain <code>SELECT</code> in <code>claim_outbox()</code> allowed overlapping dispatchers to send 324 Slack posts and 38 issues for 120 events. <em>Fix:</em> Added <code>'processing'</code> lease + <code>FOR UPDATE SKIP LOCKED</code> -> re-verified exact 120 Slack sends and 12 issues with 0 duplicates.</li>
</ol>

<div class="fig">
  <img src="file://{ROOT}/demo/03-slack-and-issues-inbox.png" alt="Live Slack and Issue Tracker Hub"/>
  <div class="cap">Figure 4: Live Local Mock Hub Showing Formatted Slack Alerts and Deduplicated Auto-Closed GitHub/GitLab Issues</div>
</div>

<div class="fig">
  <img src="file://{ROOT}/demo/04-grafana-dashboard.png" alt="12-Panel Monochrome Grafana Dashboard"/>
  <div class="cap">Figure 5: Live 12-Panel Monochrome Grafana CI/CD Operations Dashboard (Read-Only grafana_ro Views)</div>
</div>

<h2 class="pb">6. Practical Usage, Pros/Cons &amp; Honest Limitations</h2>
<h3>Practical Real-World Usage</h3>
<ul>
  <li><strong>Engineering Teams &amp; Freelance Devs:</strong> Centralize GitHub Actions and GitLab CI build results into one Slack channel without paying for SaaS CI-alerting add-ons.</li>
  <li><strong>Zero-Noise Incident Tracking:</strong> Automatically maintain a single living GitHub/GitLab issue per broken workflow/branch, giving developers a timeline of every failing commit and closing automatically when fixed.</li>
  <li><strong>Switching to Live Cloud Mode:</strong> Set <code>NOTIFIER_MODE=real</code> in <code>.env</code>, supply <code>SLACK_WEBHOOK_URL</code>, <code>GITHUB_TOKEN</code>, and/or <code>GITLAB_TOKEN</code>, run <code>scripts/apply-config.sh</code>, and expose n8n via Cloudflare Tunnel or Tailscale Funnel.</li>
</ul>

<table>
  <thead><tr><th>Pros</th><th>Cons &amp; Honest Limitations</th></tr></thead>
  <tbody>
    <tr>
      <td>
        • 100% free (₱0/month), self-hosted, no vendor lock-in<br/>
        • Real cryptographic HMAC-SHA256 &amp; token verification<br/>
        • Concurrency-safe <code>FOR UPDATE SKIP LOCKED</code> outbox<br/>
        • Dual-provider (GitHub Actions + GitLab CI) &amp; dual-mode (Attach + Standalone)<br/>
        • Full offline testability via local mock hub &amp; 503 fault injection
      </td>
      <td>
        • <strong>Not tested on a physical Windows 11 PC:</strong> PowerShell scripts were verified live via <code>pwsh</code> 7 on Linux with 0 <code>PSScriptAnalyzer</code> findings.<br/>
        • <strong>Not tested against live Slack / GitHub.com / GitLab.com APIs:</strong> Verified against local <code>cicd-mock-hub</code>; real-mode API formatting is implemented but requires user tokens &amp; tunnel.<br/>
        • <strong>Public ingress required for cloud webhooks:</strong> Local Windows 11 needs Cloudflare Tunnel, Tailscale Funnel, or a VPS reverse proxy.<br/>
        • Single-node Postgres/n8n; very high scale (&gt;500 ev/s) would need n8n queue mode + Redis.
      </td>
    </tr>
  </tbody>
</table>

<h2>7. Hardware Footprint &amp; Cost Comparison</h2>
<table>
  <thead><tr><th>Container</th><th>Measured CPU</th><th>Measured RAM / Limit</th><th>Mem %</th></tr></thead>
  <tbody>
    {ram_rows}
    <tr><td><strong>Project 10 Stack Subtotal</strong></td><td><strong>&lt; 1% idle</strong></td><td><strong>182.37 MiB</strong> (Postgres + Mock Hub + Grafana)</td><td>—</td></tr>
  </tbody>
</table>
<table>
  <thead><tr><th>Option</th><th>Monthly Cost</th><th>Webhook Auth &amp; Issue Auto-Close</th><th>Data Ownership</th></tr></thead>
  <tbody>
    <tr><td><strong>Project 10 (Self-Hosted n8n + Postgres + Grafana)</strong></td><td><strong>₱0 / $0</strong></td><td>Full HMAC-SHA256, dedupe, 503 outbox, auto-close</td><td>100% local / private</td></tr>
    <tr><td>Zapier / Make + SaaS Alerting (~3,000 runs/mo)</td><td>~$49–$99/mo (₱2,850–₱5,750)</td><td>Task limits; custom code needed for issue dedupe</td><td>Third-party cloud</td></tr>
  </tbody>
</table>

<h2 class="pb">8. Security &amp; Secrets Checklist (12 / 12 PASS)</h2>
<table>
  <thead><tr><th>ID</th><th>Security Control</th><th>Status</th></tr></thead>
  <tbody>{sec_rows}</tbody>
</table>
<div class="callout"><strong>Secret Scan Evidence:</strong> Automated regex &amp; token scans on both the Git repository and the release zip package returned <strong>0 hits</strong> (archived in <code>test-evidence/secret-scan-repo.txt</code> and <code>test-evidence/secret-scan-zip.txt</code>).</div>

<h2>9. Troubleshooting, Version &amp; Next Steps</h2>
<h3>Quick Troubleshooting Reference (Full Guide: <code>docs/TROUBLESHOOTING.md</code>)</h3>
<ul>
  <li><strong>HTTP 401 on webhook:</strong> Verify <code>GITHUB_WEBHOOK_SECRET</code> / <code>GITLAB_WEBHOOK_TOKEN</code> matches <code>.env</code> and re-run <code>scripts/apply-config.sh</code>.</li>
  <li><strong>HTTP 404 after import:</strong> Restart the n8n container (<code>docker restart n8n</code>) so published webhooks register.</li>
  <li><strong>Outbox stuck in <code>pending</code>:</strong> Check target reachability; <code>CI - 04</code> watchdog automatically retries every 15 s (up to 40 tries).</li>
</ul>

<h3>Version &amp; GitHub-Ready Repo</h3>
<p><strong>Version:</strong> <code>v1.0.0</code> (2026-12-21). Repository includes <code>README.md</code>, MIT <code>LICENSE</code>, <code>SECURITY.md</code>, <code>CHANGELOG.md</code>, <code>.gitignore</code>, <code>.gitattributes</code>, <code>.env.example</code>, step-by-step commits authored by Jhaycee Anthony P. Acain, and portfolio demo artifacts (<code>demo/demo.mp4</code>, <code>demo/demo.gif</code>, 5 PNGs).</p>

<h3>Project Potential &amp; Next Steps</h3>
<ol>
  <li><strong>Multi-Channel Routing:</strong> Add Microsoft Teams, Discord, and PagerDuty receivers alongside Slack using the same <code>notification_outbox</code> table.</li>
  <li><strong>Flaky Test Detection &amp; AI Triage:</strong> Enrich failed-job logs with a local Ollama or Gemini root-cause summary attached directly to the opened GitHub/GitLab issue.</li>
  <li><strong>Bitbucket Pipelines &amp; Jenkins Support:</strong> Add <code>CI - 07</code> webhook normalizers feeding the exact same <code>cicd.ingest_webhook_b64()</code> SQL core.</li>
  <li><strong>Production VPS / Cloudflare Tunnel Template:</strong> Bundle an optional <code>cloudflared</code> Docker Compose profile for one-command HTTPS webhook exposure from Windows 11.</li>
</ol>

</body>
</html>
"""

out_pdf = os.path.join(ROOT, "docs/n8n-CICD-Notifier-Documentation.pdf")
weasyprint.HTML(string=html, base_url=ROOT).write_pdf(out_pdf)
print(f"Generated {out_pdf} ({os.path.getsize(out_pdf)} bytes)")
