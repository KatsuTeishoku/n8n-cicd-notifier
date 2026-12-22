#!/usr/bin/env python3
"""Project 10: n8n CI/CD Pipeline Notifier — Live Verification & Benchmark Suite (v1.0.0)"""

import concurrent.futures
import hashlib
import hmac
import json
import os
import ssl
import statistics
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PHT = timezone(timedelta(hours=8))

env = {}
with open(os.path.join(ROOT, ".env"), encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            env[k] = v

BASE = env.get("N8N_WEBHOOK_BASE", "https://localhost:8443").rstrip("/")
MOCK = f"http://127.0.0.1:{env.get('MOCK_HOST_PORT', '8100')}"
GH_SECRET = env["GITHUB_WEBHOOK_SECRET"]
GL_TOKEN = env["GITLAB_WEBHOOK_TOKEN"]
DB_USER = env.get("CICD_DB_USER", "cicdadmin")
DB_NAME = env.get("CICD_DB", "cicdnotifier")

SSL_CTX = ssl._create_unverified_context()


def dk_cmd(*args):
    base = ["docker"]
    try:
        subprocess.run(["docker", "info"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        base = ["sudo", "docker"]
    return subprocess.check_output(base + list(args), text=True).strip()


def psql(sql: str) -> str:
    return dk_cmd("exec", "cicd-postgres", "psql", "-U", DB_USER, "-d", DB_NAME, "-tAc", sql)


def http_req(url: str, method: str = "GET", headers=None, body: bytes = None, timeout: int = 15):
    req = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, context=SSL_CTX, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            ms = (time.perf_counter() - t0) * 1000.0
            return resp.status, raw, ms
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        ms = (time.perf_counter() - t0) * 1000.0
        return e.code, raw, ms


def send_gh(delivery_id: str, repo: str, branch: str, wf: str, conclusion: str, run_id: int,
            failed_job: str = "", error_excerpt: str = "", sig_override=None):
    payload = {
        "action": "completed",
        "repository": {"full_name": repo},
        "workflow_run": {
            "id": run_id,
            "name": wf,
            "head_branch": branch,
            "head_sha": hashlib.sha1(f"{repo}:{run_id}".encode()).hexdigest()[:16],
            "status": "completed",
            "conclusion": conclusion,
            "duration_sec": 35 + (run_id % 60),
            "html_url": f"https://github.com/{repo}/actions/runs/{run_id}",
            "triggering_actor": {"login": "jhaycee"},
            "failed_job": failed_job,
            "error_excerpt": error_excerpt,
        },
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    sig = "sha256=" + hmac.new(GH_SECRET.encode(), raw, hashlib.sha256).hexdigest()
    hdrs = {
        "Content-Type": "application/json",
        "X-GitHub-Event": "workflow_run",
        "X-GitHub-Delivery": delivery_id,
    }
    if sig_override is None:
        hdrs["X-Hub-Signature-256"] = sig
    elif sig_override != "":
        hdrs["X-Hub-Signature-256"] = sig_override
    return http_req(f"{BASE}/webhook/cicd-github", "POST", hdrs, raw)


def send_gl(delivery_id: str, repo: str, branch: str, wf: str, status: str, pipe_id: int,
            failed_job: str = "", error_excerpt: str = "", token_override=None):
    payload = {
        "object_kind": "pipeline",
        "workflow_name": wf,
        "project": {"path_with_namespace": repo, "web_url": f"https://gitlab.com/{repo}"},
        "user": {"username": "jhaycee"},
        "object_attributes": {
            "id": pipe_id,
            "ref": branch,
            "status": status,
            "duration": 40 + (pipe_id % 50),
            "sha": hashlib.sha1(f"{repo}:{pipe_id}".encode()).hexdigest()[:16],
        },
        "builds": ([{"name": failed_job or "test", "status": "failed", "failure_reason": error_excerpt or "script_failure"}] if status == "failed" else []),
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    hdrs = {
        "Content-Type": "application/json",
        "X-Gitlab-Event": "Pipeline Hook",
        "X-Gitlab-Event-UUID": delivery_id,
    }
    if token_override is None:
        hdrs["X-Gitlab-Token"] = GL_TOKEN
    elif token_override != "":
        hdrs["X-Gitlab-Token"] = token_override
    return http_req(f"{BASE}/webhook/cicd-gitlab", "POST", hdrs, raw)


def wait_outbox_empty(timeout_s: int = 35):
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        pending = int(psql("SELECT COUNT(*) FROM cicd.notification_outbox WHERE status IN ('pending','processing');"))
        if pending == 0:
            return True, round(time.time() - t0, 2)
        time.sleep(0.5)
    return False, round(time.time() - t0, 2)


def percentile(vals, p):
    if not vals:
        return 0.0
    s = sorted(vals)
    k = (len(s) - 1) * (p / 100.0)
    f = int(k)
    c = min(f + 1, len(s) - 1)
    return round(s[f] + (s[c] - s[f]) * (k - f), 2)


def main():
    print("Resetting DB & mock hub for clean benchmark run...")
    psql("TRUNCATE cicd.notification_outbox, cicd.failure_issues, cicd.pipeline_runs RESTART IDENTITY CASCADE;")
    http_req(f"{MOCK}/api/reset", "POST", {"Content-Type": "application/json"}, b"{}")

    results = {
        "timestamp_pht": datetime.now(PHT).strftime("%Y-%m-%d %H:%M:%S PHT"),
        "signature_tests": {},
        "idempotency_test": {},
        "issue_lifecycle_test": {},
        "load_test": {},
        "outage_recovery_test": {},
        "container_stats": [],
    }

    # --- TEST A: Signature & Token Verification ---
    print("Running Test A: Signature & token verification...")
    gh_ok_c, _, _ = send_gh("auth-gh-valid", "acain/auth-check", "main", "Auth CI", "success", 1001)
    gh_bad_c, _, _ = send_gh("auth-gh-bad", "acain/auth-check", "main", "Auth CI", "success", 1002, sig_override="sha256=" + "0"*64)
    gh_miss_c, _, _ = send_gh("auth-gh-miss", "acain/auth-check", "main", "Auth CI", "success", 1003, sig_override="")
    gl_ok_c, _, _ = send_gl("auth-gl-valid", "acain/auth-check", "main", "Auth CI", "success", 1004)
    gl_bad_c, _, _ = send_gl("auth-gl-bad", "acain/auth-check", "main", "Auth CI", "success", 1005, token_override="wrong-secret")
    gl_miss_c, _, _ = send_gl("auth-gl-miss", "acain/auth-check", "main", "Auth CI", "success", 1006, token_override="")
    results["signature_tests"] = {
        "github_valid_http": gh_ok_c,
        "github_tampered_http": gh_bad_c,
        "github_missing_http": gh_miss_c,
        "gitlab_valid_http": gl_ok_c,
        "gitlab_wrong_http": gl_bad_c,
        "gitlab_missing_http": gl_miss_c,
        "all_passed": (gh_ok_c == 200 and gh_bad_c == 401 and gh_miss_c == 401 and gl_ok_c == 200 and gl_bad_c == 401 and gl_miss_c == 401),
    }
    assert results["signature_tests"]["all_passed"], results["signature_tests"]

    # --- TEST B: Webhook Idempotency ---
    print("Running Test B: Webhook idempotency (5 replays)...")
    wait_outbox_empty(10)
    runs_before = int(psql("SELECT COUNT(*) FROM cicd.pipeline_runs;"))
    dup_flags = []
    for _ in range(5):
        c, raw, _ = send_gh("auth-gh-valid", "acain/auth-check", "main", "Auth CI", "success", 1001)
        j = json.loads(raw)
        dup_flags.append(bool(j.get("duplicate")))
    runs_after = int(psql("SELECT COUNT(*) FROM cicd.pipeline_runs;"))
    results["idempotency_test"] = {
        "replays_sent": 5,
        "all_marked_duplicate": all(dup_flags),
        "extra_db_rows": runs_after - runs_before,
        "passed": all(dup_flags) and (runs_after == runs_before),
    }
    assert results["idempotency_test"]["passed"], results["idempotency_test"]

    # --- TEST C: Issue Lifecycle & Dedupe (1 open + 10 repeats + 1 recovery) ---
    print("Running Test C: Failure issue lifecycle & dedupe (11 failures -> 1 issue -> auto-close)...")
    http_req(f"{MOCK}/api/reset", "POST", {"Content-Type": "application/json"}, b"{}")
    actions = []
    for i in range(11):
        c, raw, _ = send_gh(
            f"life-fail-{i}", "acain/checkout-svc", "main", "Checkout CI", "failure", 2000 + i,
            failed_job="e2e-checkout", error_excerpt=f"AssertionError: cart total mismatch #{i}"
        )
        assert c == 200, raw
        actions.append(json.loads(raw).get("issue_action"))
    c, raw, _ = send_gh("life-recover", "acain/checkout-svc", "main", "Checkout CI", "success", 2099)
    assert c == 200, raw
    actions.append(json.loads(raw).get("issue_action"))
    drained, _ = wait_outbox_empty(20)
    _, st_raw, _ = http_req(f"{MOCK}/api/state")
    st = json.loads(st_raw)
    iss_list = [x for x in st["issues"] if x["repo"] == "acain/checkout-svc"]
    results["issue_lifecycle_test"] = {
        "failures_sent": 11,
        "recovery_sent": 1,
        "first_action": actions[0],
        "repeat_actions_all_comment": all(a == "comment_issue" for a in actions[1:11]),
        "recovery_action": actions[11],
        "issues_created": len(iss_list),
        "issue_final_state": iss_list[0]["state"] if iss_list else "missing",
        "issue_comments_count": len(iss_list[0]["comments"]) if iss_list else 0,
        "dedupe_noise_reduction_pct": round(100.0 * (11 - len(iss_list)) / 11.0, 1),
        "outbox_drained": drained,
        "passed": (len(iss_list) == 1 and iss_list[0]["state"] == "closed" and len(iss_list[0]["comments"]) == 11),
    }
    assert results["issue_lifecycle_test"]["passed"], results["issue_lifecycle_test"]

    # --- TEST D: Mixed 120-event Load Test (60 GitHub + 60 GitLab) ---
    print("Running Test D: 120-event mixed GitHub Actions & GitLab CI load test...")
    psql("TRUNCATE cicd.notification_outbox, cicd.failure_issues, cicd.pipeline_runs RESTART IDENTITY CASCADE;")
    http_req(f"{MOCK}/api/reset", "POST", {"Content-Type": "application/json"}, b"{}")

    repos = [
        ("github", "acain/payments-api", "main", "Build & Test"),
        ("github", "acain/web-portal", "main", "Frontend CI"),
        ("github", "acain/ml-worker", "develop", "Model Lint & Test"),
        ("gitlab", "acain/edge-gateway", "main", "Docker Build"),
        ("gitlab", "acain/auth-service", "release", "Security & Unit"),
        ("gitlab", "acain/data-pipeline", "main", "ETL Integration"),
    ]
    tasks = []
    for idx in range(120):
        prov, repo, br, wf = repos[idx % len(repos)]
        seq = idx // len(repos)  # 0..19 per repo
        # Realistic pattern: pass, 5 failures, recover, pass, 3 failures, recover, cancelled, pass...
        if seq in (1, 2, 3, 4, 5, 10, 11, 12):
            st_val = "failure" if prov == "github" else "failed"
        elif seq == 15:
            st_val = "cancelled" if prov == "github" else "canceled"
        else:
            st_val = "success"
        tasks.append((idx, prov, repo, br, wf, st_val))

    http_ms = []
    db_ms = []
    ok_cnt = 0

    def run_one(t):
        idx, prov, repo, br, wf, st_val = t
        if prov == "github":
            c, raw, ms = send_gh(f"load-gh-{idx}", repo, br, wf, st_val, 5000 + idx,
                                 failed_job=("test-suite" if st_val == "failure" else ""),
                                 error_excerpt=("Exit code 1 in pytest" if st_val == "failure" else ""))
        else:
            c, raw, ms = send_gl(f"load-gl-{idx}", repo, br, wf, st_val, 6000 + idx,
                                 failed_job=("build-job" if st_val == "failed" else ""),
                                 error_excerpt=("Runner build failed" if st_val == "failed" else ""))
        j = json.loads(raw) if raw.startswith("{") else {}
        return c, ms, j

    t_start = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        for c, ms, j in ex.map(run_one, tasks):
            http_ms.append(ms)
            if c == 200 and j.get("ok"):
                ok_cnt += 1
                if "db_ms" in j:
                    db_ms.append(float(j["db_ms"]))
    elapsed = time.perf_counter() - t_start
    drained, drain_s = wait_outbox_empty(45)

    total_runs = int(psql("SELECT COUNT(*) FROM cicd.pipeline_runs;"))
    fail_runs = int(psql("SELECT COUNT(*) FROM cicd.pipeline_runs WHERE status='failure';"))
    ob_deliv = int(psql("SELECT COUNT(*) FROM cicd.notification_outbox WHERE status='delivered';"))
    ob_fail = int(psql("SELECT COUNT(*) FROM cicd.notification_outbox WHERE status='failed';"))
    ob_pend = int(psql("SELECT COUNT(*) FROM cicd.notification_outbox WHERE status IN ('pending','processing');"))
    _, st_raw, _ = http_req(f"{MOCK}/api/state")
    st_load = json.loads(st_raw)["stats"]
    issues_opened = st_load["issues_total"]
    dedupe_pct = round(100.0 * (fail_runs - issues_opened) / fail_runs, 1) if fail_runs else 0.0

    results["load_test"] = {
        "events_sent": 120,
        "github_events": 60,
        "gitlab_events": 60,
        "http_200_count": ok_cnt,
        "db_rows_captured": total_runs,
        "capture_rate_pct": round(100.0 * total_runs / 120.0, 1),
        "elapsed_sec": round(elapsed, 2),
        "throughput_events_per_sec": round(120.0 / elapsed, 2),
        "http_latency_ms": {
            "p50": percentile(http_ms, 50),
            "p95": percentile(http_ms, 95),
            "mean": round(statistics.mean(http_ms), 2),
            "max": round(max(http_ms), 2),
        },
        "db_write_ms": {
            "p50": percentile(db_ms, 50),
            "p95": percentile(db_ms, 95),
            "mean": round(statistics.mean(db_ms), 2),
        },
        "failure_events": fail_runs,
        "issues_opened_total": issues_opened,
        "issue_dedupe_reduction_pct": dedupe_pct,
        "outbox_delivered": ob_deliv,
        "outbox_pending": ob_pend,
        "outbox_failed": ob_fail,
        "outbox_drain_sec": drain_s,
        "mock_hub_stats": st_load,
    }
    assert total_runs == 120 and ob_fail == 0 and ob_pend == 0, results["load_test"]

    # --- TEST E: HTTP 503 Outage Recovery via 15s Watchdog ---
    print("Running Test E: HTTP 503 outage recovery via 15s watchdog...")
    slack_before = st_load["slack_count"]
    issues_before = st_load["issues_total"]
    http_req(f"{MOCK}/fault", "POST", {"Content-Type": "application/json"}, json.dumps({"channel": "slack", "status": 503}).encode())
    http_req(f"{MOCK}/fault", "POST", {"Content-Type": "application/json"}, json.dumps({"channel": "github", "status": 503}).encode())

    c, raw, _ = send_gh("outage-gh-1", "acain/outage-repo", "main", "Deploy Prod", "failure", 9001,
                        failed_job="deploy-k8s", error_excerpt="ImagePullBackOff on prod cluster")
    assert c == 200, raw
    time.sleep(3)
    pend_during = int(psql("SELECT COUNT(*) FROM cicd.notification_outbox WHERE status IN ('pending','processing');"))
    _, st_mid_raw, _ = http_req(f"{MOCK}/api/state")
    fault_hits = json.loads(st_mid_raw)["stats"]["fault_hits"]

    # Clear 503 faults and wait for 15s scheduled watchdog (no manual trigger!)
    http_req(f"{MOCK}/fault", "POST", {"Content-Type": "application/json"}, json.dumps({"channel": "slack", "status": 0}).encode())
    http_req(f"{MOCK}/fault", "POST", {"Content-Type": "application/json"}, json.dumps({"channel": "github", "status": 0}).encode())
    t_rec0 = time.time()
    rec_ok, rec_s = wait_outbox_empty(30)
    _, st_after_raw, _ = http_req(f"{MOCK}/api/state")
    st_after = json.loads(st_after_raw)["stats"]
    slack_delta = st_after["slack_count"] - slack_before
    issues_delta = st_after["issues_total"] - issues_before

    results["outage_recovery_test"] = {
        "pending_during_503": pend_during,
        "fault_hits_observed": fault_hits,
        "watchdog_recovered": rec_ok,
        "recovery_sec": rec_s,
        "slack_delivered_after_recovery": slack_delta,
        "issues_opened_after_recovery": issues_delta,
        "duplicate_sends": max(0, slack_delta - 1) + max(0, issues_delta - 1),
        "passed": (pend_during == 2 and rec_ok and slack_delta == 1 and issues_delta == 1),
    }
    assert results["outage_recovery_test"]["passed"], results["outage_recovery_test"]

    # --- TEST F: Container Resource Footprint ---
    print("Capturing container RAM stats...")
    stats_out = dk_cmd("stats", "--no-stream", "--format", "{{.Name}}	{{.CPUPerc}}	{{.MemUsage}}	{{.MemPerc}}",
                       "cicd-postgres", "cicd-mock-hub", "cicd-grafana", "n8n")
    with open(os.path.join(ROOT, "test-evidence/docker-stats.txt"), "w", encoding="utf-8") as f:
        f.write(stats_out + "\n")
    for line in stats_out.splitlines():
        parts = line.split("	")
        if len(parts) == 4:
            results["container_stats"].append({
                "name": parts[0], "cpu": parts[1], "mem_usage": parts[2], "mem_pct": parts[3]
            })

    out_path = os.path.join(ROOT, "test-evidence/benchmark-results.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"Saved full benchmark evidence to {out_path}")
    print(json.dumps({
        "signature_all_passed": results["signature_tests"]["all_passed"],
        "idempotency_passed": results["idempotency_test"]["passed"],
        "lifecycle_passed": results["issue_lifecycle_test"]["passed"],
        "load_capture": f"{total_runs}/120 ({results['load_test']['capture_rate_pct']}%)",
        "throughput_eps": results["load_test"]["throughput_events_per_sec"],
        "http_p50_p95_ms": [results["load_test"]["http_latency_ms"]["p50"], results["load_test"]["http_latency_ms"]["p95"]],
        "db_p50_p95_ms": [results["load_test"]["db_write_ms"]["p50"], results["load_test"]["db_write_ms"]["p95"]],
        "issue_dedupe_pct": dedupe_pct,
        "outage_recovered": results["outage_recovery_test"]["passed"],
        "recovery_sec": rec_s,
    }, indent=2))


if __name__ == "__main__":
    main()
