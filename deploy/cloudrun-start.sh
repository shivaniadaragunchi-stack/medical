#!/usr/bin/env sh
set -eu

export APP_ENV="${APP_ENV:-development}"
export SEED_DEMO_DATA="${SEED_DEMO_DATA:-true}"
export STORAGE_BACKEND="${STORAGE_BACKEND:-local}"
export LOCAL_STORAGE_PATH="${LOCAL_STORAGE_PATH:-/tmp/telemed_storage}"
export SECRET_KEY="${SECRET_KEY:-cloudrun-hackathon-change-in-production-64-char-secret-key-2026}"
export BACKEND_CORS_ORIGINS="${BACKEND_CORS_ORIGINS:-[\"*\"]}"

RAW_DB="${DATABASE_URL:-sqlite:////tmp/telemed.db}"
case "$RAW_DB" in
  postgres://*)
    export DATABASE_URL="postgresql+psycopg2://${RAW_DB#postgres://}"
    ;;
  postgresql://*)
    export DATABASE_URL="postgresql+psycopg2://${RAW_DB#postgresql://}"
    ;;
  *)
    export DATABASE_URL="$RAW_DB"
    ;;
esac

mkdir -p "$LOCAL_STORAGE_PATH"

sed "s/__PORT__/${PORT:-8080}/g" /etc/nginx/templates/cloudrun.conf.template > /etc/nginx/conf.d/default.conf

cd /app/backend
alembic upgrade head

uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 &
UVICORN_PID=$!

python -c "
import time, urllib.request
for _ in range(30):
    try:
        with urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2) as r:
            if r.status == 200:
                raise SystemExit(0)
    except Exception:
        time.sleep(0.5)
raise SystemExit(1)
"

exec nginx -g "daemon off;"
