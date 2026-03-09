from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class ControllerConfig:
    telegram_bot_token: str
    worker_shared_token: str
    allowed_chat_ids: set[int]
    host: str
    port: int
    data_path: str

    @classmethod
    def from_env(cls) -> "ControllerConfig":
        token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        shared_token = os.getenv("WORKER_SHARED_TOKEN", "").strip()
        allowed_raw = os.getenv("ALLOWED_CHAT_IDS", "").strip()
        allowed_chat_ids = {
            int(item.strip())
            for item in allowed_raw.split(",")
            if item.strip() and item.strip().lstrip("-").isdigit()
        }

        return cls(
            telegram_bot_token=token,
            worker_shared_token=shared_token,
            allowed_chat_ids=allowed_chat_ids,
            host=os.getenv("CONTROLLER_HOST", "0.0.0.0").strip(),
            port=int(os.getenv("CONTROLLER_PORT", "8701").strip()),
            data_path=os.getenv(
                "CONTROLLER_DATA_PATH", "./data/controller_jobs.json"
            ).strip(),
        )
