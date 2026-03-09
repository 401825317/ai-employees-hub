#!/usr/bin/env bash
set -euo pipefail

usage() {
  echo "用法: $0 <home_controller_base_url> [--skip-check]"
  echo "示例: $0 http://100.101.102.103:8701"
}

if [[ $# -lt 1 ]]; then
  usage
  exit 2
fi

base_url="$1"
skip_check="false"
if [[ "${2:-}" == "--skip-check" ]]; then
  skip_check="true"
fi

if [[ "$base_url" != http://* && "$base_url" != https://* ]]; then
  echo "[error] 地址必须以 http:// 或 https:// 开头"
  exit 2
fi

base_url="${base_url%/}"
launchctl setenv HOME_CONTROLLER_BASE_URL "$base_url"

echo "[ok] HOME_CONTROLLER_BASE_URL 已设置"
echo "[info] HOME_CONTROLLER_BASE_URL=$base_url"

if [[ "$skip_check" == "true" ]]; then
  echo "[skip] 已跳过连通性检查"
  exit 0
fi

if command -v curl >/dev/null 2>&1; then
  set +e
  health_json="$(curl -fsS --max-time 5 "$base_url/health" 2>/tmp/home_controller_health_err.log)"
  rc=$?
  set -e
  if [[ $rc -ne 0 ]]; then
    echo "[warn] 无法访问 $base_url/health"
    cat /tmp/home_controller_health_err.log || true
    exit 1
  fi
  echo "[ok] 连通性检查通过: $health_json"
else
  echo "[warn] 未检测到 curl，跳过连通性检查"
fi
