from __future__ import annotations

from datetime import datetime
import secrets
from typing import Awaitable, Callable

from ai_employees.common.models import (
    EmployeeType,
    JobCreateRequest,
    JobRecord,
    JobRiskLevel,
    JobStatus,
)
from ai_employees.common.store import JobStore

Notifier = Callable[[int, str], Awaitable[None]]


class ControllerService:
    def __init__(self, store: JobStore):
        self._store = store
        self._notifier: Notifier | None = None

    def bind_notifier(self, notifier: Notifier) -> None:
        self._notifier = notifier

    def list_jobs(self, limit: int = 20) -> list[JobRecord]:
        return self._store.list_jobs(limit=limit)

    def get_job(self, job_id: str) -> JobRecord | None:
        return self._store.get_job(job_id)

    def create_job(
        self,
        request: JobCreateRequest,
        created_by_chat_id: int,
        created_by_user_id: int,
    ) -> JobRecord:
        risk_level, approval_required = self._evaluate_risk(request.employee, request.goal)
        return self._create_and_store_job(
            employee=request.employee,
            goal=request.goal,
            constraints=request.constraints,
            risk_level=risk_level,
            approval_required=approval_required,
            created_by_chat_id=created_by_chat_id,
            created_by_user_id=created_by_user_id,
            created_message="任务已创建",
        )

    def create_b_control_job(
        self,
        action: str,
        created_by_chat_id: int,
        created_by_user_id: int,
    ) -> JobRecord:
        normalized = action.strip().lower()
        action_map: dict[str, tuple[str, JobRiskLevel, bool]] = {
            "snapshot": ("[CONTROL] 获取B策略状态", JobRiskLevel.LOW, False),
            "promote_candidate": (
                "[CONTROL] 发布B候选策略",
                JobRiskLevel.HIGH,
                True,
            ),
            "discard_candidate": (
                "[CONTROL] 放弃B候选策略",
                JobRiskLevel.HIGH,
                True,
            ),
        }
        definition = action_map.get(normalized)
        if not definition:
            raise ValueError(f"不支持的B控制动作: {action}")

        goal, risk_level, approval_required = definition
        return self._create_and_store_job(
            employee=EmployeeType.B,
            goal=goal,
            constraints=[f"control_action:{normalized}"],
            risk_level=risk_level,
            approval_required=approval_required,
            created_by_chat_id=created_by_chat_id,
            created_by_user_id=created_by_user_id,
            created_message=f"B控制任务已创建: {normalized}",
        )

    def approve_job(self, job_id: str, approver: str) -> JobRecord | None:
        job = self._store.get_job(job_id)
        if not job:
            return None
        if job.status != JobStatus.AWAITING_APPROVAL:
            return job
        return self._store.update_status(
            job_id=job_id,
            status=JobStatus.QUEUED,
            source=f"controller:{approver}",
            message="已审批通过，进入执行队列",
        )

    def reject_job(self, job_id: str, approver: str) -> JobRecord | None:
        return self._store.update_status(
            job_id=job_id,
            status=JobStatus.REJECTED,
            source=f"controller:{approver}",
            message="审批拒绝",
        )

    def claim_job(self, employee: EmployeeType, worker_id: str) -> JobRecord | None:
        return self._store.claim_next_job(employee=employee.value, worker_id=worker_id)

    async def report_status(
        self,
        job_id: str,
        worker_id: str,
        status: JobStatus,
        message: str,
        artifacts: list[str],
    ) -> JobRecord | None:
        job = self._store.append_event(
            job_id=job_id,
            source=f"worker:{worker_id}",
            status=status,
            message=message,
            artifacts=artifacts,
        )
        if not job or not self._notifier:
            return job
        summary = message or status.value
        await self._notifier(
            job.created_by_chat_id,
            (
                f"📣 Job `{job.job_id}` 更新\n"
                f"员工: {job.employee.value}\n"
                f"状态: {status.value}\n"
                f"摘要: {summary}"
            ),
        )
        return job

    def _create_and_store_job(
        self,
        *,
        employee: EmployeeType,
        goal: str,
        constraints: list[str],
        risk_level: JobRiskLevel,
        approval_required: bool,
        created_by_chat_id: int,
        created_by_user_id: int,
        created_message: str,
    ) -> JobRecord:
        initial_status = (
            JobStatus.AWAITING_APPROVAL if approval_required else JobStatus.QUEUED
        )
        job = JobRecord(
            job_id=self._generate_job_id(),
            employee=employee,
            goal=goal,
            constraints=constraints,
            risk_level=risk_level,
            approval_required=approval_required,
            status=initial_status,
            created_by_chat_id=created_by_chat_id,
            created_by_user_id=created_by_user_id,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
            events=[],
        )
        job = self._store.create_job(job)
        self._store.append_event(
            job_id=job.job_id,
            source="controller",
            status=initial_status,
            message=created_message,
            artifacts=[],
        )
        return job

    @staticmethod
    def _generate_job_id() -> str:
        stamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
        suffix = secrets.token_hex(2)
        return f"J{stamp}-{suffix}"

    @staticmethod
    def _evaluate_risk(employee: EmployeeType, goal: str) -> tuple[JobRiskLevel, bool]:
        content = goal.lower()
        high_risk_keywords_by_employee: dict[EmployeeType, list[str]] = {
            EmployeeType.A: [
                "prod",
                "master",
                "deploy",
                "发布",
                "上线",
                "nacos",
                "xxl-job",
                "jenkins",
                "token",
                "密钥",
                "删除",
            ],
            EmployeeType.B: [
                "交易",
                "出售",
                "买入",
                "丢弃",
                "分解",
                "账号",
                "密码",
                "改绑",
                "充值",
            ],
        }

        medium_risk_keywords = ["merge", "rebase", "回滚", "跨服", "高价值"]

        if any(keyword in content for keyword in high_risk_keywords_by_employee[employee]):
            return JobRiskLevel.HIGH, True
        if any(keyword in content for keyword in medium_risk_keywords):
            return JobRiskLevel.MEDIUM, False
        return JobRiskLevel.LOW, False
