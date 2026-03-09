# 三员工部署说明（2 Bot 承载）

## 1. 结构
- 总控员工：运行在当前机器（同 Bot-1）。
- 项目A员工：运行在当前机器（可与总控同进程或独立 Worker）。
- 项目B员工：运行在家里台式机（Bot-2）。

## 2. 当前机器（总控 + A）
1. 安装依赖：
   ```bash
   cd ai-employees-hub
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. 准备总控配置：
   ```bash
   cp .env.controller.example .env.controller
   ```
3. 填写 `.env.controller`：
   - `TELEGRAM_BOT_TOKEN`：总控 Bot Token（Bot-1）
   - `WORKER_SHARED_TOKEN`：与 Worker 通讯共享密钥
   - `ALLOWED_CHAT_IDS`：建议仅填你自己的 chat id
4. 启动总控：
   ```bash
   ./scripts/run_controller.sh
   ```

## 3. 当前机器（项目A员工）
1. 准备 Worker 配置：
   ```bash
   cp .env.worker.example .env.worker
   ```
2. 填写 `.env.worker`：
   - `TELEGRAM_BOT_TOKEN`：A员工Bot（可与总控不同，建议独立）
   - `CONTROLLER_BASE_URL`：`http://<总控IP>:8701`
   - `WORKER_SHARED_TOKEN`：与总控一致
   - `WORKER_ID=worker-a-01`
   - `WORKER_EMPLOYEE=A`
3. 启动A员工：
   ```bash
   ./scripts/run_worker.sh
   ```

## 4. 家里台式机（项目B员工）
将 `ai-employees-hub` 目录同步过去（git/scp均可），按“项目A员工”同样步骤执行，区别是：
- `WORKER_ID=worker-b-01`
- `WORKER_EMPLOYEE=B`
- `TELEGRAM_BOT_TOKEN` 使用 Bot-2
- `ENABLE_B_TRAINING=true`
- `B_SCORECARD_PATH=./config/employee_b_scorecard.yaml`
- `B_STRATEGY_STATE_PATH=./data/worker_b_strategy_state.json`
- `B_TRAINING_SAMPLES_PATH=./data/worker_b_training_samples.json`
- `DISABLE_LOCAL_B_STRATEGY_COMMANDS=true`（推荐，强制总控入口）

## 5. 跨机器连通建议
- 推荐使用 Tailscale/ZeroTier，让家里机可访问当前机器的 `8701`。
- 若不能直连，可把总控部署到可公网访问的主机。

## 6. Telegram 命令
总控机器人（Bot-1）：
- `/task A <内容>`
- `/task B <内容>`
- `/status <job_id>`
- `/approve <job_id>`
- `/reject <job_id>`
- `/jobs`
- `/b_strategy`（通过总控向B下发“获取策略状态”控制任务）
- `/b_promote`（通过总控创建“发布候选策略”控制任务，默认需审批）
- `/b_discard`（通过总控创建“放弃候选策略”控制任务，默认需审批）

Worker机器人（Bot-1/Bot-2）：
- `/pause`
- `/resume`
- `/runonce`
- `/health`

B员工本地命令（Bot-2）：
- 当 `DISABLE_LOCAL_B_STRATEGY_COMMANDS=true`：本地策略命令不注册，仅保留总控入口。
- 当 `DISABLE_LOCAL_B_STRATEGY_COMMANDS=false`：可用 `/strategy`、`/promote_candidate`、`/discard_candidate`（仅调试建议）。

## 7. 风险控制
- 员工A高风险关键词（如 `prod/master/deploy/上线`）默认进入审批态。
- 员工B高风险关键词（如 `交易/买入/出售/充值/账号`）默认进入审批态。
- 高风险任务仅在总控 `/approve` 后进入执行队列。
- 总控下发的 B 策略发布/放弃控制任务默认进入审批态。

## 8. B训练状态文件
- `B_STRATEGY_STATE_PATH`：保存 active/candidate/stage/均分等状态。
- `B_TRAINING_SAMPLES_PATH`：保存每次任务评分样本（最近200条）。
