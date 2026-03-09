from __future__ import annotations

import httpx

from ai_employees.common.models import (
    EmployeeType,
    JobClaimResponse,
    JobReportRequest,
    JobReportResponse,
    JobStatus,
)


class ControllerClient:
    def __init__(self, base_url: str, shared_token: str, timeout: float = 15.0):
        self._base_url = base_url.rstrip("/")
        self._headers = {"X-Worker-Token": shared_token}
        self._timeout = timeout

    async def claim_job(self, worker_id: str, employee: EmployeeType):
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            response = await client.post(
                f"{self._base_url}/api/v1/worker/claim",
                headers=self._headers,
                json={"worker_id": worker_id, "employee": employee.value},
            )
            response.raise_for_status()
            payload = JobClaimResponse.model_validate(response.json())
            return payload.job

    async def report(
        self,
        worker_id: str,
        job_id: str,
        status: JobStatus,
        message: str,
        artifacts: list[str],
    ) -> JobReportResponse:
        request = JobReportRequest(
            worker_id=worker_id,
            job_id=job_id,
            status=status,
            message=message,
            artifacts=artifacts,
        )
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            response = await client.post(
                f"{self._base_url}/api/v1/worker/report",
                headers=self._headers,
                json=request.model_dump(mode="json"),
            )
            response.raise_for_status()
            return JobReportResponse.model_validate(response.json())
