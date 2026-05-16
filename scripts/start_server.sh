#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 0 ]; then
  echo "Usage: scripts/start_server.sh"
  exit 2
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
PYTHON_BIN="/home/lby/miniforge3/envs/vllm16/bin/python"
HOST="0.0.0.0"
PORT="8866"
LOG_DIR="${PROJECT_ROOT}/logs"
LOG_FILE="${LOG_DIR}/$(date +%F).log"
PID_FILE="${LOG_DIR}/serverfactory.pid"
HEALTH_URL="http://127.0.0.1:${PORT}/health"

is_running() {
  [ -f "${PID_FILE}" ] && kill -0 "$(cat "${PID_FILE}")" 2>/dev/null
}

mkdir -p "${LOG_DIR}"

if is_running; then
  PID="$(cat "${PID_FILE}")"
  echo "ServerFactory is already running: pid=${PID}, bind=${HOST}:${PORT}, local=http://127.0.0.1:${PORT}"
  echo "Log: ${LOG_FILE}"
  exit 0
fi

if [ -f "${PID_FILE}" ]; then
  rm -f "${PID_FILE}"
fi

if [ ! -x "${PYTHON_BIN}" ]; then
  echo "Python not found or not executable: ${PYTHON_BIN}" >&2
  exit 1
fi

{
  echo
  echo "[$(date '+%F %T')] Starting ServerFactory on ${HOST}:${PORT}"
} >>"${LOG_FILE}"

cd "${PROJECT_ROOT}"
setsid "${PYTHON_BIN}" -m uvicorn serverfactory.main:app --host "${HOST}" --port "${PORT}" >>"${LOG_FILE}" 2>&1 &
PID="$!"
echo "${PID}" >"${PID_FILE}"

for _ in $(seq 1 60); do
  if ! kill -0 "${PID}" 2>/dev/null; then
    rm -f "${PID_FILE}"
    echo "ServerFactory failed to start. Last log lines:" >&2
    tail -n 40 "${LOG_FILE}" >&2
    exit 1
  fi

  if curl -fsS --max-time 1 "${HEALTH_URL}" >/dev/null 2>&1; then
    echo "ServerFactory started: pid=${PID}, bind=${HOST}:${PORT}, local=http://127.0.0.1:${PORT}"
    echo "Log: ${LOG_FILE}"
    exit 0
  fi

  sleep 1
done

if kill -0 "${PID}" 2>/dev/null; then
  kill "${PID}" 2>/dev/null || true
fi

rm -f "${PID_FILE}"
echo "ServerFactory failed to become healthy: ${HEALTH_URL}" >&2
echo "Last log lines:" >&2
tail -n 40 "${LOG_FILE}" >&2
exit 1
