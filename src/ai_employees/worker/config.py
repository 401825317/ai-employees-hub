from __future__ import annotations

import os
from dataclasses import dataclass

from ai_employees.common.models import EmployeeType


@dataclass(frozen=True)
class WorkerConfig:
    telegram_bot_token: str
    controller_base_url: str
    worker_shared_token: str
    worker_id: str
    employee: EmployeeType
    poll_interval_seconds: int
    allowed_chat_ids: set[int]
    local_exec_script: str
    enable_b_training: bool
    disable_local_b_strategy_commands: bool
    b_scorecard_path: str
    b_strategy_state_path: str
    b_training_samples_path: str

    @classmethod
    def from_env(cls) -> "WorkerConfig":
        allowed_raw = os.getenv("ALLOWED_CHAT_IDS", "").strip()
        allowed_chat_ids = {
            int(item.strip())
            for item in allowed_raw.split(",")
            if item.strip() and item.strip().lstrip("-").isdigit()
        }
        employee_raw = os.getenv("WORKER_EMPLOYEE", "A").strip().upper()

        return cls(
            telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
            controller_base_url=os.getenv(
                "CONTROLLER_BASE_URL", "http://127.0.0.1:8701"
            ).rstrip("/"),
            worker_shared_token=os.getenv("WORKER_SHARED_TOKEN", "").strip(),
            worker_id=os.getenv("WORKER_ID", "worker-default").strip(),
            employee=EmployeeType(employee_raw),
            poll_interval_seconds=int(os.getenv("POLL_INTERVAL_SECONDS", "15")),
            allowed_chat_ids=allowed_chat_ids,
            local_exec_script=os.getenv("LOCAL_EXEC_SCRIPT", "").strip(),
            enable_b_training=_env_to_bool(os.getenv("ENABLE_B_TRAINING", "true")),
            disable_local_b_strategy_commands=_env_to_bool(
                os.getenv("DISABLE_LOCAL_B_STRATEGY_COMMANDS", "true")
            ),
            b_scorecard_path=os.getenv(
                "B_SCORECARD_PATH", "./config/employee_b_scorecard.yaml"
            ).strip(),
            b_strategy_state_path=os.getenv(
                "B_STRATEGY_STATE_PATH", "./data/worker_b_strategy_state.json"
            ).strip(),
            b_training_samples_path=os.getenv(
                "B_TRAINING_SAMPLES_PATH", "./data/worker_b_training_samples.json"
            ).strip(),
        )


def _env_to_bool(raw: str) -> bool:
    return raw.strip().lower() in {"1", "true", "yes", "on"}
