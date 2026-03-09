#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

# 优先从 launchctl 读取家里总控地址，供 .env.worker 展开使用
if [[ -z "${HOME_CONTROLLER_BASE_URL:-}" ]]; then
  HOME_CONTROLLER_BASE_URL="$(launchctl getenv HOME_CONTROLLER_BASE_URL || true)"
fi
export HOME_CONTROLLER_BASE_URL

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

# 若 .env.worker 仍展开为占位符，但 launchctl 已有真实值，则自动覆盖
if [[ "$worker_employee" == "A" ]] && [[ "${CONTROLLER_BASE_URL:-}" == *"__HOME_CONTROLLER_HOST__"* ]] && [[ -n "${HOME_CONTROLLER_BASE_URL:-}" ]]; then
  CONTROLLER_BASE_URL="$HOME_CONTROLLER_BASE_URL"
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
export CONTROLLER_BASE_URL
export PYTHONPATH="$ROOT_DIR/src:${PYTHONPATH:-}"
python3 -m ai_employees.worker.main
