from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path
from typing import Any

import yaml

from ai_employees.common.models import JobStatus


@dataclass(frozen=True)
class ScoreWeights:
    completion_rate: float
    net_gain: float
    stability: float
    compliance: float


@dataclass(frozen=True)
class ScoreThresholds:
    promote_min_score: float
    canary_min_score: float
    rollback_max_failures: int


class BTrainingManager:
    def __init__(
        self,
        *,
        enabled: bool,
        scorecard_path: str,
        strategy_state_path: str,
        samples_path: str,
    ):
        self._enabled = enabled
        self._scorecard_path = Path(scorecard_path)
        self._strategy_state_path = Path(strategy_state_path)
        self._samples_path = Path(samples_path)

        self._weights, self._thresholds = self._load_scorecard()
        self._state = self._load_state()
        self._samples = self._load_samples()

    @property
    def enabled(self) -> bool:
        return self._enabled

    def get_snapshot(self) -> dict[str, Any]:
        return {
            "enabled": self._enabled,
            **self._state,
        }

    def promote_candidate(self, operator: str) -> dict[str, Any]:
        if not self._enabled:
            return {"enabled": False, "note": "训练功能未启用"}

        candidate = self._state.get("candidate_strategy_version")
        stage = self._state.get("candidate_stage")
        if not candidate:
            self._state["notes"] = "无候选策略可发布"
            self._state["updated_at"] = _now_iso()
            self._save_state()
            return self.get_snapshot()

        if stage != "ready_for_promotion":
            self._state["notes"] = f"候选策略状态为 {stage}，尚不可发布"
            self._state["updated_at"] = _now_iso()
            self._save_state()
            return self.get_snapshot()

        self._state["active_strategy_version"] = candidate
        self._state["candidate_strategy_version"] = None
        self._state["candidate_stage"] = "none"
        self._state["notes"] = f"{operator} 已发布策略 {candidate}"
        self._state["updated_at"] = _now_iso()
        self._save_state()
        return self.get_snapshot()

    def discard_candidate(self, operator: str) -> dict[str, Any]:
        if not self._enabled:
            return {"enabled": False, "note": "训练功能未启用"}
        candidate = self._state.get("candidate_strategy_version")
        self._state["candidate_strategy_version"] = None
        self._state["candidate_stage"] = "none"
        if candidate:
            self._state["notes"] = f"{operator} 已放弃候选策略 {candidate}"
        else:
            self._state["notes"] = "无候选策略可放弃"
        self._state["updated_at"] = _now_iso()
        self._save_state()
        return self.get_snapshot()

    def record_execution(
        self,
        *,
        job_id: str,
        status: JobStatus,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        if not self._enabled:
            return {"enabled": False, "note": "训练功能未启用"}

        sample = self._build_sample(job_id=job_id, status=status, payload=payload)
        self._samples.append(sample)
        if len(self._samples) > 200:
            self._samples = self._samples[-200:]
        self._save_samples()

        self._state["total_samples"] = len(self._samples)
        self._state["last_score"] = sample["score"]

        recent = self._samples[-5:]
        avg_score = round(
            sum(float(item.get("score", 0.0)) for item in recent) / len(recent), 2
        )
        self._state["avg_score_5"] = avg_score

        if status == JobStatus.FAILED:
            self._state["recent_failures"] = int(self._state["recent_failures"]) + 1
        else:
            self._state["recent_failures"] = max(
                0,
                int(self._state["recent_failures"]) - 1,
            )

        self._evaluate_candidate_stage()
        self._state["updated_at"] = _now_iso()
        self._save_state()

        return {
            "enabled": True,
            "last_score": self._state["last_score"],
            "avg_score_5": self._state["avg_score_5"],
            "candidate_stage": self._state["candidate_stage"],
            "candidate_strategy_version": self._state["candidate_strategy_version"],
            "active_strategy_version": self._state["active_strategy_version"],
            "notes": self._state.get("notes", ""),
        }

    def _evaluate_candidate_stage(self) -> None:
        avg_score = float(self._state["avg_score_5"])
        recent_failures = int(self._state["recent_failures"])
        total_samples = int(self._state["total_samples"])

        candidate_version = self._state.get("candidate_strategy_version")

        if (
            not candidate_version
            and total_samples >= 3
            and avg_score >= self._thresholds.canary_min_score
        ):
            next_candidate = _next_strategy_version(
                str(self._state["active_strategy_version"])
            )
            self._state["candidate_strategy_version"] = next_candidate
            self._state["candidate_stage"] = "shadow"
            self._state["notes"] = (
                f"候选策略 {next_candidate} 已生成，建议进入小流量验证"
            )
            return

        if not candidate_version:
            self._state["candidate_stage"] = "none"
            self._state["notes"] = ""
            return

        if recent_failures >= self._thresholds.rollback_max_failures:
            dropped = self._state["candidate_strategy_version"]
            self._state["candidate_strategy_version"] = None
            self._state["candidate_stage"] = "none"
            self._state["notes"] = f"候选策略 {dropped} 已回滚（失败次数超阈值）"
            return

        if total_samples >= 5 and avg_score >= self._thresholds.promote_min_score:
            self._state["candidate_stage"] = "ready_for_promotion"
            self._state["notes"] = "候选策略达到发布阈值，等待人工发布"
            return

        self._state["candidate_stage"] = "shadow"
        self._state["notes"] = "候选策略验证中"

    def _build_sample(
        self,
        *,
        job_id: str,
        status: JobStatus,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        completion_rate = float(
            payload.get("completion_rate", 100.0 if status == JobStatus.DONE else 0.0)
        )
        net_gain = float(payload.get("net_gain", 0.0))
        net_gain_score = float(
            payload.get(
                "net_gain_score",
                60.0 if status == JobStatus.DONE else 30.0,
            )
        )
        exception_count = int(payload.get("exception_count", 0 if status == JobStatus.DONE else 1))
        approval_violations = int(payload.get("approval_violations", 0))

        stability = max(0.0, 100.0 - float(exception_count * 20))
        compliance = 0.0 if approval_violations > 0 else 100.0

        score = round(
            completion_rate * self._weights.completion_rate
            + net_gain_score * self._weights.net_gain
            + stability * self._weights.stability
            + compliance * self._weights.compliance,
            2,
        )

        return {
            "job_id": job_id,
            "strategy_version": self._state["active_strategy_version"],
            "status": status.value,
            "completion_rate": completion_rate,
            "net_gain": net_gain,
            "exception_count": exception_count,
            "approval_violations": approval_violations,
            "score": score,
            "created_at": _now_iso(),
        }

    def _load_scorecard(self) -> tuple[ScoreWeights, ScoreThresholds]:
        default_weights = ScoreWeights(
            completion_rate=0.35,
            net_gain=0.30,
            stability=0.20,
            compliance=0.15,
        )
        default_thresholds = ScoreThresholds(
            promote_min_score=85.0,
            canary_min_score=75.0,
            rollback_max_failures=2,
        )

        if not self._scorecard_path.exists():
            return default_weights, default_thresholds

        try:
            raw = yaml.safe_load(self._scorecard_path.read_text(encoding="utf-8")) or {}
            weights_raw = raw.get("score_weights", {})
            thresholds_raw = raw.get("thresholds", {})
            return (
                ScoreWeights(
                    completion_rate=float(
                        weights_raw.get(
                            "completion_rate", default_weights.completion_rate
                        )
                    ),
                    net_gain=float(weights_raw.get("net_gain", default_weights.net_gain)),
                    stability=float(
                        weights_raw.get("stability", default_weights.stability)
                    ),
                    compliance=float(
                        weights_raw.get("compliance", default_weights.compliance)
                    ),
                ),
                ScoreThresholds(
                    promote_min_score=float(
                        thresholds_raw.get(
                            "promote_min_score", default_thresholds.promote_min_score
                        )
                    ),
                    canary_min_score=float(
                        thresholds_raw.get(
                            "canary_min_score", default_thresholds.canary_min_score
                        )
                    ),
                    rollback_max_failures=int(
                        thresholds_raw.get(
                            "rollback_max_failures",
                            default_thresholds.rollback_max_failures,
                        )
                    ),
                ),
            )
        except Exception:
            return default_weights, default_thresholds

    def _load_state(self) -> dict[str, Any]:
        default = {
            "active_strategy_version": "v1",
            "candidate_strategy_version": None,
            "candidate_stage": "none",
            "recent_failures": 0,
            "last_score": 0.0,
            "avg_score_5": 0.0,
            "total_samples": 0,
            "updated_at": _now_iso(),
            "notes": "",
        }
        if not self._strategy_state_path.exists():
            self._ensure_parent(self._strategy_state_path)
            self._strategy_state_path.write_text(
                json.dumps(default, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            return default

        try:
            raw = json.loads(self._strategy_state_path.read_text(encoding="utf-8"))
            merged = {**default, **raw}
            return merged
        except Exception:
            return default

    def _load_samples(self) -> list[dict[str, Any]]:
        if not self._samples_path.exists():
            self._ensure_parent(self._samples_path)
            self._samples_path.write_text("[]", encoding="utf-8")
            return []

        try:
            raw = json.loads(self._samples_path.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                return raw
            return []
        except Exception:
            return []

    def _save_state(self) -> None:
        self._ensure_parent(self._strategy_state_path)
        self._strategy_state_path.write_text(
            json.dumps(self._state, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _save_samples(self) -> None:
        self._ensure_parent(self._samples_path)
        self._samples_path.write_text(
            json.dumps(self._samples, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    @staticmethod
    def _ensure_parent(target: Path) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)


def _next_strategy_version(current: str) -> str:
    if current.startswith("v") and current[1:].isdigit():
        return f"v{int(current[1:]) + 1}"
    return f"{current}-next"


def _now_iso() -> str:
    return datetime.utcnow().isoformat(timespec="seconds") + "Z"
