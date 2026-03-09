from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from threading import Lock

from .models import JobEvent, JobRecord, JobStatus


class JobStore:
    def __init__(self, file_path: str):
        self._path = Path(file_path)
        self._lock = Lock()
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._jobs: dict[str, JobRecord] = {}
        self._load()

    def _load(self) -> None:
        if not self._path.exists():
            return
        raw = json.loads(self._path.read_text(encoding="utf-8"))
        self._jobs = {item["job_id"]: JobRecord.model_validate(item) for item in raw}

    def _save(self) -> None:
        payload = [job.model_dump(mode="json") for job in self._jobs.values()]
        self._path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def create_job(self, job: JobRecord) -> JobRecord:
        with self._lock:
            self._jobs[job.job_id] = job
            self._save()
            return job

    def list_jobs(self, limit: int = 20) -> list[JobRecord]:
        with self._lock:
            jobs = sorted(
                self._jobs.values(),
                key=lambda current: current.created_at,
                reverse=True,
            )
            return jobs[:limit]

    def get_job(self, job_id: str) -> JobRecord | None:
        with self._lock:
            return self._jobs.get(job_id)

    def claim_next_job(self, employee: str, worker_id: str) -> JobRecord | None:
        with self._lock:
            ordered = sorted(self._jobs.values(), key=lambda current: current.created_at)
            for job in ordered:
                if job.employee.value != employee:
                    continue
                if job.status != JobStatus.QUEUED:
                    continue
                job.assigned_worker_id = worker_id
                job.status = JobStatus.RUNNING
                job.updated_at = datetime.utcnow()
                job.events.append(
                    JobEvent(
                        source=f"worker:{worker_id}",
                        status=JobStatus.RUNNING,
                        message="任务已领取并开始执行",
                    )
                )
                self._save()
                return job
            return None

    def append_event(
        self,
        job_id: str,
        source: str,
        status: JobStatus,
        message: str,
        artifacts: list[str] | None = None,
    ) -> JobRecord | None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return None
            job.status = status
            job.updated_at = datetime.utcnow()
            if message:
                job.result_summary = message
            if artifacts:
                job.artifacts.extend(artifacts)
            job.events.append(JobEvent(source=source, status=status, message=message))
            self._save()
            return job

    def update_status(
        self,
        job_id: str,
        status: JobStatus,
        source: str,
        message: str,
    ) -> JobRecord | None:
        return self.append_event(
            job_id=job_id,
            source=source,
            status=status,
            message=message,
            artifacts=None,
        )
