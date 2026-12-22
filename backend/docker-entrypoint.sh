#!/bin/sh
set -eu

if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
  echo "[testflow-backend] Running Alembic migrations..."
  alembic upgrade head
fi

# NOTE: Default UVICORN_WORKERS=1 because TestFlow's async test runner (ADR-011)
# and sliding-window rate limiter are in-process. Increase only after adding Redis/Celery.
WORKERS="${UVICORN_WORKERS:-1}"
echo "[testflow-backend] Starting Uvicorn (workers=${WORKERS})..."
exec uvicorn app.main:app \
  --host 0.0.0.0 \
  --port "${PORT:-8000}" \
  --workers "${WORKERS}" \
  --proxy-headers \
  --forwarded-allow-ips="${FORWARDED_ALLOW_IPS:-127.0.0.1}" \
  --no-access-log

