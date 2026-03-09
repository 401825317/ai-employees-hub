# ai-employees-hub

3员工协同脚手架（总控 + 项目A + 项目B），支持你当前的 2 Bot / 2 机器部署形态。

## 快速开始
1. 安装依赖：
   ```bash
   cd ai-employees-hub
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. 按 `docs/DEPLOYMENT.md` 配置并启动。

## 目录
- `src/ai_employees/controller`：总控 API + Telegram 总控命令
- `src/ai_employees/worker`：A/B 员工执行器 + Worker 命令
- `src/ai_employees/common`：任务协议与持久化
- `config/controller_prompt.md`：总控员工提示词模板
- `config/employee_a_prompt.md`：A员工（公司研发）增强提示词
- `config/employee_b_prompt.md`：B员工（代玩分身）增强提示词
- `config/employee_b_sop.yaml`：B员工执行SOP模板
- `config/employee_b_scorecard.yaml`：B员工训练评分模板
- `config/router_rules.yaml`：路由与高风险关键词样例
- `docs/DEPLOYMENT.md`：双机部署指南
- `docs/A_EXECUTION_CHECKLIST.md`：A员工执行检查清单
- `docs/B_TRAINING_WORKFLOW.md`：B员工训练工作流
- `docs/MIGRATION_TO_HOME_CONTROLLER.md`：公司机A-only迁移指引

## 任务协议（核心字段）
- `job_id`
- `employee`: `A | B`
- `risk_level`: `L | M | H`
- `approval_required`: `true | false`
- `status`: `awaiting_approval | queued | running | done | failed | rejected`

## B员工训练（已接入运行时）
- 每次 B 任务执行后自动落评分样本。
- 自动维护候选策略阶段：`none | shadow | ready_for_promotion`。
- 不自动升版；需人工执行 `/promote_candidate`。
- 训练状态命令：`/strategy`。

## 总控统一指挥 B 策略控制
- `/b_strategy`：由总控创建控制任务，请 B 回传当前策略状态。
- `/b_promote`：由总控创建发布候选策略控制任务（默认审批态）。
- `/b_discard`：由总控创建放弃候选策略控制任务（默认审批态）。
- 使用流程：创建控制任务 -> `/approve <job_id>` -> B 执行并回传。
- 建议在 B 机器设置 `DISABLE_LOCAL_B_STRATEGY_COMMANDS=true`，只保留总控入口。

## 公司机 A-only 运维脚本
- `scripts/company_status.sh`：查看公司机角色/凭证/家里总控连通状态。
- `scripts/set_home_controller_base_url.sh`：设置 `HOME_CONTROLLER_BASE_URL` 并做健康检查。

## 说明
- 默认执行器是占位逻辑，用于先打通调度链路。
- 若要接入真实动作，配置 `LOCAL_EXEC_SCRIPT`，脚本接收一个 `job_json_path` 参数。
- `LOCAL_EXEC_SCRIPT` stdout 若返回 JSON，可包含：
  - `summary`
  - `artifacts`
  - `completion_rate`
  - `net_gain`
  - `exception_count`
  - `approval_violations`
  - `net_gain_score`
