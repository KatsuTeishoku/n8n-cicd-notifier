#!/usr/bin/env python3
"""Project 10: Generate monochrome SVG + 2400x1350 PNG architecture & n8n workflow diagrams."""

import os
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "diagrams")
os.makedirs(OUT, exist_ok=True)

STYLE = """
  <defs>
    <marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#111111"/>
    </marker>
    <marker id="arr-gray" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#666666"/>
    </marker>
    <style>
      .bg { fill: #FFFFFF; }
      .title { font: 700 30px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; fill: #111111; }
      .sub { font: 400 16px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; fill: #555555; }
      .sec { font: 700 14px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; fill: #111111; letter-spacing: 1px; }
      .box { fill: #FFFFFF; stroke: #111111; stroke-width: 2; rx: 6; }
      .box-dark { fill: #111111; stroke: #111111; stroke-width: 2; rx: 6; }
      .box-gray { fill: #F5F5F5; stroke: #444444; stroke-width: 1.5; rx: 6; }
      .zone { fill: #FAFAFA; stroke: #BBBBBB; stroke-width: 1.5; stroke-dasharray: 6 4; rx: 8; }
      .h { font: 700 15px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; fill: #111111; }
      .h-inv { font: 700 15px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; fill: #FFFFFF; }
      .t { font: 400 13px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; fill: #333333; }
      .t-inv { font: 400 12px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; fill: #E5E5E5; }
      .mono { font: 600 12px ui-monospace, SFMono-Regular, Menlo, monospace; fill: #111111; }
      .edge { stroke: #111111; stroke-width: 2; fill: none; marker-end: url(#arr); }
      .edge-dash { stroke: #555555; stroke-width: 1.8; stroke-dasharray: 5 4; fill: none; marker-end: url(#arr-gray); }
      .lbl { font: 600 12px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; fill: #333333; }
    </style>
  </defs>
"""

WORKFLOW_SVG = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 675" width="2400" height="1350">
  {STYLE}
  <rect class="bg" width="1200" height="675"/>
  <text x="40" y="50" class="title">n8n CI/CD Pipeline Notifier — 6-Workflow Architecture (v1.0.0)</text>
  <text x="40" y="75" class="sub">Signed Webhook Ingestion · pgcrypto HMAC-SHA256 · Deduplicated Issue Lifecycle · FOR UPDATE SKIP LOCKED Outbox</text>
  <line x1="40" y1="90" x2="1160" y2="90" stroke="#111111" stroke-width="2"/>

  <!-- Zone 1: Triggers -->
  <rect x="40" y="110" width="260" height="445" class="zone"/>
  <text x="58" y="135" class="sec">1. SIGNED WEBHOOKS &amp; TRIGGERS</text>

  <rect x="58" y="155" width="224" height="80" class="box"/>
  <text x="72" y="180" class="h">CI - 01 GitHub Actions</text>
  <text x="72" y="200" class="mono">POST /webhook/cicd-github</text>
  <text x="72" y="220" class="t">X-Hub-Signature-256 (rawBody)</text>

  <rect x="58" y="255" width="224" height="80" class="box"/>
  <text x="72" y="280" class="h">CI - 02 GitLab CI</text>
  <text x="72" y="300" class="mono">POST /webhook/cicd-gitlab</text>
  <text x="72" y="320" class="t">X-Gitlab-Token (Pipeline Hook)</text>

  <rect x="58" y="355" width="224" height="80" class="box-gray"/>
  <text x="72" y="380" class="h">CI - 06 Demo Simulator</text>
  <text x="72" y="400" class="mono">POST /webhook/cicd-simulate</text>
  <text x="72" y="420" class="t">X-Sim-Key · fires 5 signed events</text>

  <rect x="58" y="455" width="224" height="80" class="box-gray"/>
  <text x="72" y="480" class="h">CI - 05 Daily Digest</text>
  <text x="72" y="500" class="mono">Cron 08:00 PHT / /cicd-digest</text>
  <text x="72" y="520" class="t">24h pass rate &amp; flakiest repos</text>

  <!-- Zone 2: Postgres Core -->
  <rect x="340" y="110" width="350" height="445" class="zone"/>
  <text x="358" y="135" class="sec">2. POSTGRESQL 16 ATOMIC CORE (cicd)</text>

  <rect x="358" y="155" width="314" height="90" class="box-dark"/>
  <text x="374" y="182" class="h-inv">Verify Auth &amp; Deduplicate</text>
  <text x="374" y="203" class="t-inv">pgcrypto hmac() + constant-time eq</text>
  <text x="374" y="222" class="t-inv">Invalid -> HTTP 401 | Replay -> 0 rows</text>

  <rect x="358" y="265" width="314" height="125" class="box"/>
  <text x="374" y="290" class="h">Failure Issue State Machine</text>
  <text x="374" y="312" class="t">• 1st failure  -&gt; open_issue (1 issue)</text>
  <text x="374" y="332" class="t">• Repeat fail  -&gt; comment_issue (0 dupes)</text>
  <text x="374" y="352" class="t">• Green build -&gt; close_issue (auto-close)</text>
  <text x="374" y="372" class="mono">Key: sha256(provider|repo|branch|wf)</text>

  <rect x="358" y="410" width="314" height="125" class="box"/>
  <text x="374" y="435" class="h">Transactional Notification Outbox</text>
  <text x="374" y="457" class="mono">cicd.claim_outbox() FOR UPDATE SKIP LOCKED</text>
  <text x="374" y="478" class="t">• Causal order: open before comment/close</text>
  <text x="374" y="498" class="t">• Exponential backoff (2s..60s, max 40)</text>
  <text x="374" y="518" class="t">• UNIQUE(run_pk, target, action)</text>

  <!-- Zone 3: Dispatch & Watchdog -->
  <rect x="730" y="110" width="430" height="445" class="zone"/>
  <text x="748" y="135" class="sec">3. PER-CHANNEL DISPATCH &amp; DELIVERY</text>

  <rect x="748" y="155" width="190" height="115" class="box"/>
  <text x="762" y="182" class="h">CI - 03 Dispatcher</text>
  <text x="762" y="202" class="t">Sub-workflow called</text>
  <text x="762" y="220" class="t">after HTTP 200 ACK.</text>
  <text x="762" y="240" class="mono">httpRequest + mark_outbox</text>

  <rect x="748" y="295" width="190" height="115" class="box-gray"/>
  <text x="762" y="322" class="h">CI - 04 Watchdog</text>
  <text x="762" y="342" class="t">Runs every 15 s.</text>
  <text x="762" y="360" class="t">Recovers HTTP 503</text>
  <text x="762" y="380" class="t">outages w/ 0 dupes.</text>

  <rect x="965" y="155" width="178" height="115" class="box-dark"/>
  <text x="980" y="182" class="h-inv">Slack Channel</text>
  <text x="980" y="204" class="t-inv">Build [PASS], [FAIL],</text>
  <text x="980" y="222" class="t-inv">[REPEAT], [RECOVERED]</text>
  <text x="980" y="242" class="t-inv">+ Daily 08:00 Digest</text>

  <rect x="965" y="295" width="178" height="115" class="box"/>
  <text x="980" y="322" class="h">GitHub / GitLab</text>
  <text x="980" y="342" class="h">Issues API</text>
  <text x="980" y="364" class="t">Open, comment, and</text>
  <text x="980" y="382" class="t">auto-close on green</text>

  <rect x="748" y="435" width="395" height="100" class="box-gray"/>
  <text x="764" y="462" class="h">Grafana OSS (127.0.0.1:3002) &amp; Mock Hub (:8100)</text>
  <text x="764" y="484" class="t">• Read-only grafana_ro views (v_kpis, v_pipeline_runs, v_failure_issues)</text>
  <text x="764" y="504" class="t">• 12-panel monochrome dashboard + live Slack/Issues inbox UI</text>

  <!-- Edges -->
  <path class="edge" d="M 282 195 L 358 195"/>
  <path class="edge" d="M 282 295 L 320 295 L 320 215 L 358 215"/>
  <path class="edge-dash" d="M 282 395 L 310 395 L 310 175 L 282 175"/>
  <path class="edge" d="M 515 245 L 515 265"/>
  <path class="edge" d="M 515 390 L 515 410"/>
  <path class="edge" d="M 672 455 L 710 455 L 710 212 L 748 212"/>
  <path class="edge-dash" d="M 672 480 L 718 480 L 718 352 L 748 352"/>
  <path class="edge" d="M 938 212 L 965 212"/>
  <path class="edge" d="M 938 240 L 952 240 L 952 340 L 965 340"/>
  <path class="edge-dash" d="M 938 352 L 965 352"/>
  <path class="edge-dash" d="M 282 495 L 330 495 L 330 585 L 1054 585 L 1054 270"/>
  <text x="480" y="605" class="lbl">CI - 05 queries cicd.daily_digest_stats() and posts 24h CI/CD health digest to Slack</text>

  <!-- Footer -->
  <line x1="40" y1="628" x2="1160" y2="628" stroke="#DDDDDD" stroke-width="1"/>
  <text x="40" y="652" class="sub">Project 10: n8n CI/CD Pipeline Notifier · Jhaycee Anthony P. Acain · 100% Free Self-Hosted Stack (₱0/month)</text>
</svg>
"""

SYSTEM_SVG = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 675" width="2400" height="1350">
  {STYLE}
  <rect class="bg" width="1200" height="675"/>
  <text x="40" y="50" class="title">System &amp; Network Security Architecture — n8n CI/CD Notifier</text>
  <text x="40" y="75" class="sub">Zero Exposed DB Ports · Loopback-Only UIs · Least-Privilege grafana_ro Role · Internal Docker Bridge</text>
  <line x1="40" y1="90" x2="1160" y2="90" stroke="#111111" stroke-width="2"/>

  <!-- External CI Providers -->
  <rect x="40" y="120" width="230" height="440" class="zone"/>
  <text x="58" y="145" class="sec">CI/CD PROVIDERS</text>
  <rect x="58" y="170" width="194" height="110" class="box"/>
  <text x="72" y="198" class="h">GitHub Actions</text>
  <text x="72" y="218" class="t">workflow_run / job</text>
  <text x="72" y="238" class="mono">X-Hub-Signature-256</text>
  <text x="72" y="258" class="t">HMAC-SHA256 signed</text>

  <rect x="58" y="310" width="194" height="110" class="box"/>
  <text x="72" y="338" class="h">GitLab CI</text>
  <text x="72" y="358" class="t">Pipeline Hook</text>
  <text x="72" y="378" class="mono">X-Gitlab-Token</text>
  <text x="72" y="398" class="t">Secret token verified</text>

  <rect x="58" y="450" width="194" height="85" class="box-gray"/>
  <text x="72" y="478" class="h">Local Test Scripts</text>
  <text x="72" y="498" class="t">verify.sh / verify.ps1</text>
  <text x="72" y="518" class="t">load-test.py (120 ev)</text>

  <!-- Docker Bridge Network -->
  <rect x="315" y="120" width="560" height="440" class="zone"/>
  <text x="335" y="145" class="sec">DOCKER NETWORK: n8n-cicd-notifier_net (PRIVATE BRIDGE)</text>

  <rect x="335" y="170" width="240" height="120" class="box-dark"/>
  <text x="352" y="198" class="h-inv">n8n Engine (3.5.6)</text>
  <text x="352" y="220" class="t-inv">Project 1 (https://localhost:8443)</text>
  <text x="352" y="238" class="t-inv">or Standalone (:5680)</text>
  <text x="352" y="258" class="t-inv">N8N_BLOCK_ENV_ACCESS=true</text>
  <text x="352" y="276" class="t-inv">6 published CI - 01..06 workflows</text>

  <rect x="615" y="170" width="240" height="150" class="box"/>
  <text x="632" y="198" class="h">cicd-postgres (PG 16)</text>
  <text x="632" y="218" class="mono">Internal :5432 ONLY (no host port)</text>
  <text x="632" y="240" class="t">• pipeline_runs (UNIQUE delivery)</text>
  <text x="632" y="258" class="t">• failure_issues (fingerprint PK)</text>
  <text x="632" y="276" class="t">• notification_outbox (SKIP LOCKED)</text>
  <text x="632" y="294" class="t">• notifier_config (secrets locked)</text>

  <rect x="335" y="340" width="240" height="190" class="box"/>
  <text x="352" y="368" class="h">cicd-mock-hub (Python)</text>
  <text x="352" y="388" class="mono">127.0.0.1:8100 (read-only fs)</text>
  <text x="352" y="410" class="t">• Live Slack + Issue Tracker UI</text>
  <text x="352" y="428" class="t">• /mock/slack receiver</text>
  <text x="352" y="446" class="t">• /mock/github|gitlab/issues</text>
  <text x="352" y="464" class="t">• /fault HTTP 503 injector</text>
  <text x="352" y="482" class="t">• /simulate HMAC signer</text>
  <text x="352" y="504" class="mono">RAM: ~31 MiB / 128 MiB cap</text>

  <rect x="615" y="360" width="240" height="170" class="box-gray"/>
  <text x="632" y="388" class="h">cicd-grafana (OSS 13)</text>
  <text x="632" y="408" class="mono">127.0.0.1:3002 (Viewer)</text>
  <text x="632" y="430" class="t">• Connects as grafana_ro</text>
  <text x="632" y="448" class="t">• SELECT on 5 views ONLY</text>
  <text x="632" y="466" class="t">• Denied notifier_config</text>
  <text x="632" y="484" class="t">• 12-panel monochrome UI</text>
  <text x="632" y="506" class="mono">RAM: ~122 MiB / 384 MiB cap</text>

  <!-- Real Mode Targets -->
  <rect x="920" y="120" width="240" height="440" class="zone"/>
  <text x="938" y="145" class="sec">REAL MODE (OPTIONAL)</text>
  <rect x="938" y="170" width="204" height="110" class="box"/>
  <text x="954" y="198" class="h">Slack Workspace</text>
  <text x="954" y="218" class="t">Incoming Webhook URL</text>
  <text x="954" y="238" class="t">Pass / Fail / Recovered</text>
  <text x="954" y="258" class="t">+ Daily 08:00 PHT Digest</text>

  <rect x="938" y="310" width="204" height="110" class="box"/>
  <text x="954" y="338" class="h">GitHub / GitLab API</text>
  <text x="954" y="358" class="t">POST /issues (open)</text>
  <text x="954" y="378" class="t">POST /comments (repeat)</text>
  <text x="954" y="398" class="t">PATCH / PUT (auto-close)</text>

  <rect x="938" y="450" width="204" height="85" class="box-gray"/>
  <text x="954" y="478" class="h">Mode Toggle in .env</text>
  <text x="954" y="498" class="mono">NOTIFIER_MODE=mock|real</text>
  <text x="954" y="518" class="t">Zero workflow edits needed</text>

  <!-- Arrows -->
  <path class="edge" d="M 252 225 L 335 225"/>
  <path class="edge" d="M 252 365 L 295 365 L 295 250 L 335 250"/>
  <path class="edge" d="M 575 225 L 615 225"/>
  <path class="edge" d="M 455 290 L 455 340"/>
  <path class="edge" d="M 735 320 L 735 360"/>
  <path class="edge-dash" d="M 575 190 L 600 190 L 600 110 L 898 110 L 898 225 L 938 225"/>
  <path class="edge-dash" d="M 898 225 L 898 365 L 938 365"/>

  <line x1="40" y1="628" x2="1160" y2="628" stroke="#DDDDDD" stroke-width="1"/>
  <text x="40" y="652" class="sub">Total Project 10 Stack Footprint: ~182 MiB RAM (Postgres 29 MiB + Mock Hub 31 MiB + Grafana 122 MiB) · 12/12 Security Controls Verified</text>
</svg>
"""

WIN11_SVG = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 675" width="2400" height="1350">
  {STYLE}
  <rect class="bg" width="1200" height="675"/>
  <text x="40" y="50" class="title">Windows 11 + Docker Desktop Deployment Guide (Attach &amp; Standalone)</text>
  <text x="40" y="75" class="sub">100% Replicable via PowerShell 7 (pwsh) · Zero PSScriptAnalyzer Findings · Works With or Without Project 1</text>
  <line x1="40" y1="90" x2="1160" y2="90" stroke="#111111" stroke-width="2"/>

  <!-- Step boxes across top -->
  <rect x="40" y="120" width="210" height="135" class="box"/>
  <text x="56" y="148" class="sec">STEP 1 · SETUP</text>
  <text x="56" y="174" class="mono">.\scripts\windows\</text>
  <text x="56" y="192" class="mono">  setup.ps1 [-Standalone]</text>
  <text x="56" y="218" class="t">Generates .env with random</text>
  <text x="56" y="236" class="t">48-hex HMAC &amp; DB secrets</text>

  <rect x="275" y="120" width="210" height="135" class="box"/>
  <text x="291" y="148" class="sec">STEP 2 · START STACK</text>
  <text x="291" y="174" class="mono">.\scripts\windows\</text>
  <text x="291" y="192" class="mono">  start.ps1 [-Standalone]</text>
  <text x="291" y="218" class="t">Starts Docker Compose &amp;</text>
  <text x="291" y="236" class="t">waits for healthy checks</text>

  <rect x="510" y="120" width="210" height="135" class="box"/>
  <text x="526" y="148" class="sec">STEP 3 · IMPORT</text>
  <text x="526" y="174" class="mono">.\scripts\windows\</text>
  <text x="526" y="192" class="mono">  import-workflows.ps1</text>
  <text x="526" y="218" class="t">Imports creds + 6 flows,</text>
  <text x="526" y="236" class="t">publishes 03 first, syncs DB</text>

  <rect x="745" y="120" width="210" height="135" class="box-dark"/>
  <text x="761" y="148" class="h-inv">STEP 4 · VERIFY</text>
  <text x="761" y="178" class="t-inv">.\scripts\windows\</text>
  <text x="761" y="196" class="t-inv">  verify.ps1 (11/11 PASS)</text>
  <text x="761" y="220" class="t-inv">Tests 401 auth, simulator,</text>
  <text x="761" y="238" class="t-inv">issues, digest, &amp; outbox</text>

  <rect x="980" y="120" width="180" height="135" class="box-gray"/>
  <text x="996" y="148" class="sec">STEP 5 · VIEW UI</text>
  <text x="996" y="174" class="mono">open-dashboard.ps1</text>
  <text x="996" y="202" class="t">Grafana :3002</text>
  <text x="996" y="220" class="t">Mock Hub :8100</text>
  <text x="996" y="238" class="t">n8n :8443 / :5680</text>

  <path class="edge" d="M 250 187 L 275 187"/>
  <path class="edge" d="M 485 187 L 510 187"/>
  <path class="edge" d="M 720 187 L 745 187"/>
  <path class="edge" d="M 955 187 L 980 187"/>

  <!-- Two modes comparison -->
  <rect x="40" y="295" width="545" height="290" class="zone"/>
  <text x="60" y="325" class="sec">MODE A · PROJECT 1 ATTACH (DEFAULT)</text>
  <text x="60" y="350" class="t">For users already running Project 1 (self-hosted n8n behind Caddy HTTPS).</text>
  <rect x="60" y="370" width="240" height="85" class="box"/>
  <text x="75" y="396" class="h">Existing Project 1 n8n</text>
  <text x="75" y="416" class="mono">https://localhost:8443</text>
  <text x="75" y="436" class="t">Connected to cicd_net</text>

  <rect x="325" y="370" width="240" height="85" class="box-gray"/>
  <text x="340" y="396" class="h">Project 10 Containers</text>
  <text x="340" y="416" class="t">cicd-postgres (internal)</text>
  <text x="340" y="436" class="t">mock-hub :8100 · grafana :3002</text>

  <path class="edge" d="M 300 412 L 325 412"/>
  <text x="60" y="490" class="mono">Command:  .\scripts\windows\start.ps1</text>
  <text x="60" y="515" class="t">• Zero port conflicts with Project 1 (:8443), Project 6 (:3000/:8098), Project 9 (:3001/:8099)</text>
  <text x="60" y="538" class="t">• Adds only ~182 MiB RAM on top of existing n8n container</text>
  <text x="60" y="561" class="t">• Verified live on this machine against Project 1 n8n 3.5.6</text>

  <rect x="615" y="295" width="545" height="290" class="zone"/>
  <text x="635" y="325" class="sec">MODE B · STANDALONE PROFILE (--profile standalone)</text>
  <text x="635" y="350" class="t">For Windows 11 users starting fresh with zero prior projects installed.</text>
  <rect x="635" y="370" width="240" height="85" class="box-dark"/>
  <text x="650" y="396" class="h-inv">Bundled cicd-n8n</text>
  <text x="650" y="416" class="t-inv">http://localhost:5680</text>
  <text x="650" y="436" class="t-inv">Hardened (cap_drop: ALL)</text>

  <rect x="900" y="370" width="240" height="85" class="box-gray"/>
  <text x="915" y="396" class="h">Project 10 Containers</text>
  <text x="915" y="416" class="t">cicd-postgres (internal)</text>
  <text x="915" y="436" class="t">mock-hub :8100 · grafana :3002</text>

  <path class="edge" d="M 875 412 L 900 412"/>
  <text x="635" y="490" class="mono">Command:  .\scripts\windows\start.ps1 -Standalone</text>
  <text x="635" y="515" class="t">• Self-contained 4-container Docker Compose stack (~570 MiB total RAM)</text>
  <text x="635" y="538" class="t">• Same 6 workflows, same Postgres schema, same PowerShell scripts</text>
  <text x="635" y="561" class="t">• Stop cleanly anytime via .\scripts\windows\stop.ps1 [-PurgeVolumes]</text>

  <line x1="40" y1="628" x2="1160" y2="628" stroke="#DDDDDD" stroke-width="1"/>
  <text x="40" y="652" class="sub">Prerequisites: Windows 11 (64-bit) · Docker Desktop (WSL 2 backend) · PowerShell 7+ (pwsh) · Git · 2 GB free RAM · 2 GB free disk</text>
</svg>
"""

diagrams = [
    ("n8n-cicd-workflow", WORKFLOW_SVG),
    ("system-architecture", SYSTEM_SVG),
    ("windows11-architecture", WIN11_SVG),
]

for name, svg in diagrams:
    with open(os.path.join(OUT, f"{name}.svg"), "w", encoding="utf-8") as f:
        f.write(svg.strip() + "\n")

with sync_playwright() as p:
    exe = "/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None
    browser = p.chromium.launch(executable_path=exe, headless=True, args=["--no-sandbox"])
    page = browser.new_page(viewport={"width": 1200, "height": 675}, device_scale_factor=2)
    for name, _ in diagrams:
        svg_path = os.path.join(OUT, f"{name}.svg")
        png_path = os.path.join(OUT, f"{name}.png")
        page.goto(f"file://{svg_path}")
        page.screenshot(path=png_path, full_page=False)
        print(f"Rendered {png_path} ({os.path.getsize(png_path)} bytes)")
    browser.close()
