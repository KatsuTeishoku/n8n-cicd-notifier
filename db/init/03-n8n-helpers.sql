-- Project 10: Atomic n8n helpers (pgcrypto HMAC-SHA256 verification, idempotent ingest, issue lifecycle, outbox)

CREATE OR REPLACE FUNCTION cicd.cfg(p_key TEXT, p_default TEXT DEFAULT '')
RETURNS TEXT LANGUAGE sql STABLE AS $$
  SELECT COALESCE((SELECT value FROM cicd.notifier_config WHERE key = p_key), p_default);
$$;

CREATE OR REPLACE FUNCTION cicd.b64_to_jsonb(p_b64 TEXT)
RETURNS JSONB LANGUAGE plpgsql IMMUTABLE AS $$
BEGIN
  IF p_b64 IS NULL OR p_b64 = '' OR p_b64 = '__noop__' THEN
    RETURN NULL;
  END IF;
  RETURN convert_from(decode(p_b64, 'base64'), 'UTF8')::jsonb;
END;
$$;

CREATE OR REPLACE FUNCTION cicd.const_time_eq(a TEXT, b TEXT)
RETURNS BOOLEAN LANGUAGE plpgsql IMMUTABLE AS $$
DECLARE
  ba BYTEA;
  bb BYTEA;
  la INT;
  lb INT;
  i  INT;
  diff INT := 0;
BEGIN
  IF a IS NULL OR b IS NULL THEN
    RETURN FALSE;
  END IF;
  ba := convert_to(a, 'UTF8');
  bb := convert_to(b, 'UTF8');
  la := octet_length(ba);
  lb := octet_length(bb);
  IF la <> lb OR la = 0 THEN
    RETURN FALSE;
  END IF;
  FOR i IN 0..(la - 1) LOOP
    diff := diff | (get_byte(ba, i) # get_byte(bb, i));
  END LOOP;
  RETURN diff = 0;
END;
$$;

CREATE OR REPLACE FUNCTION cicd.verify_github_sig(p_raw_b64 TEXT, p_sig_header TEXT)
RETURNS BOOLEAN LANGUAGE plpgsql STABLE AS $$
DECLARE
  v_secret   TEXT := cicd.cfg('github_webhook_secret', '');
  v_expected TEXT;
BEGIN
  IF v_secret = '' OR p_raw_b64 IS NULL OR p_raw_b64 = '' OR p_sig_header IS NULL OR p_sig_header = '' THEN
    RETURN FALSE;
  END IF;
  v_expected := 'sha256=' || encode(hmac(decode(p_raw_b64, 'base64'), convert_to(v_secret, 'UTF8'), 'sha256'), 'hex');
  RETURN cicd.const_time_eq(lower(p_sig_header), lower(v_expected));
END;
$$;

CREATE OR REPLACE FUNCTION cicd.verify_gitlab_token(p_token TEXT)
RETURNS BOOLEAN LANGUAGE plpgsql STABLE AS $$
DECLARE
  v_secret TEXT := cicd.cfg('gitlab_webhook_token', '');
BEGIN
  IF v_secret = '' OR p_token IS NULL OR p_token = '' THEN
    RETURN FALSE;
  END IF;
  RETURN cicd.const_time_eq(p_token, v_secret);
END;
$$;

-- Atomic webhook verification + idempotent ingestion + issue lifecycle + outbox enqueue
CREATE OR REPLACE FUNCTION cicd.ingest_webhook_b64(p_b64 TEXT)
RETURNS JSONB LANGUAGE plpgsql AS $$
DECLARE
  v_doc           JSONB;
  v_provider      TEXT;
  v_auth_ok       BOOLEAN := FALSE;
  v_delivery_id   TEXT;
  v_repo          TEXT;
  v_branch        TEXT;
  v_workflow      TEXT;
  v_run_id        TEXT;
  v_commit_sha    TEXT;
  v_commit_author TEXT;
  v_status        TEXT;
  v_duration      INT;
  v_run_url       TEXT;
  v_failed_job    TEXT;
  v_error_excerpt TEXT;
  v_fp            TEXT;
  v_run_pk        BIGINT;
  v_issue         RECORD;
  v_issue_target  TEXT;
  v_issue_action  TEXT := 'none';
  v_slack_event   TEXT := 'success';
  v_outbox_ids    BIGINT[] := ARRAY[]::BIGINT[];
  v_ob_id         BIGINT;
  v_notify_succ   BOOLEAN := (lower(cicd.cfg('notify_on_success', 'true')) = 'true');
  v_auto_close    BOOLEAN := (lower(cicd.cfg('auto_close_on_recovery', 'true')) = 'true');
  v_t0            TIMESTAMPTZ := clock_timestamp();
BEGIN
  v_doc := cicd.b64_to_jsonb(p_b64);
  IF v_doc IS NULL THEN
    RETURN jsonb_build_object('ok', false, 'http_status', 400, 'error', 'empty_payload');
  END IF;

  v_provider := lower(COALESCE(v_doc->>'provider', ''));
  IF v_provider = 'github' THEN
    v_auth_ok := cicd.verify_github_sig(v_doc->>'raw_b64', v_doc->>'signature_header');
  ELSIF v_provider = 'gitlab' THEN
    v_auth_ok := cicd.verify_gitlab_token(v_doc->>'gitlab_token');
  ELSE
    RETURN jsonb_build_object('ok', false, 'http_status', 400, 'error', 'unsupported_provider');
  END IF;

  IF NOT v_auth_ok THEN
    RETURN jsonb_build_object(
      'ok', false,
      'http_status', 401,
      'provider', v_provider,
      'error', CASE WHEN v_provider = 'github' THEN 'invalid_github_signature' ELSE 'invalid_gitlab_token' END
    );
  END IF;

  v_delivery_id   := COALESCE(NULLIF(v_doc->>'delivery_id', ''), gen_random_uuid()::text);
  v_repo          := COALESCE(NULLIF(v_doc->>'repo', ''), 'unknown/repo');
  v_branch        := COALESCE(NULLIF(v_doc->>'branch', ''), 'main');
  v_workflow      := COALESCE(NULLIF(v_doc->>'workflow_name', ''), 'CI');
  v_run_id        := COALESCE(NULLIF(v_doc->>'run_id', ''), '0');
  v_commit_sha    := COALESCE(v_doc->>'commit_sha', '');
  v_commit_author := COALESCE(NULLIF(v_doc->>'commit_author', ''), 'unknown');
  v_status        := lower(COALESCE(NULLIF(v_doc->>'status', ''), 'running'));
  IF v_status NOT IN ('success', 'failure', 'cancelled', 'running') THEN
    v_status := 'running';
  END IF;
  v_duration      := COALESCE((v_doc->>'duration_sec')::INT, 0);
  v_run_url       := COALESCE(v_doc->>'run_url', '');
  v_failed_job    := COALESCE(v_doc->>'failed_job', '');
  v_error_excerpt := left(COALESCE(v_doc->>'error_excerpt', ''), 1000);
  v_fp            := substr(encode(digest(v_provider || '|' || v_repo || '|' || v_branch || '|' || v_workflow, 'sha256'), 'hex'), 1, 16);
  v_issue_target  := CASE WHEN v_provider = 'github' THEN 'github_issue' ELSE 'gitlab_issue' END;

  INSERT INTO cicd.pipeline_runs (
    provider, delivery_id, repo, branch, workflow_name, run_id,
    commit_sha, commit_author, status, duration_sec, run_url,
    failed_job, error_excerpt, fingerprint
  ) VALUES (
    v_provider, v_delivery_id, v_repo, v_branch, v_workflow, v_run_id,
    v_commit_sha, v_commit_author, v_status, v_duration, v_run_url,
    v_failed_job, v_error_excerpt, v_fp
  )
  ON CONFLICT (delivery_id) DO NOTHING
  RETURNING id INTO v_run_pk;

  IF v_run_pk IS NULL THEN
    RETURN jsonb_build_object(
      'ok', true,
      'http_status', 200,
      'duplicate', true,
      'provider', v_provider,
      'delivery_id', v_delivery_id,
      'fingerprint', v_fp,
      'issue_action', 'duplicate_delivery',
      'outbox_count', 0,
      'db_ms', ROUND(EXTRACT(EPOCH FROM (clock_timestamp() - v_t0)) * 1000, 2)
    );
  END IF;

  IF v_status = 'running' THEN
    RETURN jsonb_build_object(
      'ok', true,
      'http_status', 200,
      'duplicate', false,
      'run_pk', v_run_pk,
      'provider', v_provider,
      'fingerprint', v_fp,
      'issue_action', 'ignored_running',
      'outbox_count', 0,
      'db_ms', ROUND(EXTRACT(EPOCH FROM (clock_timestamp() - v_t0)) * 1000, 2)
    );
  END IF;

  -- Lock any existing issue row for this fingerprint to prevent race conditions
  SELECT * INTO v_issue FROM cicd.failure_issues WHERE fingerprint = v_fp FOR UPDATE;

  IF v_status = 'failure' THEN
    IF NOT FOUND OR v_issue.status = 'closed' THEN
      INSERT INTO cicd.failure_issues (
        fingerprint, provider, repo, branch, workflow_name,
        issue_number, issue_url, status, failure_count,
        first_failed_at, last_failed_at, resolved_at, last_commit_sha
      ) VALUES (
        v_fp, v_provider, v_repo, v_branch, v_workflow,
        NULL, '', 'open', 1,
        now(), now(), NULL, v_commit_sha
      )
      ON CONFLICT (fingerprint) DO UPDATE SET
        issue_number    = NULL,
        issue_url       = '',
        status          = 'open',
        failure_count   = 1,
        first_failed_at = now(),
        last_failed_at  = now(),
        resolved_at     = NULL,
        last_commit_sha = EXCLUDED.last_commit_sha;

      v_issue_action := 'open_issue';
      v_slack_event  := 'failure_opened';

      INSERT INTO cicd.notification_outbox (run_pk, fingerprint, target, action, payload)
      VALUES (
        v_run_pk, v_fp, v_issue_target, 'open_issue',
        jsonb_build_object(
          'provider', v_provider, 'repo', v_repo, 'branch', v_branch,
          'workflow_name', v_workflow, 'run_id', v_run_id,
          'commit_sha', v_commit_sha, 'commit_author', v_commit_author,
          'failed_job', v_failed_job, 'error_excerpt', v_error_excerpt,
          'run_url', v_run_url, 'fingerprint', v_fp, 'failure_count', 1,
          'title', format('[CI Failure] %s (%s) on %s', v_workflow, v_branch, v_repo)
        )
      ) RETURNING id INTO v_ob_id;
      v_outbox_ids := array_append(v_outbox_ids, v_ob_id);
    ELSE
      UPDATE cicd.failure_issues
      SET failure_count = failure_count + 1,
          last_failed_at = now(),
          last_commit_sha = v_commit_sha
      WHERE fingerprint = v_fp
      RETURNING * INTO v_issue;

      v_issue_action := 'comment_issue';
      v_slack_event  := 'failure_repeat';

      INSERT INTO cicd.notification_outbox (run_pk, fingerprint, target, action, payload)
      VALUES (
        v_run_pk, v_fp, v_issue_target, 'comment_issue',
        jsonb_build_object(
          'provider', v_provider, 'repo', v_repo, 'branch', v_branch,
          'workflow_name', v_workflow, 'run_id', v_run_id,
          'commit_sha', v_commit_sha, 'commit_author', v_commit_author,
          'failed_job', v_failed_job, 'error_excerpt', v_error_excerpt,
          'run_url', v_run_url, 'fingerprint', v_fp, 'failure_count', v_issue.failure_count
        )
      ) RETURNING id INTO v_ob_id;
      v_outbox_ids := array_append(v_outbox_ids, v_ob_id);
    END IF;

    INSERT INTO cicd.notification_outbox (run_pk, fingerprint, target, action, payload)
    VALUES (
      v_run_pk, v_fp, 'slack', 'notify',
      jsonb_build_object(
        'event_type', v_slack_event, 'provider', v_provider, 'repo', v_repo,
        'branch', v_branch, 'workflow_name', v_workflow, 'run_id', v_run_id,
        'commit_sha', v_commit_sha, 'commit_author', v_commit_author,
        'status', v_status, 'duration_sec', v_duration, 'run_url', v_run_url,
        'failed_job', v_failed_job, 'error_excerpt', v_error_excerpt,
        'fingerprint', v_fp, 'issue_action', v_issue_action,
        'failure_count', COALESCE(v_issue.failure_count, 1)
      )
    ) RETURNING id INTO v_ob_id;
    v_outbox_ids := array_append(v_outbox_ids, v_ob_id);

  ELSIF v_status = 'success' THEN
    IF FOUND AND v_issue.status = 'open' AND v_auto_close THEN
      UPDATE cicd.failure_issues
      SET status = 'closed',
          resolved_at = now(),
          last_commit_sha = v_commit_sha
      WHERE fingerprint = v_fp;

      v_issue_action := 'close_issue';
      v_slack_event  := 'recovered';

      INSERT INTO cicd.notification_outbox (run_pk, fingerprint, target, action, payload)
      VALUES (
        v_run_pk, v_fp, v_issue_target, 'close_issue',
        jsonb_build_object(
          'provider', v_provider, 'repo', v_repo, 'branch', v_branch,
          'workflow_name', v_workflow, 'run_id', v_run_id,
          'commit_sha', v_commit_sha, 'commit_author', v_commit_author,
          'run_url', v_run_url, 'fingerprint', v_fp,
          'failure_count', v_issue.failure_count
        )
      ) RETURNING id INTO v_ob_id;
      v_outbox_ids := array_append(v_outbox_ids, v_ob_id);

      INSERT INTO cicd.notification_outbox (run_pk, fingerprint, target, action, payload)
      VALUES (
        v_run_pk, v_fp, 'slack', 'notify',
        jsonb_build_object(
          'event_type', 'recovered', 'provider', v_provider, 'repo', v_repo,
          'branch', v_branch, 'workflow_name', v_workflow, 'run_id', v_run_id,
          'commit_sha', v_commit_sha, 'commit_author', v_commit_author,
          'status', v_status, 'duration_sec', v_duration, 'run_url', v_run_url,
          'fingerprint', v_fp, 'issue_action', 'close_issue',
          'failure_count', v_issue.failure_count
        )
      ) RETURNING id INTO v_ob_id;
      v_outbox_ids := array_append(v_outbox_ids, v_ob_id);
    ELSIF v_notify_succ THEN
      v_issue_action := 'none';
      v_slack_event  := 'success';
      INSERT INTO cicd.notification_outbox (run_pk, fingerprint, target, action, payload)
      VALUES (
        v_run_pk, v_fp, 'slack', 'notify',
        jsonb_build_object(
          'event_type', 'success', 'provider', v_provider, 'repo', v_repo,
          'branch', v_branch, 'workflow_name', v_workflow, 'run_id', v_run_id,
          'commit_sha', v_commit_sha, 'commit_author', v_commit_author,
          'status', v_status, 'duration_sec', v_duration, 'run_url', v_run_url,
          'fingerprint', v_fp, 'issue_action', 'none'
        )
      ) RETURNING id INTO v_ob_id;
      v_outbox_ids := array_append(v_outbox_ids, v_ob_id);
    END IF;

  ELSIF v_status = 'cancelled' THEN
    INSERT INTO cicd.notification_outbox (run_pk, fingerprint, target, action, payload)
    VALUES (
      v_run_pk, v_fp, 'slack', 'notify',
      jsonb_build_object(
        'event_type', 'cancelled', 'provider', v_provider, 'repo', v_repo,
        'branch', v_branch, 'workflow_name', v_workflow, 'run_id', v_run_id,
        'commit_sha', v_commit_sha, 'commit_author', v_commit_author,
        'status', v_status, 'duration_sec', v_duration, 'run_url', v_run_url,
        'fingerprint', v_fp, 'issue_action', 'none'
      )
    ) RETURNING id INTO v_ob_id;
    v_outbox_ids := array_append(v_outbox_ids, v_ob_id);
  END IF;

  RETURN jsonb_build_object(
    'ok', true,
    'http_status', 200,
    'duplicate', false,
    'run_pk', v_run_pk,
    'provider', v_provider,
    'delivery_id', v_delivery_id,
    'fingerprint', v_fp,
    'status', v_status,
    'issue_action', v_issue_action,
    'outbox_count', COALESCE(array_length(v_outbox_ids, 1), 0),
    'outbox_ids', to_jsonb(v_outbox_ids),
    'db_ms', ROUND(EXTRACT(EPOCH FROM (clock_timestamp() - v_t0)) * 1000, 2)
  );
END;
$$;

-- Atomically claim due outbox items with FOR UPDATE SKIP LOCKED (prevents concurrent duplicate sends)
CREATE OR REPLACE FUNCTION cicd.claim_outbox(p_limit INT DEFAULT 25)
RETURNS TABLE (
  outbox_id      BIGINT,
  run_pk         BIGINT,
  fingerprint    TEXT,
  target         TEXT,
  action         TEXT,
  payload        JSONB,
  tries          INT,
  issue_number   INT,
  mode           TEXT,
  target_url     TEXT,
  auth_header    TEXT,
  gitlab_base    TEXT
) LANGUAGE plpgsql AS $$
BEGIN
  -- Reclaim any stale processing leases older than 60s
  UPDATE cicd.notification_outbox
  SET status = 'pending', claimed_at = NULL
  WHERE status = 'processing' AND claimed_at < now() - INTERVAL '60 seconds';

  RETURN QUERY
  WITH due AS (
    SELECT o.id
    FROM cicd.notification_outbox o
    WHERE o.status = 'pending'
      AND o.next_retry_at <= now()
      AND NOT (
        o.action IN ('comment_issue', 'close_issue')
        AND EXISTS (
          SELECT 1 FROM cicd.notification_outbox o2
          WHERE o2.fingerprint = o.fingerprint
            AND o2.target = o.target
            AND o2.action = 'open_issue'
            AND o2.status IN ('pending', 'processing')
            AND o2.id < o.id
        )
      )
    ORDER BY o.id ASC
    LIMIT p_limit
    FOR UPDATE SKIP LOCKED
  ),
  claimed AS (
    UPDATE cicd.notification_outbox o
    SET status = 'processing', claimed_at = now()
    FROM due
    WHERE o.id = due.id
    RETURNING o.*
  )
  SELECT
    o.id AS outbox_id,
    o.run_pk,
    o.fingerprint,
    o.target,
    o.action,
    o.payload,
    o.tries,
    fi.issue_number,
    cicd.cfg('mode', 'mock') AS mode,
    CASE
      WHEN cicd.cfg('mode', 'mock') = 'real' AND o.target = 'slack' THEN
        cicd.cfg('slack_webhook_url', '')
      WHEN cicd.cfg('mode', 'mock') = 'real' AND o.target = 'github_issue' THEN
        'https://api.github.com/repos/' || (o.payload->>'repo') || '/issues'
      WHEN cicd.cfg('mode', 'mock') = 'real' AND o.target = 'gitlab_issue' THEN
        cicd.cfg('gitlab_base_url', 'https://gitlab.com') || '/api/v4/projects/' || replace(o.payload->>'repo', '/', '%2F') || '/issues'
      WHEN o.target = 'slack' THEN
        cicd.cfg('mock_hub_url', 'http://cicd-mock-hub:8100') || '/mock/slack'
      WHEN o.target = 'github_issue' THEN
        cicd.cfg('mock_hub_url', 'http://cicd-mock-hub:8100') || '/mock/github/issues'
      ELSE
        cicd.cfg('mock_hub_url', 'http://cicd-mock-hub:8100') || '/mock/gitlab/issues'
    END AS target_url,
    CASE
      WHEN cicd.cfg('mode', 'mock') = 'real' AND o.target = 'github_issue' THEN 'Bearer ' || cicd.cfg('github_token', '')
      WHEN cicd.cfg('mode', 'mock') = 'real' AND o.target = 'gitlab_issue' THEN cicd.cfg('gitlab_token', '')
      ELSE ''
    END AS auth_header,
    cicd.cfg('gitlab_base_url', 'https://gitlab.com') AS gitlab_base
  FROM claimed o
  LEFT JOIN cicd.failure_issues fi ON fi.fingerprint = o.fingerprint
  ORDER BY o.id ASC;
END;
$$;

-- Record delivery outcome for an outbox item (with exponential backoff and issue_number persistence)
CREATE OR REPLACE FUNCTION cicd.mark_outbox_b64(p_b64 TEXT)
RETURNS JSONB LANGUAGE plpgsql AS $$
DECLARE
  v_doc          JSONB;
  v_id           BIGINT;
  v_ok           BOOLEAN;
  v_err          TEXT;
  v_latency      DOUBLE PRECISION;
  v_issue_num    INT;
  v_issue_url    TEXT;
  v_max_tries    INT := COALESCE(NULLIF(cicd.cfg('outbox_max_tries', '40'), '')::INT, 40);
  v_row          RECORD;
  v_next_tries   INT;
  v_backoff_sec  INT;
BEGIN
  v_doc := cicd.b64_to_jsonb(p_b64);
  IF v_doc IS NULL THEN
    RETURN jsonb_build_object('ok', true, 'noop', true);
  END IF;

  v_id        := (v_doc->>'outbox_id')::BIGINT;
  v_ok        := COALESCE((v_doc->>'ok')::BOOLEAN, false);
  v_err       := left(COALESCE(v_doc->>'error', ''), 500);
  v_latency   := NULLIF(v_doc->>'latency_ms', '')::DOUBLE PRECISION;
  v_issue_num := NULLIF(v_doc->>'issue_number', '')::INT;
  v_issue_url := COALESCE(v_doc->>'issue_url', '');

  SELECT * INTO v_row FROM cicd.notification_outbox WHERE id = v_id FOR UPDATE;
  IF NOT FOUND THEN
    RETURN jsonb_build_object('ok', false, 'error', 'outbox_not_found', 'outbox_id', v_id);
  END IF;

  IF v_ok THEN
    UPDATE cicd.notification_outbox
    SET status = 'delivered',
        tries = tries + 1,
        delivered_at = now(),
        latency_ms = v_latency,
        last_error = ''
    WHERE id = v_id;

    IF v_row.action = 'open_issue' AND v_issue_num IS NOT NULL THEN
      UPDATE cicd.failure_issues
      SET issue_number = v_issue_num,
          issue_url = COALESCE(NULLIF(v_issue_url, ''), issue_url)
      WHERE fingerprint = v_row.fingerprint;
    END IF;

    RETURN jsonb_build_object('ok', true, 'outbox_id', v_id, 'status', 'delivered');
  ELSE
    v_next_tries  := v_row.tries + 1;
    v_backoff_sec := LEAST(60, (2 * power(2, LEAST(v_next_tries - 1, 5)))::INT);
    IF v_next_tries >= v_max_tries THEN
      UPDATE cicd.notification_outbox
      SET status = 'failed',
          tries = v_next_tries,
          last_error = v_err,
          latency_ms = v_latency
      WHERE id = v_id;
      RETURN jsonb_build_object('ok', true, 'outbox_id', v_id, 'status', 'failed', 'tries', v_next_tries);
    ELSE
      UPDATE cicd.notification_outbox
      SET status = 'pending',
          tries = v_next_tries,
          next_retry_at = now() + make_interval(secs => v_backoff_sec),
          last_error = v_err,
          latency_ms = v_latency
      WHERE id = v_id;
      RETURN jsonb_build_object('ok', true, 'outbox_id', v_id, 'status', 'retrying', 'tries', v_next_tries, 'backoff_sec', v_backoff_sec);
    END IF;
  END IF;
END;
$$;

-- Daily CI/CD health digest (past 24 hours)
CREATE OR REPLACE FUNCTION cicd.daily_digest_stats()
RETURNS JSONB LANGUAGE sql STABLE AS $$
  WITH recent AS (
    SELECT * FROM cicd.pipeline_runs WHERE received_at >= now() - INTERVAL '24 hours'
  ),
  flaky AS (
    SELECT repo, workflow_name, COUNT(*) AS fail_cnt
    FROM recent WHERE status = 'failure'
    GROUP BY repo, workflow_name
    ORDER BY fail_cnt DESC
    LIMIT 5
  )
  SELECT jsonb_build_object(
    'window', '24h',
    'total_runs', (SELECT COUNT(*) FROM recent),
    'passed', (SELECT COUNT(*) FROM recent WHERE status = 'success'),
    'failed', (SELECT COUNT(*) FROM recent WHERE status = 'failure'),
    'cancelled', (SELECT COUNT(*) FROM recent WHERE status = 'cancelled'),
    'pass_rate_pct', COALESCE((SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE status = 'success') / NULLIF(COUNT(*) FILTER (WHERE status IN ('success','failure')), 0), 1) FROM recent), 100.0),
    'open_issues', (SELECT COUNT(*) FROM cicd.failure_issues WHERE status = 'open'),
    'resolved_24h', (SELECT COUNT(*) FROM cicd.failure_issues WHERE resolved_at >= now() - INTERVAL '24 hours'),
    'flakiest', COALESCE((SELECT jsonb_agg(jsonb_build_object('repo', repo, 'workflow', workflow_name, 'failures', fail_cnt)) FROM flaky), '[]'::jsonb),
    'slack_url', CASE
      WHEN cicd.cfg('mode', 'mock') = 'real' AND cicd.cfg('slack_webhook_url', '') <> '' THEN cicd.cfg('slack_webhook_url', '')
      ELSE cicd.cfg('mock_hub_url', 'http://cicd-mock-hub:8100') || '/mock/slack'
    END
  );
$$;
