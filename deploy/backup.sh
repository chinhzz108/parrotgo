#!/bin/sh
# Run from cron as the deploy user; no .env or secret output.
set -eu
cd "${PARROTGO_DEPLOY_DIR:?Set deployment directory}"
docker compose -f docker-compose.production.yml run --rm --no-deps maintenance \
  -m src.cli.production backup --db /app/data/parrotgo.db --directory /backups
