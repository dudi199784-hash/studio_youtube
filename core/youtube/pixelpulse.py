from __future__ import annotations

from typing import Optional

from core.locale import Locale, get_locale


YT_AGENT_TEAMS = {
    "brand_guard": "brand",
    "idea_scout": "brand",
    "story_writer": "story",
    "story_reviewer": "story",
    "synopsis_writer": "production",
    "synopsis_reviewer": "production",
    "project_pm": "assets",
    "art_director": "assets",
    "thumbnail_designer": "assets",
    "hr_manager": "ops",
}

YT_HANDOFF = {
    "idea_scout": "brand_guard",
    "brand_guard": "story_writer",
    "story_writer": "story_reviewer",
    "story_reviewer": "story_writer",
    "synopsis_writer": "synopsis_reviewer",
    "synopsis_reviewer": "synopsis_writer",
    "art_director": "thumbnail_designer",
    "thumbnail_designer": "hr_manager",
}


def create_youtube_pixelpulse(config: dict, lang: str | None = None):
    from pixelpulse import PixelPulse

    locale = get_locale(lang)
    teams_cfg = config.get("teams", {})
    agents_cfg = config.get("agents", {})
    pipeline = config.get("pipeline", list(teams_cfg.keys()))

    teams = {}
    for team_id, team in teams_cfg.items():
        teams[team_id] = {
            "label": team.get("label", team_id),
            "color": team.get("color", "#888888"),
        }

    agents = {}
    for agent_id, meta in agents_cfg.items():
        team = YT_AGENT_TEAMS.get(agent_id, pipeline[0] if pipeline else "brand")
        agents[agent_id] = {
            "team": team,
            "role": meta.get("role", ""),
        }

    return PixelPulse(
        title="스튜디오 도은",
        agents=agents,
        teams=teams,
        pipeline=pipeline,
    )


class YouTubePixelPulseBridge:
    def __init__(self, pp, lang: str | None = None) -> None:
        self.pp = pp
        self.locale = get_locale(lang)
        self._run_id: Optional[str] = None

    def run_started(self, project_id: int, keyword: str) -> None:
        self._run_id = f"yt-{project_id}"
        self.pp.run_started(self._run_id, name=keyword)
        self.pp.stage_entered("brand", run_id=self._run_id)

    def run_completed(self, status: str = "completed") -> None:
        if self._run_id:
            self.pp.run_completed(self._run_id, status=status)

    def task_started(self, agent_id: str, title: str) -> None:
        team = YT_AGENT_TEAMS.get(agent_id)
        if team:
            self.pp.stage_entered(team, run_id=self._run_id)
        self.pp.agent_started(agent_id, task=title)
        self.pp.agent_thinking(agent_id, thought=f"작업 중: {title}")

    def task_completed(
        self,
        agent_id: str,
        title: str,
        result: str,
        to_agent: str | None = None,
    ) -> None:
        preview = result[:200].replace("\n", " ")
        self.pp.agent_completed(agent_id, output=f"완료: {title}")
        self.pp.artifact_created(agent_id, artifact_type="text", content=preview)

        next_id = to_agent or YT_HANDOFF.get(agent_id)
        if next_id:
            self.pp.agent_message(
                agent_id,
                next_id,
                content=preview or f"핸드오프: {title}",
                tag="handoff",
            )
            next_team = YT_AGENT_TEAMS.get(next_id)
            if next_team:
                self.pp.stage_entered(next_team, run_id=self._run_id)

    def task_failed(self, agent_id: str, error: str) -> None:
        self.pp.agent_error(agent_id, error=error)
