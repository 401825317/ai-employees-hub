#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

controller_disabled="unknown"
if [[ -f .env.controller ]]; then
  controller_disabled="$(awk -F= '/^DISABLE_LOCAL_CONTROLLER=/{print $2}' .env.controller | tail -n1)"
  [[ -z "$controller_disabled" ]] && controller_disabled="unknown"
fi

home_controller_url="$(launchctl getenv HOME_CONTROLLER_BASE_URL || true)"
a_token="$(launchctl getenv A_WORKER_TELEGRAM_BOT_TOKEN || true)"
controller_token="$(launchctl getenv CONTROLLER_TELEGRAM_BOT_TOKEN || true)"
b_token="$(launchctl getenv B_WORKER_TELEGRAM_BOT_TOKEN || true)"
shared_token="$(launchctl getenv WORKER_SHARED_TOKEN || true)"

echo "company_role=A-only"
echo "local_controller_disabled=$controller_disabled"
echo "home_controller_base_url_set=$([[ -n "$home_controller_url" ]] && echo yes || echo no)"
echo "a_token_set=$([[ -n "$a_token" ]] && echo yes || echo no)"
echo "controller_token_set=$([[ -n "$controller_token" ]] && echo yes || echo no)"
echo "b_token_set=$([[ -n "$b_token" ]] && echo yes || echo no)"
echo "worker_shared_token_set=$([[ -n "$shared_token" ]] && echo yes || echo no)"

if [[ -n "$home_controller_url" ]] && command -v curl >/dev/null 2>&1; then
  set +e
  health_json="$(curl -fsS --max-time 5 "$home_controller_url/health" 2>/tmp/company_status_health_err.log)"
  rc=$?
  set -e
  if [[ $rc -eq 0 ]]; then
    echo "home_controller_health=ok"
    echo "home_controller_health_payload=$health_json"
  else
    echo "home_controller_health=failed"
    cat /tmp/company_status_health_err.log || true
  fi
fi
