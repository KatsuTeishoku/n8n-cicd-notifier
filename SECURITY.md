# Security Policy

## Reporting a Vulnerability
If you discover a security vulnerability in this repository, please do not open a public issue with exploit details. Contact the maintainer (Jhaycee Anthony P. Acain) privately.

## Built-In Security Controls
- **Webhook Authenticity:** GitHub Actions webhooks require a valid `X-Hub-Signature-256` HMAC-SHA256 digest computed over raw request bytes inside PostgreSQL (`pgcrypto`) using constant-time comparison. GitLab CI webhooks require an exact `X-Gitlab-Token` match. Invalid or missing credentials return HTTP `401`.
- **Authenticated Simulator:** The demo simulator webhook requires an `X-Sim-Key` header credential.
- **No Exposed Database Port:** PostgreSQL (`cicd-postgres`) binds only to the internal Docker bridge network `n8n-cicd-notifier_net`.
- **Loopback-Only UIs:** Grafana (`127.0.0.1:3002`), Mock Hub (`127.0.0.1:8100`), and optional standalone n8n (`127.0.0.1:5680`) bind exclusively to `127.0.0.1`.
- **Least-Privilege Read-Only Role:** Grafana connects as `grafana_ro` with `SELECT` only on read-only views in schema `cicd` — never on `cicd.notifier_config` where secrets live.
- **Container Hardening:** All services run with `no-new-privileges:true`, explicit memory limits, and `cicd-mock-hub` runs with a read-only root filesystem.
- **Secrets Hygiene:** `.env` is gitignored and generated with `0600` permissions. Never commit real webhook secrets, Slack URLs, or GitHub/GitLab tokens.
