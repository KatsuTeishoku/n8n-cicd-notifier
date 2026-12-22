#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$DK exec -i cicd-postgres psql -v ON_ERROR_STOP=1 -U "$CICD_DB_USER" -d "$CICD_DB" < db/init/01-schema.sql
$DK exec -i cicd-postgres psql -v ON_ERROR_STOP=1 -U "$CICD_DB_USER" -d "$CICD_DB" < db/init/03-n8n-helpers.sql
$DK exec -e POSTGRES_USER="$CICD_DB_USER" -e POSTGRES_DB="$CICD_DB" -e GRAFANA_DB_PASSWORD="$GRAFANA_DB_PASSWORD" cicd-postgres bash /docker-entrypoint-initdb.d/02-grafana-role.sh
echo "Applied schema, helpers, and grafana_ro permissions cleanly."
