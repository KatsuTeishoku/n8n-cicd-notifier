#!/usr/bin/env python3
"""Project 10: n8n CI/CD Pipeline Notifier — Local Mock Hub (v1.0.0)
Provides:
  - Live monochrome Slack Channel + GitHub/GitLab Issue Tracker UI (GET /)
  - Mock Slack Incoming Webhook (POST /mock/slack)
  - Mock GitHub Issues API (POST /mock/github/issues)
  - Mock GitLab Issues API (POST /mock/gitlab/issues)
  - HTTP 503 fault injection per channel (POST /fault)
  - Signed webhook payload generator (POST /simulate)
"""

import hashlib
import hmac
import html
import json
import os
import threading
import time
from datetime import datetime, timezone, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

PORT = int(os.environ.get("MOCK_PORT", "8100"))
STATE_FILE = "/data/state.json"
PHT = timezone(timedelta(hours=8))

LOCK = threading.Lock()
STATE = {
    "next_issue_number": 1,
    "slack_messages": [],
    "issues": [],
    "faults": {"slack": {"status": 0, "remaining": 0}, "github": {"status": 0, "remaining": 0}, "gitlab": {"status": 0, "remaining": 0}},
    "fault_hits": {"slack": 0, "github": 0, "gitlab": 0},
}


def now_pht() -> str:
    return datetime.now(PHT).strftime("%Y-%m-%d %H:%M:%S PHT")


def load_state() -> None:
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict) and "slack_messages" in data:
                STATE.update(data)
        except Exception:
            pass


def save_state() -> None:
    try:
        os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
        tmp = STATE_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(STATE, f)
        os.replace(tmp, STATE_FILE)
    except Exception:
        pass


def check_fault(channel: str):
    f = STATE["faults"].get(channel, {"status": 0, "remaining": 0})
    status = int(f.get("status", 0))
    if status >= 400:
        rem = int(f.get("remaining", 0))
        STATE["fault_hits"][channel] = STATE["fault_hits"].get(channel, 0) + 1
        if rem > 0:
            f["remaining"] = rem - 1
            if f["remaining"] == 0:
                f["status"] = 0
        save_state()
        return status
    return 0


def find_issue(provider: str, issue_number, fingerprint: str):
    if issue_number is not None:
        for iss in reversed(STATE["issues"]):
            if iss["provider"] == provider and iss["number"] == int(issue_number):
                return iss
    if fingerprint:
        for iss in reversed(STATE["issues"]):
            if iss["provider"] == provider and iss["fingerprint"] == fingerprint:
                return iss
    return None


def render_html() -> str:
    with LOCK:
        msgs = list(reversed(STATE["slack_messages"][-40:]))
        issues = list(reversed(STATE["issues"][-30:]))
        open_cnt = sum(1 for i in STATE["issues"] if i["state"] == "open")
        closed_cnt = sum(1 for i in STATE["issues"] if i["state"] == "closed")
        comment_cnt = sum(len(i.get("comments", [])) for i in STATE["issues"])
        active_faults = [f"{k}:{v['status']}" for k, v in STATE["faults"].items() if int(v.get("status", 0)) >= 400]

    msg_rows = []
    for m in msgs:
        etype = html.escape(str(m.get("event_type", "info")).upper())
        badge_cls = "badge-dark" if "FAIL" in etype else ("badge-mid" if "RECOVER" in etype else "badge-light")
        msg_rows.append(
            f'<div class="card">'
            f'<div class="card-head"><span class="badge {badge_cls}">{etype}</span>'
            f'<span class="mono">{html.escape(str(m.get("repo", "")))}</span>'
            f'<span class="muted">{html.escape(str(m.get("ts", "")))}</span></div>'
            f'<div class="card-body">{html.escape(str(m.get("text", "")))}</div>'
            f'</div>'
        )
    if not msg_rows:
        msg_rows.append('<div class="empty">No Slack notifications yet. Send a signed webhook or run the demo simulator.</div>')

    iss_rows = []
    for iss in issues:
        st = iss["state"].upper()
        st_cls = "badge-dark" if st == "OPEN" else "badge-light"
        prov = html.escape(iss["provider"].upper())
        comments_html = ""
        for c in iss.get("comments", [])[-5:]:
            comments_html += f'<div class="comment"><span class="muted">{html.escape(c["ts"])}</span> — {html.escape(c["body"])}</div>'
        iss_rows.append(
            f'<div class="card">'
            f'<div class="card-head"><span class="badge {st_cls}">{st}</span>'
            f'<span class="badge badge-outline">{prov} #{iss["number"]}</span>'
            f'<span class="mono">{html.escape(iss["repo"])} ({html.escape(iss["branch"])})</span></div>'
            f'<div class="card-title">{html.escape(iss["title"])}</div>'
            f'<div class="meta">Workflow: <strong>{html.escape(iss["workflow"])}</strong> · '
            f'Fingerprint: <code>{html.escape(iss["fingerprint"])}</code> · '
            f'Comments: <strong>{len(iss.get("comments", []))}</strong> · '
            f'Opened: {html.escape(iss["created_at"])}'
            f'{(" · Closed: " + html.escape(iss["closed_at"])) if iss.get("closed_at") else ""}</div>'
            f'{comments_html}'
            f'</div>'
        )
    if not iss_rows:
        iss_rows.append('<div class="empty">No failure issues tracked yet.</div>')

    fault_label = ", ".join(active_faults) if active_faults else "None (healthy)"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>n8n CI/CD Notifier — Slack &amp; Issue Tracker Hub</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #FFFFFF; color: #111111; }}
  header {{ border-bottom: 2px solid #111111; padding: 16px 24px; display: flex; justify-content: space-between; align-items: baseline; }}
  h1 {{ margin: 0; font-size: 20px; font-weight: 700; letter-spacing: -0.02em; }}
  .sub {{ font-size: 13px; color: #555555; }}
  .kpis {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 12px; padding: 16px 24px; border-bottom: 1px solid #E5E5E5; background: #FAFAFA; }}
  .kpi {{ border: 1px solid #D4D4D4; background: #FFFFFF; padding: 12px 14px; }}
  .kpi-val {{ font-size: 24px; font-weight: 700; color: #111111; }}
  .kpi-lbl {{ font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em; color: #555555; margin-top: 2px; }}
  .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; padding: 20px 24px; }}
  h2 {{ margin: 0 0 12px 0; font-size: 14px; text-transform: uppercase; letter-spacing: 0.08em; border-bottom: 1px solid #111111; padding-bottom: 6px; }}
  .card {{ border: 1px solid #D4D4D4; padding: 12px 14px; margin-bottom: 10px; background: #FFFFFF; }}
  .card-head {{ display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin-bottom: 6px; font-size: 12px; }}
  .card-title {{ font-weight: 700; font-size: 14px; margin-bottom: 4px; }}
  .card-body {{ font-size: 13px; white-space: pre-wrap; line-height: 1.45; color: #222222; }}
  .meta {{ font-size: 12px; color: #444444; margin-bottom: 6px; }}
  .comment {{ font-size: 12px; border-left: 2px solid #888888; padding-left: 8px; margin-top: 4px; color: #333333; }}
  .badge {{ display: inline-block; padding: 2px 7px; font-size: 11px; font-weight: 700; letter-spacing: 0.04em; border: 1px solid #111111; }}
  .badge-dark {{ background: #111111; color: #FFFFFF; }}
  .badge-mid {{ background: #555555; color: #FFFFFF; border-color: #555555; }}
  .badge-light {{ background: #F0F0F0; color: #111111; }}
  .badge-outline {{ background: #FFFFFF; color: #111111; }}
  .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; }}
  .muted {{ color: #666666; margin-left: auto; font-size: 11px; }}
  .empty {{ padding: 20px; border: 1px dashed #CCCCCC; color: #666666; font-size: 13px; }}
  code {{ background: #F2F2F2; padding: 1px 4px; font-size: 11px; }}
</style>
</head>
<body>
<header>
  <div>
    <h1>n8n CI/CD Pipeline Notifier — Mock Slack &amp; Issue Tracker Hub</h1>
    <div class="sub">Project 10 (v1.0.0) · Loopback local receiver for Slack Incoming Webhooks, GitHub Issues API &amp; GitLab Issues API</div>
  </div>
  <div class="sub">Updated: {now_pht()}</div>
</header>
<section class="kpis">
  <div class="kpi"><div class="kpi-val">{len(STATE["slack_messages"])}</div><div class="kpi-lbl">Slack Messages</div></div>
  <div class="kpi"><div class="kpi-val">{open_cnt}</div><div class="kpi-lbl">Open Failure Issues</div></div>
  <div class="kpi"><div class="kpi-val">{closed_cnt}</div><div class="kpi-lbl">Auto-Closed Issues</div></div>
  <div class="kpi"><div class="kpi-val">{comment_cnt}</div><div class="kpi-lbl">Issue Comments</div></div>
  <div class="kpi"><div class="kpi-val" style="font-size:15px;padding-top:6px;">{html.escape(fault_label)}</div><div class="kpi-lbl">Fault Injection</div></div>
</section>
<main class="grid">
  <section>
    <h2>Slack #ci-cd-alerts ({len(STATE["slack_messages"])})</h2>
    {"".join(msg_rows)}
  </section>
  <section>
    <h2>GitHub &amp; GitLab Failure Issues ({len(STATE["issues"])})</h2>
    {"".join(iss_rows)}
  </section>
</main>
</body>
</html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send(self, code: int, body, ctype: str = "application/json"):
        raw = body.encode("utf-8") if isinstance(body, str) else json.dumps(body).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self):
        n = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(n) if n > 0 else b"{}"
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return {}

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/health":
            self._send(200, {"ok": True, "service": "cicd-mock-hub"})
        elif path == "/api/state":
            with LOCK:
                self._send(200, {
                    "stats": {
                        "slack_count": len(STATE["slack_messages"]),
                        "issues_total": len(STATE["issues"]),
                        "issues_open": sum(1 for i in STATE["issues"] if i["state"] == "open"),
                        "issues_closed": sum(1 for i in STATE["issues"] if i["state"] == "closed"),
                        "comments_total": sum(len(i.get("comments", [])) for i in STATE["issues"]),
                        "fault_hits": dict(STATE["fault_hits"]),
                    },
                    "faults": STATE["faults"],
                    "slack_messages": STATE["slack_messages"][-100:],
                    "issues": STATE["issues"][-100:],
                })
        elif path == "/":
            self._send(200, render_html(), "text/html; charset=utf-8")
        else:
            self._send(404, {"error": "not_found"})

    def do_POST(self):
        path = urlparse(self.path).path
        body = self._read_json()

        if path == "/api/reset":
            with LOCK:
                STATE["next_issue_number"] = 1
                STATE["slack_messages"] = []
                STATE["issues"] = []
                STATE["faults"] = {
                    "slack": {"status": 0, "remaining": 0},
                    "github": {"status": 0, "remaining": 0},
                    "gitlab": {"status": 0, "remaining": 0},
                }
                STATE["fault_hits"] = {"slack": 0, "github": 0, "gitlab": 0}
                save_state()
            self._send(200, {"ok": True, "reset": True})
            return

        if path == "/fault":
            ch = str(body.get("channel", "")).lower()
            st = int(body.get("status", 0))
            cnt = int(body.get("count", 0))
            if ch not in ("slack", "github", "gitlab"):
                self._send(400, {"error": "invalid_channel"})
                return
            with LOCK:
                STATE["faults"][ch] = {"status": st, "remaining": cnt}
                save_state()
            self._send(200, {"ok": True, "channel": ch, "status": st, "count": cnt})
            return

        if path == "/mock/slack":
            with LOCK:
                fault = check_fault("slack")
                if fault:
                    self._send(fault, {"ok": False, "error": f"injected_http_{fault}"})
                    return
                msg = {
                    "id": len(STATE["slack_messages"]) + 1,
                    "ts": now_pht(),
                    "event_type": body.get("event_type", "notify"),
                    "repo": body.get("repo", ""),
                    "workflow": body.get("workflow_name", ""),
                    "fingerprint": body.get("fingerprint", ""),
                    "text": body.get("text", ""),
                }
                STATE["slack_messages"].append(msg)
                save_state()
            self._send(200, {"ok": True, "id": msg["id"], "ts": msg["ts"]})
            return

        if path in ("/mock/github/issues", "/mock/gitlab/issues"):
            provider = "github" if "github" in path else "gitlab"
            with LOCK:
                fault = check_fault(provider)
                if fault:
                    self._send(fault, {"ok": False, "error": f"injected_http_{fault}"})
                    return
                action = str(body.get("action", "open_issue"))
                fp = str(body.get("fingerprint", ""))
                issue_num = body.get("issue_number")
                repo = str(body.get("repo", "unknown/repo"))

                if action == "open_issue":
                    num = STATE["next_issue_number"]
                    STATE["next_issue_number"] += 1
                    url = f"http://127.0.0.1:{PORT}/#issue-{num}"
                    iss = {
                        "number": num,
                        "provider": provider,
                        "repo": repo,
                        "branch": str(body.get("branch", "main")),
                        "workflow": str(body.get("workflow_name", "CI")),
                        "fingerprint": fp,
                        "title": str(body.get("title", f"[CI Failure] {repo}")),
                        "body": str(body.get("body", "")),
                        "state": "open",
                        "url": url,
                        "created_at": now_pht(),
                        "closed_at": None,
                        "comments": [],
                    }
                    STATE["issues"].append(iss)
                    save_state()
                    self._send(201, {"ok": True, "number": num, "iid": num, "html_url": url, "web_url": url, "state": "open"})
                    return

                iss = find_issue(provider, issue_num, fp)
                if iss is None:
                    # Fallback create if missing
                    num = STATE["next_issue_number"]
                    STATE["next_issue_number"] += 1
                    url = f"http://127.0.0.1:{PORT}/#issue-{num}"
                    iss = {
                        "number": num, "provider": provider, "repo": repo,
                        "branch": str(body.get("branch", "main")),
                        "workflow": str(body.get("workflow_name", "CI")),
                        "fingerprint": fp, "title": str(body.get("title", f"[CI Failure] {repo}")),
                        "body": "", "state": "open", "url": url, "created_at": now_pht(),
                        "closed_at": None, "comments": [],
                    }
                    STATE["issues"].append(iss)

                comment_text = str(body.get("comment", body.get("body", "")))
                if comment_text:
                    iss["comments"].append({"ts": now_pht(), "body": comment_text})
                if action == "close_issue":
                    iss["state"] = "closed"
                    iss["closed_at"] = now_pht()
                save_state()
                self._send(200, {"ok": True, "number": iss["number"], "iid": iss["number"], "html_url": iss["url"], "state": iss["state"], "comments": len(iss["comments"])})
                return

        if path == "/simulate":
            provider = str(body.get("provider", "github")).lower()
            secret = str(body.get("secret", ""))
            payload = body.get("payload", {})
            raw_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8")
            headers = {"Content-Type": "application/json"}
            if provider == "github":
                sig = "sha256=" + hmac.new(secret.encode("utf-8"), raw_bytes, hashlib.sha256).hexdigest()
                headers["X-Hub-Signature-256"] = sig
                headers["X-GitHub-Event"] = "workflow_run"
                headers["X-GitHub-Delivery"] = str(body.get("delivery_id", f"sim-{int(time.time()*1000)}"))
            else:
                headers["X-Gitlab-Token"] = secret
                headers["X-Gitlab-Event"] = "Pipeline Hook"
            self._send(200, {"ok": True, "headers": headers, "raw_body": raw_bytes.decode("utf-8")})
            return

        self._send(404, {"error": "not_found"})


if __name__ == "__main__":
    load_state()
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"cicd-mock-hub listening on :{PORT}", flush=True)
    srv.serve_forever()
