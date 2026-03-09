from __future__ import annotations

import asyncio
from typing import Any

from ai_employees.common.models import EmployeeType, JobStatus

from .client import ControllerClient
from .config import WorkerConfig
from .executor import execute_job
from .training import BTrainingManager


class WorkerRuntime:
    def __init__(self, config: WorkerConfig):
        self.config = config
        self.paused = False
        self.client = ControllerClient(
            base_url=config.controller_base_url,
            shared_token=config.worker_shared_token,
        )
        self.training_manager: BTrainingManager | None = None
        if config.employee == EmployeeType.B and config.enable_b_training:
            self.training_manager = BTrainingManager(
                enabled=True,
                scorecard_path=config.b_scorecard_path,
                strategy_state_path=config.b_strategy_state_path,
                samples_path=config.b_training_samples_path,
            )

    async def run_forever(self) -> None:
        while True:
            if not self.paused:
                try:
                    await self.poll_once()
                except Exception as exc:  # noqa: BLE001
                    print(
                        f"[warn] worker loop error: worker_id={self.config.worker_id}, error={exc}"
                    )
            await asyncio.sleep(self.config.poll_interval_seconds)

    async def poll_once(self) -> bool:
        job = await self.client.claim_job(
            worker_id=self.config.worker_id,
            employee=self.config.employee,
        )
        if not job:
            return False

        summary = ""
        artifacts: list[str] = []
        payload: dict[str, Any] = {}
        status = JobStatus.DONE

        control_action = self._extract_control_action(job.constraints)
        should_update_training = control_action is None

        if control_action:
            status, summary = self._execute_control_action(
                action=control_action,
                operator=str(job.created_by_user_id),
            )
        else:
            try:
                summary, artifacts, payload = execute_job(
                    job=job,
                    employee=self.config.employee,
                    local_exec_script=self.config.local_exec_script,
                )
            except Exception as exc:  # noqa: BLE001
                status = JobStatus.FAILED
                summary = f"执行失败: {exc}"
                payload = {
                    "completion_rate": 0,
                    "exception_count": 1,
                    "approval_violations": 0,
                    "net_gain_score": 30,
                }

        if should_update_training:
            training_note = self._update_training(
                job_id=job.job_id,
                status=status,
                payload=payload,
            )
            if training_note:
                summary = f"{summary}\n{training_note}"

        await self.client.report(
            worker_id=self.config.worker_id,
            job_id=job.job_id,
            status=status,
            message=summary,
            artifacts=artifacts,
        )
        return True

    def get_training_snapshot(self) -> dict[str, Any] | None:
        if not self.training_manager:
            return None
        return self.training_manager.get_snapshot()

    def promote_candidate(self, operator: str) -> dict[str, Any] | None:
        if not self.training_manager:
            return None
        return self.training_manager.promote_candidate(operator=operator)

    def discard_candidate(self, operator: str) -> dict[str, Any] | None:
        if not self.training_manager:
            return None
        return self.training_manager.discard_candidate(operator=operator)

    def _execute_control_action(self, action: str, operator: str) -> tuple[JobStatus, str]:
        if not self.training_manager:
            return JobStatus.FAILED, "B训练管理器未启用，无法执行控制动作"

        if action == "snapshot":
            snapshot = self.training_manager.get_snapshot()
            return JobStatus.DONE, _format_snapshot(snapshot)

        if action == "promote_candidate":
            snapshot = self.training_manager.promote_candidate(operator=operator)
            return JobStatus.DONE, f"已处理发布候选策略\n{_format_snapshot(snapshot)}"

        if action == "discard_candidate":
            snapshot = self.training_manager.discard_candidate(operator=operator)
            return JobStatus.DONE, f"已处理放弃候选策略\n{_format_snapshot(snapshot)}"

        return JobStatus.FAILED, f"不支持的控制动作: {action}"

    def _extract_control_action(self, constraints: list[str]) -> str | None:
        for constraint in constraints:
            prefix = "control_action:"
            if constraint.startswith(prefix):
                action = constraint[len(prefix) :].strip().lower()
                if action:
                    return action
        return None

    def _update_training(
        self,
        *,
        job_id: str,
        status: JobStatus,
        payload: dict[str, Any],
    ) -> str:
        if not self.training_manager:
            return ""

        try:
            snapshot = self.training_manager.record_execution(
                job_id=job_id,
                status=status,
                payload=payload,
            )
        except Exception as exc:  # noqa: BLE001
            return f"训练记录异常: {exc}"

        if not snapshot.get("enabled"):
            return ""

        note = snapshot.get("notes", "")
        base = (
            "训练状态: "
            f"score={snapshot.get('last_score', 0)} | "
            f"avg5={snapshot.get('avg_score_5', 0)} | "
            f"active={snapshot.get('active_strategy_version', '-')} | "
            f"candidate={snapshot.get('candidate_strategy_version', '-')} | "
            f"stage={snapshot.get('candidate_stage', '-')}"
        )
        if note:
            return f"{base}\n训练备注: {note}"
        return base


def _format_snapshot(snapshot: dict[str, Any]) -> str:
    return (
        "策略状态\n"
        f"active: {snapshot.get('active_strategy_version', '-')}\n"
        f"candidate: {snapshot.get('candidate_strategy_version', '-')}\n"
        f"stage: {snapshot.get('candidate_stage', '-')}\n"
        f"last_score: {snapshot.get('last_score', 0)}\n"
        f"avg_score_5: {snapshot.get('avg_score_5', 0)}\n"
        f"recent_failures: {snapshot.get('recent_failures', 0)}\n"
        f"notes: {snapshot.get('notes', '-') or '-'}"
    )
