#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

if [[ -f .env.controller ]]; then
  set +u
  set -a
  source .env.controller
  set +a
  set -u
fi

if [[ -z "${TELEGRAM_BOT_TOKEN:-}" ]]; then
  TELEGRAM_BOT_TOKEN="$(launchctl getenv CONTROLLER_TELEGRAM_BOT_TOKEN || true)"
fi
if [[ -z "${WORKER_SHARED_TOKEN:-}" ]]; then
  WORKER_SHARED_TOKEN="$(launchctl getenv WORKER_SHARED_TOKEN || true)"
fi

if [[ "${DISABLE_LOCAL_CONTROLLER:-false}" == "true" ]]; then
  echo "[blocked] 当前机器已配置为 A-only，不允许启动总控。"
  exit 2
fi

if [[ -z "${TELEGRAM_BOT_TOKEN:-}" ]]; then
  echo "[error] CONTROLLER TELEGRAM_BOT_TOKEN 未配置，拒绝启动总控。"
  exit 2
fi
if [[ -z "${WORKER_SHARED_TOKEN:-}" ]]; then
  echo "[error] WORKER_SHARED_TOKEN 未配置，拒绝启动总控。"
  exit 2
fi

export TELEGRAM_BOT_TOKEN
export WORKER_SHARED_TOKEN
export PYTHONPATH="$ROOT_DIR/src:${PYTHONPATH:-}"
python3 -m ai_employees.controller.app
