-- Project 10: n8n CI/CD Pipeline Notifier (v1.0.0)
-- Core PostgreSQL 16 schema with pgcrypto HMAC-SHA256 verification and transactional outbox

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE SCHEMA IF NOT EXISTS cicd;

CREATE TABLE IF NOT EXISTS cicd.notifier_config (
  key        TEXT PRIMARY KEY,
  value      TEXT NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS cicd.pipeline_runs (
  id            BIGSERIAL PRIMARY KEY,
  provider      TEXT NOT NULL CHECK (provider IN ('github', 'gitlab')),
  delivery_id   TEXT NOT NULL UNIQUE,
  repo          TEXT NOT NULL,
  branch        TEXT NOT NULL,
  workflow_name TEXT NOT NULL,
  run_id        TEXT NOT NULL,
  commit_sha    TEXT NOT NULL DEFAULT '',
  commit_author TEXT NOT NULL DEFAULT 'unknown',
  status        TEXT NOT NULL CHECK (status IN ('success', 'failure', 'cancelled', 'running')),
  duration_sec  INT  NOT NULL DEFAULT 0,
  run_url       TEXT NOT NULL DEFAULT '',
  failed_job    TEXT NOT NULL DEFAULT '',
  error_excerpt TEXT NOT NULL DEFAULT '',
  fingerprint   TEXT NOT NULL,
  received_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_pipeline_runs_received_at ON cicd.pipeline_runs (received_at DESC);
CREATE INDEX IF NOT EXISTS idx_pipeline_runs_fp_status   ON cicd.pipeline_runs (fingerprint, status, received_at DESC);
CREATE INDEX IF NOT EXISTS idx_pipeline_runs_repo        ON cicd.pipeline_runs (repo, received_at DESC);

CREATE TABLE IF NOT EXISTS cicd.failure_issues (
  fingerprint     TEXT PRIMARY KEY,
  provider        TEXT NOT NULL CHECK (provider IN ('github', 'gitlab')),
  repo            TEXT NOT NULL,
  branch          TEXT NOT NULL,
  workflow_name   TEXT NOT NULL,
  issue_number    INT,
  issue_url       TEXT NOT NULL DEFAULT '',
  status          TEXT NOT NULL CHECK (status IN ('open', 'closed')) DEFAULT 'open',
  failure_count   INT  NOT NULL DEFAULT 1,
  first_failed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  last_failed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  resolved_at     TIMESTAMPTZ,
  last_commit_sha TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_failure_issues_status ON cicd.failure_issues (status, last_failed_at DESC);

CREATE TABLE IF NOT EXISTS cicd.notification_outbox (
  id            BIGSERIAL PRIMARY KEY,
  run_pk        BIGINT REFERENCES cicd.pipeline_runs(id) ON DELETE CASCADE,
  fingerprint   TEXT NOT NULL DEFAULT '',
  target        TEXT NOT NULL CHECK (target IN ('slack', 'github_issue', 'gitlab_issue')),
  action        TEXT NOT NULL CHECK (action IN ('notify', 'open_issue', 'comment_issue', 'close_issue')),
  payload       JSONB NOT NULL,
  status        TEXT NOT NULL CHECK (status IN ('pending', 'processing', 'delivered', 'failed')) DEFAULT 'pending',
  claimed_at    TIMESTAMPTZ,
  tries         INT  NOT NULL DEFAULT 0,
  next_retry_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  last_error    TEXT NOT NULL DEFAULT '',
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  delivered_at  TIMESTAMPTZ,
  latency_ms    DOUBLE PRECISION,
  UNIQUE (run_pk, target, action)
);

CREATE INDEX IF NOT EXISTS idx_outbox_due ON cicd.notification_outbox (status, next_retry_at, id);

-- Default config keys (overwritten by scripts/apply-config.sh)
INSERT INTO cicd.notifier_config (key, value) VALUES
  ('mode', 'mock'),
  ('mock_hub_url', 'http://cicd-mock-hub:8100'),
  ('notify_on_success', 'true'),
  ('auto_close_on_recovery', 'true'),
  ('outbox_max_tries', '40'),
  ('gitlab_base_url', 'https://gitlab.com')
ON CONFLICT (key) DO NOTHING;

-- Read-only views for Grafana (never exposes cicd.notifier_config)
CREATE OR REPLACE VIEW cicd.v_pipeline_runs AS
SELECT
  id, provider, delivery_id, repo, branch, workflow_name, run_id,
  left(commit_sha, 8) AS short_sha, commit_author, status, duration_sec,
  run_url, failed_job, error_excerpt, fingerprint, received_at
FROM cicd.pipeline_runs;

CREATE OR REPLACE VIEW cicd.v_failure_issues AS
SELECT
  fingerprint, provider, repo, branch, workflow_name, issue_number,
  issue_url, status, failure_count, first_failed_at, last_failed_at,
  resolved_at,
  CASE
    WHEN resolved_at IS NOT NULL THEN ROUND(EXTRACT(EPOCH FROM (resolved_at - first_failed_at))::numeric, 1)
    ELSE NULL
  END AS mttr_sec,
  left(last_commit_sha, 8) AS last_short_sha
FROM cicd.failure_issues;

CREATE OR REPLACE VIEW cicd.v_outbox_summary AS
SELECT
  id, run_pk, fingerprint, target, action, status, tries,
  created_at, delivered_at, latency_ms, last_error
FROM cicd.notification_outbox;

CREATE OR REPLACE VIEW cicd.v_repo_health AS
SELECT
  repo,
  workflow_name,
  provider,
  COUNT(*) AS total_runs,
  COUNT(*) FILTER (WHERE status = 'success') AS passed_runs,
  COUNT(*) FILTER (WHERE status = 'failure') AS failed_runs,
  COUNT(*) FILTER (WHERE status = 'cancelled') AS cancelled_runs,
  ROUND(
    100.0 * COUNT(*) FILTER (WHERE status = 'success') / NULLIF(COUNT(*) FILTER (WHERE status IN ('success','failure')), 0),
    1
  ) AS pass_rate_pct,
  ROUND(AVG(duration_sec)::numeric, 1) AS avg_duration_sec,
  MAX(received_at) AS last_run_at
FROM cicd.pipeline_runs
GROUP BY repo, workflow_name, provider;

CREATE OR REPLACE VIEW cicd.v_kpis AS
SELECT
  (SELECT COUNT(*) FROM cicd.pipeline_runs) AS total_runs,
  (SELECT COUNT(*) FROM cicd.pipeline_runs WHERE status = 'success') AS passed_runs,
  (SELECT COUNT(*) FROM cicd.pipeline_runs WHERE status = 'failure') AS failed_runs,
  (SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE status = 'success') / NULLIF(COUNT(*) FILTER (WHERE status IN ('success','failure')), 0), 1)
     FROM cicd.pipeline_runs) AS pass_rate_pct,
  (SELECT COUNT(*) FROM cicd.failure_issues WHERE status = 'open') AS open_issues,
  (SELECT COUNT(*) FROM cicd.failure_issues WHERE status = 'closed') AS resolved_issues,
  (SELECT ROUND(AVG(EXTRACT(EPOCH FROM (resolved_at - first_failed_at)))::numeric, 1)
     FROM cicd.failure_issues WHERE resolved_at IS NOT NULL) AS avg_mttr_sec,
  (SELECT COUNT(*) FROM cicd.notification_outbox WHERE status = 'pending') AS outbox_pending,
  (SELECT COUNT(*) FROM cicd.notification_outbox WHERE status = 'delivered') AS outbox_delivered,
  (SELECT COUNT(*) FROM cicd.notification_outbox WHERE status = 'failed') AS outbox_failed,
  (SELECT ROUND(AVG(latency_ms)::numeric, 1) FROM cicd.notification_outbox WHERE status = 'delivered' AND latency_ms IS NOT NULL) AS avg_delivery_ms;
