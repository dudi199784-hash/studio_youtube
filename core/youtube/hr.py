from __future__ import annotations

from dataclasses import dataclass

from core.youtube.db import YouTubeDatabase
from core.youtube.models import AgentMetric


@dataclass
class HRRecommendation:
    agent_id: str
    action: str  # keep | review | replace
    reason: str
    approval_rate: float


class HRManager:
    def __init__(
        self,
        db: YouTubeDatabase,
        min_approval_rate: float = 0.5,
        min_tasks: int = 2,
    ) -> None:
        self.db = db
        self.min_approval_rate = min_approval_rate
        self.min_tasks = min_tasks

    def estimate_tokens(self, system: str, user: str, result: str) -> int:
        return (len(system) + len(user) + len(result)) // 4

    def record_task_done(self, agent_id: str, tokens: int) -> None:
        m = self.db.get_agent_metric(agent_id)
        m.tasks_done += 1
        m.tokens_est += tokens
        self.db.upsert_agent_metric(m)

    def record_task_failed(self, agent_id: str, tokens: int = 0) -> None:
        m = self.db.get_agent_metric(agent_id)
        m.tasks_failed += 1
        m.tokens_est += tokens
        self.db.upsert_agent_metric(m)

    def record_review(self, agent_id: str, passed: bool, tokens: int = 0) -> None:
        m = self.db.get_agent_metric(agent_id)
        if passed:
            m.reviews_pass += 1
        else:
            m.reviews_reject += 1
        m.tokens_est += tokens
        self.db.upsert_agent_metric(m)

    def approval_rate(self, agent_id: str) -> float | None:
        m = self.db.get_agent_metric(agent_id)
        total = m.reviews_pass + m.reviews_reject
        if total == 0:
            return None
        return m.reviews_pass / total

    def evaluate_agents(self) -> list[HRRecommendation]:
        recs: list[HRRecommendation] = []
        for m in self.db.list_agent_metrics():
            rate = self.approval_rate(m.agent_id)
            if rate is None or m.tasks_done < self.min_tasks:
                recs.append(HRRecommendation(m.agent_id, "keep", "데이터 부족", rate or 0.0))
                continue
            if rate < self.min_approval_rate:
                recs.append(
                    HRRecommendation(
                        m.agent_id,
                        "replace",
                        f"승인율 {rate:.0%} < 기준 {self.min_approval_rate:.0%}",
                        rate,
                    )
                )
            elif rate < self.min_approval_rate + 0.15:
                recs.append(
                    HRRecommendation(
                        m.agent_id,
                        "review",
                        f"승인율 {rate:.0%} — 프롬프트 튜닝 검토",
                        rate,
                    )
                )
            else:
                recs.append(HRRecommendation(m.agent_id, "keep", "양호", rate))
        return recs

    def apply_replacements(self, recommendations: list[HRRecommendation]) -> list[str]:
        actions: list[str] = []
        for rec in recommendations:
            if rec.action != "replace":
                continue
            m = self.db.get_agent_metric(rec.agent_id)
            m.status = "probation"
            self.db.upsert_agent_metric(m)
            actions.append(f"{rec.agent_id}: probation (교체 후보)")
        return actions

    def metrics_summary(self) -> str:
        lines: list[str] = []
        for m in self.db.list_agent_metrics():
            rate = self.approval_rate(m.agent_id)
            rate_str = f"{rate:.0%}" if rate is not None else "n/a"
            lines.append(
                f"- {m.agent_id}: tasks={m.tasks_done}, fail={m.tasks_failed}, "
                f"pass/reject={m.reviews_pass}/{m.reviews_reject}, "
                f"approval={rate_str}, tokens~={m.tokens_est}, status={m.status}"
            )
        return "\n".join(lines) or "(no metrics yet)"
