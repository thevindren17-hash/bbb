#!/bin/sh
set -e

if [ -n "$INSTANCE_CONNECTION_NAME" ]; then
  echo "Starting Cloud SQL Auth Proxy for $INSTANCE_CONNECTION_NAME..."
  cloud-sql-proxy "$INSTANCE_CONNECTION_NAME" --address 127.0.0.1 --port "${DB_PROXY_PORT:-5432}" &

  # Give the proxy a moment to establish before the app's first query.
  sleep 3
fi

exec npx next start -p "$PORT" -H 0.0.0.0
