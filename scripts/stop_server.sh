#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 0 ]; then
  echo "Usage: scripts/stop_server.sh"
  exit 2
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
LOG_DIR="${PROJECT_ROOT}/logs"
PID_FILE="${LOG_DIR}/serverfactory.pid"

if [ ! -f "${PID_FILE}" ]; then
  echo "ServerFactory is not running: pid file not found."
  exit 0
fi

PID="$(cat "${PID_FILE}")"
if ! kill -0 "${PID}" 2>/dev/null; then
  rm -f "${PID_FILE}"
  echo "ServerFactory is not running: removed stale pid file."
  exit 0
fi

kill "${PID}"
for _ in $(seq 1 30); do
  if ! kill -0 "${PID}" 2>/dev/null; then
    rm -f "${PID_FILE}"
    echo "ServerFactory stopped: pid=${PID}"
    exit 0
  fi
  sleep 1
done

echo "ServerFactory is still running after SIGTERM: pid=${PID}" >&2
exit 1
