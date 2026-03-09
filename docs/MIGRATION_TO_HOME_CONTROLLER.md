# 迁移方案：家里台式机接管“总控 + B员工”

## 当前状态（已完成）
- 公司机已切为 A-only Worker。
- 公司机已移除总控/B token，仅保留 A token + WORKER_SHARED_TOKEN。
- 公司机 `run_controller.sh` 已被本地禁用（防误启动）。

## 你在家里台式机要做的事

### 1) 环境变量（建议用 launchctl）
```bash
launchctl setenv CONTROLLER_TELEGRAM_BOT_TOKEN '<总控BotToken>'
launchctl setenv B_WORKER_TELEGRAM_BOT_TOKEN '<B员工BotToken>'
launchctl setenv WORKER_SHARED_TOKEN '<与公司机相同的共享密钥>'
```

### 2) 家里机总控配置 `.env.controller`
```env
DISABLE_LOCAL_CONTROLLER=false
TELEGRAM_BOT_TOKEN=${CONTROLLER_TELEGRAM_BOT_TOKEN:-}
WORKER_SHARED_TOKEN=${WORKER_SHARED_TOKEN:-}
ALLOWED_CHAT_IDS=
CONTROLLER_HOST=0.0.0.0
CONTROLLER_PORT=8701
CONTROLLER_DATA_PATH=./data/controller_jobs.json
```

### 3) 家里机 B员工配置 `.env.worker`
```env
TELEGRAM_BOT_TOKEN=${B_WORKER_TELEGRAM_BOT_TOKEN:-}
CONTROLLER_BASE_URL=http://127.0.0.1:8701
WORKER_SHARED_TOKEN=${WORKER_SHARED_TOKEN:-}
WORKER_ID=worker-b-home-01
WORKER_EMPLOYEE=B
ALLOWED_CHAT_IDS=
POLL_INTERVAL_SECONDS=15
LOCAL_EXEC_SCRIPT=
ENABLE_B_TRAINING=true
B_SCORECARD_PATH=./config/employee_b_scorecard.yaml
B_STRATEGY_STATE_PATH=./data/worker_b_strategy_state.json
B_TRAINING_SAMPLES_PATH=./data/worker_b_training_samples.json
DISABLE_LOCAL_B_STRATEGY_COMMANDS=true
```

### 4) 家里机启动顺序
```bash
./scripts/run_controller.sh
./scripts/run_worker.sh
```

### 5) 公司机 A worker 指向家里总控
公司机执行（只需一次）：
```bash
./scripts/set_home_controller_base_url.sh 'http://<家里总控可达地址>:8701'
```

> 推荐 `<家里总控可达地址>` 使用 Tailscale/ZeroTier 内网地址。

## 公司机状态体检
可随时在公司机执行：
```bash
./scripts/company_status.sh
```

会输出：
- 公司机是否 A-only
- 本地总控是否禁用
- HOME_CONTROLLER_BASE_URL 是否已设置
- A token / shared token 状态
- 家里总控 `/health` 连通性

## 验证
- 总控 Bot: `/start`、`/jobs`、`/b_strategy`
- 公司机 A worker: `/health`
- 提交 `/task A ...`，观察公司机 A worker 领取执行
