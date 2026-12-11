#!/bin/sh
# Roles: api (default) | worker | beat | migrate | seed
set -e
role="${1:-api}"

wait_for_db() {
  python - <<'PY'
import sys, time
from sqlalchemy import create_engine, text
from app.core.config import get_settings
url = get_settings().database_url
for i in range(60):
    try:
        with create_engine(url).connect() as c:
            c.execute(text("select 1"))
        sys.exit(0)
    except Exception as e:  # noqa: BLE001
        print(f"waiting for database ({e.__class__.__name__})", flush=True)
        time.sleep(2)
sys.exit("database not reachable")
PY
}

case "$role" in
  api)
    wait_for_db
    alembic upgrade head
    if [ "${SC_SEED_ON_START:-false}" = "true" ]; then
      if [ "${SC_DATA_MODE:-demo}" = "demo" ]; then python -m app.seed.seed; else python -m app.seed.seed --no-demo; fi
    fi
    exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*' --workers "${SC_API_WORKERS:-1}"
    ;;
  worker) wait_for_db; exec celery -A app.workers.celery_app worker --loglevel=INFO --concurrency="${SC_WORKER_CONCURRENCY:-2}" ;;
  beat)   wait_for_db; exec celery -A app.workers.celery_app beat --loglevel=INFO --schedule=/tmp/celerybeat-schedule ;;
  migrate) wait_for_db; exec alembic upgrade head ;;
  seed)   wait_for_db; alembic upgrade head; exec python -m app.seed.seed "$@" ;;
  *) exec "$@" ;;
esac
