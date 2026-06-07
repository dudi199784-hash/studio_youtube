from __future__ import annotations

from typing import Optional

from core.locale import Locale, get_locale

AGENT_IDS = {
    "CEO": "ceo",
    "Researcher": "researcher",
    "Writer": "writer",
    "Editor": "editor",
    "SNS Agent": "sns",
}

TEAM_PIPELINE = ["strategy", "research", "content", "review", "publish"]

TEAM_BY_AGENT = {
    "ceo": "strategy",
    "researcher": "research",
    "writer": "content",
    "editor": "review",
    "sns": "publish",
}

NEXT_AGENT = {
    "ceo": "researcher",
    "researcher": "writer",
    "writer": "editor",
    "editor": "ceo",
    "sns": None,
}


def create_pixelpulse(locale: Locale, open_browser: bool = False):
    from pixelpulse import PixelPulse

    return PixelPulse(
        title=locale.dashboard_title,
        agents={
            "ceo": {"team": "strategy", "role": locale.roles["ceo"]},
            "researcher": {"team": "research", "role": locale.roles["researcher"]},
            "writer": {"team": "content", "role": locale.roles["writer"]},
            "editor": {"team": "review", "role": locale.roles["editor"]},
            "sns": {"team": "publish", "role": locale.roles["sns"]},
        },
        teams={
            team_id: {"label": label, "color": color}
            for team_id, label, color in [
                ("strategy", locale.teams["strategy"], "#ffd166"),
                ("research", locale.teams["research"], "#06d6a0"),
                ("content", locale.teams["content"], "#118ab2"),
                ("review", locale.teams["review"], "#ef476f"),
                ("publish", locale.teams["publish"], "#8338ec"),
            ]
        },
        pipeline=TEAM_PIPELINE,
    )


def start_dashboard(pp, port: int = 8765, open_browser: bool = True, default_lang: str = "ko-mixed") -> None:
    from core.pixelpulse_server import serve_pixelpulse

    serve_pixelpulse(pp, port=port, open_browser=open_browser, default_lang=default_lang)


class PixelPulseBridge:
    def __init__(self, pp, locale: Locale | str | None = None) -> None:
        self.pp = pp
        self.locale = locale if isinstance(locale, Locale) else get_locale(locale)
        self._run_id: Optional[str] = None

    def _agent_id(self, agent_name: str) -> str:
        return AGENT_IDS.get(agent_name, agent_name.lower().replace(" ", "-"))

    def run_started(self, goal_id: int, topic: str) -> None:
        self._run_id = f"goal-{goal_id}"
        self.pp.run_started(self._run_id, name=topic)
        self.pp.stage_entered("strategy", run_id=self._run_id)

    def run_completed(self, status: str = "completed") -> None:
        if self._run_id:
            self.pp.run_completed(self._run_id, status=status)

    def task_started(self, agent_name: str, title: str) -> None:
        agent_id = self._agent_id(agent_name)
        team = TEAM_BY_AGENT.get(agent_id)
        if team:
            self.pp.stage_entered(team, run_id=self._run_id)
        self.pp.agent_started(agent_id, task=title)
        self.pp.agent_thinking(
            agent_id,
            thought=self.locale.t("visual.task_in_progress", title=title),
        )

    def task_completed(self, agent_name: str, title: str, result: str, to_agent: Optional[str] = None) -> None:
        agent_id = self._agent_id(agent_name)
        preview = result[:200].replace("\n", " ")
        done = self.locale.t("visual.task_done", title=title)
        self.pp.agent_completed(agent_id, output=done)
        self.pp.artifact_created(agent_id, artifact_type="text", content=preview)

        next_id = to_agent or NEXT_AGENT.get(agent_id)
        if next_id:
            self.pp.agent_message(
                agent_id,
                next_id,
                content=preview or self.locale.t("visual.handoff", title=title),
                tag="handoff",
            )
            next_team = TEAM_BY_AGENT.get(next_id)
            if next_team:
                self.pp.stage_entered(next_team, run_id=self._run_id)

    def task_failed(self, agent_name: str, error: str) -> None:
        self.pp.agent_error(self._agent_id(agent_name), error=error)

    def waiting_approval(self, agent_name: str = "CEO") -> None:
        agent_id = self._agent_id(agent_name)
        self.pp.agent_thinking(agent_id, thought=self.locale.t("visual.waiting_approval"))

    def approved(self, note: str = "") -> None:
        default = self.locale.t("visual.approved_default")
        self.pp.agent_completed("ceo", output=note or default)
        self.pp.stage_entered("publish", run_id=self._run_id)
