#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
python3 - <<'PY' | $DK exec -i cicd-postgres psql -v ON_ERROR_STOP=1 -U "$CICD_DB_USER" -d "$CICD_DB" >/dev/null
import os
env = {}
for l in open(".env", encoding="utf-8"):
    l = l.strip()
    if l and not l.startswith("#") and "=" in l:
        k, v = l.split("=", 1)
        env[k] = v

pairs = [
    ("mode", env.get("NOTIFIER_MODE", "mock")),
    ("mock_hub_url", "http://cicd-mock-hub:8100"),
    ("github_webhook_secret", env.get("GITHUB_WEBHOOK_SECRET", "")),
    ("gitlab_webhook_token", env.get("GITLAB_WEBHOOK_TOKEN", "")),
    ("slack_webhook_url", env.get("SLACK_WEBHOOK_URL", "")),
    ("github_token", env.get("GITHUB_TOKEN", "")),
    ("gitlab_token", env.get("GITLAB_TOKEN", "")),
    ("gitlab_base_url", env.get("GITLAB_BASE_URL", "https://gitlab.com")),
    ("notify_on_success", env.get("NOTIFY_ON_SUCCESS", "true")),
    ("auto_close_on_recovery", env.get("AUTO_CLOSE_ON_RECOVERY", "true")),
    ("outbox_max_tries", env.get("OUTBOX_MAX_TRIES", "40")),
]
print("BEGIN;")
for k, v in pairs:
    ks = k.replace("'", "''")
    vs = v.replace("'", "''")
    print(f"INSERT INTO cicd.notifier_config(key,value,updated_at) VALUES ('{ks}','{vs}',now()) ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value, updated_at=now();")
print("COMMIT;")
PY
echo "Synced runtime config into cicd.notifier_config."
