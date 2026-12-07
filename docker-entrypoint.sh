#!/bin/sh
set -eu

cd /app/backend
attempt=1
max_attempts=6
delay=1

until alembic upgrade head; do
  if [ "$attempt" -ge "$max_attempts" ]; then
    echo "Database migration failed after $max_attempts attempts." >&2
    exit 1
  fi
  echo "Database is not ready; retrying migration in ${delay}s (attempt $((attempt + 1))/$max_attempts)." >&2
  sleep "$delay"
  attempt=$((attempt + 1))
  delay=$((delay * 2))
  if [ "$delay" -gt 15 ]; then delay=15; fi
done

exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-7860}"
