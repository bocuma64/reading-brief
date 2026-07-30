#!/usr/bin/env bash
# Runs the daily ingestion pipeline for today's date.
# Intended to be invoked once per day by cron (see reading-brief.cron)
# or any other scheduler that can run a shell command.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

if [ -d ".venv" ]; then
  source .venv/bin/activate
fi

mkdir -p logs
python manage.py generate-brief >> logs/daily_job.log 2>&1
