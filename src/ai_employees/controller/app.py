from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import JSONResponse

from ai_employees.common.models import (
    JobClaimRequest,
    JobClaimResponse,
    JobRecord,
    JobReportRequest,
    JobReportResponse,
)
from ai_employees.common.store import JobStore

from .bot import build_telegram_application
from .config import ControllerConfig
from .service import ControllerService


def create_app() -> FastAPI:
    config = ControllerConfig.from_env()
    store = JobStore(config.data_path)
    service = ControllerService(store)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        application = None
        if config.telegram_bot_token:
            application = build_telegram_application(service=service, config=config)
            await application.initialize()
            await application.start()
            await application.updater.start_polling()
            service.bind_notifier(application.bot.send_message)
        yield
        if application:
            await application.updater.stop()
            await application.stop()
            await application.shutdown()

    app = FastAPI(title="AI Employees Controller", lifespan=lifespan)

    def get_service() -> ControllerService:
        return service

    def verify_worker_token(x_worker_token: str = Header(default="")) -> None:
        if not config.worker_shared_token:
            raise HTTPException(status_code=500, detail="WORKER_SHARED_TOKEN 未配置")
        if x_worker_token != config.worker_shared_token:
            raise HTTPException(status_code=401, detail="worker token 无效")

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/v1/jobs", response_model=list[JobRecord])
    async def list_jobs(
        limit: int = Query(default=20, ge=1, le=100),
        service_: ControllerService = Depends(get_service),
    ) -> list[JobRecord]:
        return service_.list_jobs(limit=limit)

    @app.get("/api/v1/jobs/{job_id}", response_model=JobRecord)
    async def get_job(
        job_id: str,
        service_: ControllerService = Depends(get_service),
    ) -> JobRecord:
        record = service_.get_job(job_id)
        if not record:
            raise HTTPException(status_code=404, detail="job not found")
        return record

    @app.post(
        "/api/v1/worker/claim",
        dependencies=[Depends(verify_worker_token)],
        response_model=JobClaimResponse,
    )
    async def claim_job(
        request: JobClaimRequest,
        service_: ControllerService = Depends(get_service),
    ) -> JobClaimResponse:
        claimed = service_.claim_job(employee=request.employee, worker_id=request.worker_id)
        return JobClaimResponse(job=claimed)

    @app.post(
        "/api/v1/worker/report",
        dependencies=[Depends(verify_worker_token)],
        response_model=JobReportResponse,
    )
    async def report_job(
        request: JobReportRequest,
        service_: ControllerService = Depends(get_service),
    ) -> JobReportResponse:
        job = await service_.report_status(
            job_id=request.job_id,
            worker_id=request.worker_id,
            status=request.status,
            message=request.message,
            artifacts=request.artifacts,
        )
        if not job:
            return JobReportResponse(ok=False, message="job not found")
        return JobReportResponse(ok=True, message="ok")

    @app.exception_handler(Exception)
    async def unhandled_error(_, exc: Exception):
        return JSONResponse(status_code=500, content={"detail": str(exc)})

    return app


if __name__ == "__main__":
    import uvicorn

    cfg = ControllerConfig.from_env()
    uvicorn.run(
        "ai_employees.controller.app:create_app",
        factory=True,
        host=cfg.host,
        port=cfg.port,
        reload=False,
    )
