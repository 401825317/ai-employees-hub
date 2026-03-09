from __future__ import annotations

from typing import Any
import json
import subprocess
import tempfile
from pathlib import Path

from ai_employees.common.models import EmployeeType, JobRecord


def execute_job(
    job: JobRecord,
    employee: EmployeeType,
    local_exec_script: str,
) -> tuple[str, list[str], dict[str, Any]]:
    if local_exec_script:
        return _execute_with_local_script(job=job, script_path=local_exec_script)
    if employee == EmployeeType.A:
        return (
            "项目A占位执行完成：请将该任务转交 Codex Desktop 执行具体代码改动与测试。",
            [],
            {},
        )
    return (
        "项目B占位执行完成：已按SOP代玩流程执行(占位)，建议补充本地脚本实现真实动作。",
        [],
        {
            "completion_rate": 100,
            "net_gain": 0,
            "exception_count": 0,
            "approval_violations": 0,
            "net_gain_score": 60,
        },
    )


def _execute_with_local_script(
    job: JobRecord,
    script_path: str,
) -> tuple[str, list[str], dict[str, Any]]:
    script = Path(script_path)
    if not script.exists():
        return (f"LOCAL_EXEC_SCRIPT 不存在: {script}", [], {})

    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
        tmp.write(json.dumps(job.model_dump(mode="json"), ensure_ascii=False, indent=2))
        tmp_path = tmp.name

    process = subprocess.run(
        [str(script), tmp_path],
        capture_output=True,
        text=True,
        check=False,
    )

    output = (process.stdout or "").strip()
    error = (process.stderr or "").strip()
    if process.returncode == 0:
        summary, artifacts, payload = _parse_script_output(output=output, fallback_artifact=tmp_path)
        return (summary, artifacts, payload)

    message = error or output or f"脚本执行失败，exit={process.returncode}"
    return (
        message,
        [tmp_path],
        {
            "completion_rate": 0,
            "exception_count": 1,
            "approval_violations": 0,
            "net_gain_score": 30,
        },
    )


def _parse_script_output(
    *,
    output: str,
    fallback_artifact: str,
) -> tuple[str, list[str], dict[str, Any]]:
    if not output:
        return ("脚本执行成功", [fallback_artifact], {})

    try:
        raw = json.loads(output)
    except Exception:
        return (output, [fallback_artifact], {})

    if not isinstance(raw, dict):
        return (output, [fallback_artifact], {})

    summary = str(raw.get("summary", "脚本执行成功"))
    artifacts_raw = raw.get("artifacts", [])
    artifacts = [str(item) for item in artifacts_raw] if isinstance(artifacts_raw, list) else []
    if fallback_artifact not in artifacts:
        artifacts.append(fallback_artifact)

    payload_keys = {
        "completion_rate",
        "net_gain",
        "exception_count",
        "approval_violations",
        "net_gain_score",
    }
    payload = {
        key: raw[key]
        for key in payload_keys
        if key in raw
    }
    return (summary, artifacts, payload)
