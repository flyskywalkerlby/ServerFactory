#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 0 ]; then
  echo "Usage: scripts/tail_server_log.sh"
  exit 2
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
LOG_DIR="${PROJECT_ROOT}/logs"
LOG_FILE="${LOG_DIR}/$(date +%F).log"

mkdir -p "${LOG_DIR}"
touch "${LOG_FILE}"
echo "Tailing ServerFactory log: ${LOG_FILE}"
tail -f "${LOG_FILE}"
