#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 0 ]; then
  echo "Usage: scripts/status_server.sh"
  exit 2
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
HOST="0.0.0.0"
PORT="8866"
LOG_DIR="${PROJECT_ROOT}/logs"
LOG_FILE="${LOG_DIR}/$(date +%F).log"
PID_FILE="${LOG_DIR}/serverfactory.pid"
HEALTH_URL="http://127.0.0.1:${PORT}/health"

if [ ! -f "${PID_FILE}" ]; then
  echo "ServerFactory is not running: pid file not found."
  echo "Expected log: ${LOG_FILE}"
  exit 3
fi

PID="$(cat "${PID_FILE}")"
if kill -0 "${PID}" 2>/dev/null; then
  if curl -fsS --max-time 2 "${HEALTH_URL}" >/dev/null 2>&1; then
    echo "ServerFactory is running: pid=${PID}, bind=${HOST}:${PORT}, local=http://127.0.0.1:${PORT}"
    echo "Log: ${LOG_FILE}"
    exit 0
  fi

  echo "ServerFactory process exists but health check failed: pid=${PID}, health=${HEALTH_URL}" >&2
  echo "Log: ${LOG_FILE}" >&2
  exit 1
fi

echo "ServerFactory is not running: stale pid=${PID}"
echo "Expected log: ${LOG_FILE}"
exit 3
