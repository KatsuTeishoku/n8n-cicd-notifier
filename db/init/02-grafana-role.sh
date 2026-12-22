#!/usr/bin/env bash
set -euo pipefail
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB"   -v grafana_pw="$GRAFANA_DB_PASSWORD" <<'SQL'
SELECT set_config('app.grafana_pw', :'grafana_pw', false);
DO $$
DECLARE
  v_pw TEXT := current_setting('app.grafana_pw');
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'grafana_ro') THEN
    EXECUTE format('CREATE ROLE grafana_ro LOGIN PASSWORD %L', v_pw);
  ELSE
    EXECUTE format('ALTER ROLE grafana_ro WITH LOGIN PASSWORD %L', v_pw);
  END IF;
END
$$;
REVOKE ALL ON SCHEMA public FROM grafana_ro;
REVOKE ALL ON SCHEMA cicd FROM grafana_ro;
GRANT USAGE ON SCHEMA cicd TO grafana_ro;
REVOKE ALL ON ALL TABLES IN SCHEMA cicd FROM grafana_ro;
GRANT SELECT ON
  cicd.v_pipeline_runs,
  cicd.v_failure_issues,
  cicd.v_outbox_summary,
  cicd.v_repo_health,
  cicd.v_kpis
TO grafana_ro;
SQL
