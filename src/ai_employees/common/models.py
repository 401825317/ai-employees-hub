from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class EmployeeType(str, Enum):
    A = "A"
    B = "B"


class JobRiskLevel(str, Enum):
    LOW = "L"
    MEDIUM = "M"
    HIGH = "H"


class JobStatus(str, Enum):
    AWAITING_APPROVAL = "awaiting_approval"
    QUEUED = "queued"
    RUNNING = "running"
    BLOCKED = "blocked"
    DONE = "done"
    FAILED = "failed"
    REJECTED = "rejected"


class JobEvent(BaseModel):
    source: str
    status: JobStatus
    message: str = ""
    created_at: datetime = Field(default_factory=datetime.utcnow)


class JobCreateRequest(BaseModel):
    employee: EmployeeType
    goal: str
    constraints: list[str] = Field(default_factory=list)


class JobRecord(BaseModel):
    job_id: str
    employee: EmployeeType
    goal: str
    constraints: list[str] = Field(default_factory=list)
    risk_level: JobRiskLevel
    approval_required: bool
    status: JobStatus
    created_by_chat_id: int
    created_by_user_id: int
    assigned_worker_id: str | None = None
    result_summary: str = ""
    artifacts: list[str] = Field(default_factory=list)
    events: list[JobEvent] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class JobClaimRequest(BaseModel):
    worker_id: str
    employee: EmployeeType


class JobReportRequest(BaseModel):
    worker_id: str
    job_id: str
    status: JobStatus
    message: str = ""
    artifacts: list[str] = Field(default_factory=list)
    payload: dict[str, Any] = Field(default_factory=dict)


class JobReportResponse(BaseModel):
    ok: bool
    message: str = ""


class JobClaimResponse(BaseModel):
    job: JobRecord | None = None
