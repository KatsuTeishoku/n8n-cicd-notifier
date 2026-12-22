#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"

PASS=0
FAIL=0
check() {
  local name="$1"; shift
  if "$@" >/dev/null 2>&1; then
    echo "[PASS] $name"
    PASS=$((PASS + 1))
  else
    echo "[FAIL] $name"
    FAIL=$((FAIL + 1))
  fi
}

check "cicd-postgres healthy" test "$($DK inspect cicd-postgres --format '{{.State.Health.Status}}')" = "healthy"
check "cicd-mock-hub healthy" curl -fsS "http://127.0.0.1:${MOCK_HOST_PORT}/health"
check "cicd-grafana healthy" curl -fsS "http://127.0.0.1:${GRAFANA_HOST_PORT}/api/health"
check "Grafana datasource cicd-postgres provisioned" bash -c "curl -fsS -u admin:$GRAFANA_ADMIN_PASSWORD http://127.0.0.1:${GRAFANA_HOST_PORT}/api/datasources | grep -q cicd-postgres"
check "Grafana dashboard n8n-cicd-notifier provisioned" bash -c "curl -fsS http://127.0.0.1:${GRAFANA_HOST_PORT}/api/dashboards/uid/n8n-cicd-notifier | grep -q 'n8n CI/CD Pipeline Notifier'"
check "grafana_ro blocked from cicd.notifier_config" bash -c "! $DK exec -e PGPASSWORD=$GRAFANA_DB_PASSWORD cicd-postgres psql -U grafana_ro -d $CICD_DB -c 'SELECT * FROM cicd.notifier_config;' 2>/dev/null"
check "grafana_ro can read cicd.v_kpis" $DK exec -e PGPASSWORD="$GRAFANA_DB_PASSWORD" cicd-postgres psql -U grafana_ro -d "$CICD_DB" -c "SELECT * FROM cicd.v_kpis;"
check "n8n container connected to n8n-cicd-notifier_net" bash -c "$DK inspect $N8N_CONTAINER --format '{{json .NetworkSettings.Networks}}' | grep -q n8n-cicd-notifier_net"

# Reset mock hub for deterministic smoke test
curl -fsS -X POST "http://127.0.0.1:${MOCK_HOST_PORT}/api/reset" >/dev/null

# Invalid GitHub signature -> HTTP 401
GH_BAD=$(curl -sk -o /dev/null -w '%{http_code}' -X POST "${N8N_WEBHOOK_BASE}/webhook/cicd-github"   -H "Content-Type: application/json" -H "X-Hub-Signature-256: sha256=deadbeef"   -d '{"action":"completed","repository":{"full_name":"acain/test"},"workflow_run":{"id":1,"conclusion":"success"}}')
check "GitHub invalid HMAC signature returns HTTP 401 (got $GH_BAD)" test "$GH_BAD" = "401"

# Invalid GitLab token -> HTTP 401
GL_BAD=$(curl -sk -o /dev/null -w '%{http_code}' -X POST "${N8N_WEBHOOK_BASE}/webhook/cicd-gitlab"   -H "Content-Type: application/json" -H "X-Gitlab-Token: wrong-token"   -d '{"project":{"path_with_namespace":"acain/test"},"object_attributes":{"id":1,"status":"success"}}')
check "GitLab invalid token returns HTTP 401 (got $GL_BAD)" test "$GL_BAD" = "401"

# Run authenticated demo simulator (5 signed GitHub + GitLab events)
SIM_OUT=$(curl -sk -X POST "${N8N_WEBHOOK_BASE}/webhook/cicd-simulate" -H "X-Sim-Key: ${SIM_API_KEY}" -H "Content-Type: application/json" -d '{}')
check "Demo simulator webhook accepted & fired 5 signed events" python3 -c "import json,sys; d=json.loads(sys.argv[1]); assert d.get('ok') is True and d.get('simulated')==5, d" "$SIM_OUT"

# Give dispatcher 3 seconds to drain
sleep 3

# Verify Slack + Issue Tracker received notifications and auto-closed the GitHub issue
STATE=$(curl -fsS "http://127.0.0.1:${MOCK_HOST_PORT}/api/state")
check "Mock hub received >= 5 Slack messages" python3 -c "import json,sys; d=json.loads(sys.argv[1]); assert d['stats']['slack_count']>=5, d['stats']" "$STATE"
check "Mock hub opened 2 issues (1 closed GH recovery, 1 open GL failure)" python3 -c "import json,sys; d=json.loads(sys.argv[1]); s=d['stats']; assert s['issues_total']>=2 and s['issues_closed']>=1 and s['issues_open']>=1, s" "$STATE"

# Trigger daily digest
DIGEST_OUT=$(curl -sk -X POST "${N8N_WEBHOOK_BASE}/webhook/cicd-digest" -H "X-Sim-Key: ${SIM_API_KEY}" -H "Content-Type: application/json" -d '{}')
check "Daily CI/CD digest webhook delivered to Slack" python3 -c "import json,sys; d=json.loads(sys.argv[1]); assert d.get('ok') is True, d" "$DIGEST_OUT"

# Check outbox has 0 failed items
FAILED_OB=$($DK exec cicd-postgres psql -U "$CICD_DB_USER" -d "$CICD_DB" -tAc "SELECT COUNT(*) FROM cicd.notification_outbox WHERE status='failed';")
check "Outbox has 0 permanently failed items (got $FAILED_OB)" test "$FAILED_OB" = "0"

echo "=== VERIFY SUMMARY: $PASS passed, $FAIL failed ==="
test "$FAIL" -eq 0
