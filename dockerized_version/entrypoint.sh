#!/bin/sh
set -eu

# Role can be: server | client | client-scripted
ROLE="${ROLE:-server}"
HOST="${HOST:-0.0.0.0}"        # server bind host
PORT="${PORT:-12000}"

SERVER_HOST="${SERVER_HOST:-chat_server}"   # where clients connect
SCRIPT="${SCRIPT:-scripts/client1_messages.txt}"

echo "entrypoint: certs present"
ls -l /certs || true

# Optional routing tweak; never crash if it fails or isn't set.
if [ -n "${EXTRA_ROUTE_NET:-}" ] && [ -n "${EXTRA_ROUTE_VIA:-}" ]; then
  echo "entrypoint: attempting route add: ${EXTRA_ROUTE_NET} via ${EXTRA_ROUTE_VIA}"
  ip -4 route add "$EXTRA_ROUTE_NET" via "$EXTRA_ROUTE_VIA" || echo "route add skipped/failed"
fi

case "$ROLE" in
  server)
    EXTRA=""
    if [ "${SHUTDOWN_WHEN_IDLE:-0}" = "1" ]; then
      EXTRA="--shutdown-when-idle"
    fi
    echo "entrypoint: starting SECURE SERVER on ${HOST}:${PORT} ${EXTRA}"
    exec python -u chat_server_secure.py \
      --host "$HOST" \
      --port "$PORT" \
      --certfile /certs/server.crt \
      --keyfile /certs/server.key \
      --cafile /certs/ca.crt \
      ${EXTRA}
    ;;

  client-scripted)
    echo "entrypoint: starting SCRIPTED SECURE CLIENT to ${SERVER_HOST}:${PORT} using ${SCRIPT}"
    exec python -u scripted_client_secure.py \
      --server "$SERVER_HOST" \
      --port "$PORT" \
      --cafile /certs/ca.crt \
      --script "$SCRIPT"
    ;;

  client)
    echo "entrypoint: starting INTERACTIVE SECURE CLIENT to ${SERVER_HOST}:${PORT}"
    exec python -u chat_client_secure.py \
      --server "$SERVER_HOST" \
      --port "$PORT" \
      --cafile /certs/ca.crt
    ;;

  *)
    echo "Unknown ROLE=$ROLE (expected: server | client | client-scripted)" >&2
    exit 2
    ;;
esac