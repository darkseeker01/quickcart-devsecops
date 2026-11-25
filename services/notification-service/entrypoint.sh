#!/bin/sh
# Run DB migrations (with retries), then start the API.
set -e

attempt=1
until alembic upgrade head; do
  if [ "$attempt" -ge 10 ]; then
    echo '{"level":"ERROR","message":"migrations failed after 10 attempts"}'
    exit 1
  fi
  echo "{\"level\":\"WARNING\",\"message\":\"migration attempt $attempt failed, retrying in 3s\"}"
  attempt=$((attempt + 1))
  sleep 3
done

exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT}" --no-access-log --proxy-headers
