# 员工B训练与进化工作流

## 目标
让员工B持续变强，但避免“自我漂移”和高风险误操作。

## 原则
- 员工B可“自主复盘”，不可“自主上线新策略”。
- 策略升级必须由总控/人工审批发布。
- 先小流量验证，再全量应用。
- 推荐禁用B本地策略控制命令，仅通过总控下发。

## 闭环流程
1. 执行任务：按 SOP 执行并产生日志。
2. 样本入库：记录收益、消耗、异常、审批动作。
3. 自动复盘：输出改进建议与候选策略。
4. 影子评估：总控对比新旧策略得分。
5. 小流量验证：仅 10%-20% 任务使用新策略。
6. 达标发布：候选策略进入 `ready_for_promotion` 后人工发布。
7. 失败回滚：连续失败达到阈值立即回滚候选策略。

## 评分模型
使用 `config/employee_b_scorecard.yaml`：
- completion_rate（目标达成率）
- net_gain（净收益）
- stability（稳定性）
- compliance（合规率）

## 最小数据样本
每个任务结束后至少记录：
- `job_id`
- `strategy_version`
- `completion_rate`
- `net_gain`
- `exception_count`
- `approval_violations`
- `score`

## 运行时状态
- `active_strategy_version`：当前生效策略。
- `candidate_strategy_version`：候选策略。
- `candidate_stage`：`none | shadow | ready_for_promotion`。

## Telegram 协作建议
- `/task B <内容>` 创建任务。
- `/status <job_id>` 查看执行状态。
- `/approve <job_id>` 允许高风险动作继续。
- `/reject <job_id>` 拒绝高风险动作并终止任务。

## 总控统一策略管控
- `/b_strategy`：总控创建“策略状态快照”控制任务。
- `/b_promote`：总控创建“发布候选策略”控制任务（需审批）。
- `/b_discard`：总控创建“放弃候选策略”控制任务（需审批）。
- 上述控制动作会作为 B 员工任务下发，并写入统一审计链路。
