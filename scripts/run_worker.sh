#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

if [[ -f .env.worker ]]; then
  set +u
  set -a
  source .env.worker
  set +a
  set -u
fi

worker_employee="${WORKER_EMPLOYEE:-A}"

if [[ -z "${TELEGRAM_BOT_TOKEN:-}" ]]; then
  if [[ "$worker_employee" == "B" ]]; then
    TELEGRAM_BOT_TOKEN="$(launchctl getenv B_WORKER_TELEGRAM_BOT_TOKEN || true)"
  else
    TELEGRAM_BOT_TOKEN="$(launchctl getenv A_WORKER_TELEGRAM_BOT_TOKEN || true)"
  fi
fi
if [[ -z "${WORKER_SHARED_TOKEN:-}" ]]; then
  WORKER_SHARED_TOKEN="$(launchctl getenv WORKER_SHARED_TOKEN || true)"
fi

if [[ "$worker_employee" == "A" ]] && [[ "${CONTROLLER_BASE_URL:-}" == *"__HOME_CONTROLLER_HOST__"* ]]; then
  echo "[error] CONTROLLER_BASE_URL 仍为占位符，请先设置 HOME_CONTROLLER_BASE_URL 或直接修改 .env.worker。"
  exit 2
fi

if [[ -z "${TELEGRAM_BOT_TOKEN:-}" ]]; then
  echo "[error] WORKER TELEGRAM_BOT_TOKEN 未配置。"
  exit 2
fi
if [[ -z "${WORKER_SHARED_TOKEN:-}" ]]; then
  echo "[error] WORKER_SHARED_TOKEN 未配置。"
  exit 2
fi

export TELEGRAM_BOT_TOKEN
export WORKER_SHARED_TOKEN
export PYTHONPATH="$ROOT_DIR/src:${PYTHONPATH:-}"
python3 -m ai_employees.worker.main
