from __future__ import annotations

import asyncio

from .bot import build_worker_application
from .config import WorkerConfig
from .runtime import WorkerRuntime


async def _run() -> None:
    config = WorkerConfig.from_env()
    if not config.telegram_bot_token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN 未配置")
    if not config.worker_shared_token:
        raise RuntimeError("WORKER_SHARED_TOKEN 未配置")
    if config.employee.value == "A" and "__HOME_CONTROLLER_HOST__" in config.controller_base_url:
        raise RuntimeError("CONTROLLER_BASE_URL 仍为占位符，请先配置家里总控地址")

    runtime = WorkerRuntime(config)
    application = build_worker_application(runtime=runtime, config=config)

    await application.initialize()
    await application.start()
    await application.updater.start_polling()

    worker_task = asyncio.create_task(runtime.run_forever())
    try:
        await asyncio.Event().wait()
    finally:
        worker_task.cancel()
        await application.updater.stop()
        await application.stop()
        await application.shutdown()


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()
