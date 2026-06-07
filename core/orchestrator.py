from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional

import yaml

from core.agents.content_team import (
    CEOAgent,
    EditorAgent,
    ResearcherAgent,
    SNSAgent,
    WriterAgent,
)
from core.db import Database
from core.llm import LLMClient, create_llm_client
from core.models import (
    ApprovalDecision,
    ContentContext,
    GoalStatus,
    RunResult,
    TaskStatus,
)
from core.pixelpulse_bridge import PixelPulseBridge
from core.locale import Locale, get_locale


LogCallback = Optional[Callable[[str, str], None]]


class ContentTeamOrchestrator:
    def __init__(
        self,
        config_path: str | Path = "config.yaml",
        db: Database | None = None,
        llm: LLMClient | None = None,
        on_log: LogCallback = None,
        visual: Optional[PixelPulseBridge] = None,
        lang: str | None = None,
    ) -> None:
        self.config_path = Path(config_path)
        with self.config_path.open("r", encoding="utf-8") as f:
            self.config = yaml.safe_load(f)

        self.locale = get_locale(lang or self.config.get("default_lang"))
        self.db = db or Database(self.config.get("db_path", "state.db"))
        self.llm = llm or create_llm_client()
        self.on_log = on_log
        self.visual = visual

        self.ceo = CEOAgent(self.llm)
        self.researcher = ResearcherAgent(self.llm)
        self.writer = WriterAgent(self.llm)
        self.editor = EditorAgent(self.llm)
        self.sns = SNSAgent(self.llm)
        self.output_dir = Path(self.config.get("output_dir", "output"))
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def _display_agent(self, agent: str) -> str:
        return self.locale.agent_name(agent)

    def _log(self, goal_id: int, agent: str, message: str) -> None:
        display = self._display_agent(agent)
        self.db.log(goal_id, agent, message)
        if self.on_log:
            self.on_log(display, message)

    def _length_config(self, length: str) -> tuple[int, int]:
        lengths = self.config.get("lengths", {})
        selected = lengths.get(length, lengths.get("short", {"words": 600, "sns_count": 3}))
        return selected["words"], selected["sns_count"]

    def _run_task(
        self,
        goal_id: int,
        agent: str,
        title: str,
        action: Callable[[], str],
        handoff_to: Optional[str] = None,
    ) -> str:
        task = self.db.create_task(goal_id, agent, title)
        self.db.update_task(task.id, status=TaskStatus.IN_PROGRESS)
        self._log(goal_id, agent, self.locale.t("log.task_started", title=title))
        if self.visual:
            self.visual.task_started(agent, title)
        try:
            result = action()
            self.db.update_task(task.id, status=TaskStatus.DONE, result=result[:500])
            self._log(goal_id, agent, self.locale.t("log.task_done", title=title))
            if self.visual:
                self.visual.task_completed(agent, title, result, to_agent=handoff_to)
            return result
        except Exception as exc:
            self.db.update_task(task.id, status=TaskStatus.FAILED, result=str(exc))
            self._log(goal_id, agent, self.locale.t("log.task_failed", title=title, error=str(exc)))
            if self.visual:
                self.visual.task_failed(agent, str(exc))
            self.db.update_goal(goal_id, status=GoalStatus.FAILED)
            raise

    def run_until_approval(self, topic: str, length: str = "short") -> RunResult:
        target_words, sns_count = self._length_config(length)
        goal = self.db.create_goal(topic, length)
        goal_id = goal.id
        context = ContentContext(
            topic=topic,
            length=length,
            target_words=target_words,
            sns_count=sns_count,
        )

        try:
            if self.visual:
                self.visual.run_started(goal_id, topic)
            self._log(goal_id, "System", self.locale.t("log.project_started", topic=topic))

            outline = self._run_task(
                goal_id,
                self.ceo.name,
                self.locale.t("task.plan"),
                lambda: self.ceo.plan(context),
                handoff_to="researcher",
            )
            context.outline = outline
            self.db.update_goal(goal_id, status=GoalStatus.RESEARCHING, outline=outline)

            research = self._run_task(
                goal_id,
                self.researcher.name,
                self.locale.t("task.research"),
                lambda: self.researcher.research(context),
                handoff_to="writer",
            )
            context.research = research
            self.db.update_goal(goal_id, status=GoalStatus.WRITING, research=research)

            draft = self._run_task(
                goal_id,
                self.writer.name,
                self.locale.t("task.write"),
                lambda: self.writer.write(context),
                handoff_to="editor",
            )
            context.draft = draft
            self.db.update_goal(goal_id, status=GoalStatus.EDITING, draft=draft)

            final_post = self._run_task(
                goal_id,
                self.editor.name,
                self.locale.t("task.edit"),
                lambda: self.editor.edit(context),
                handoff_to="ceo",
            )
            context.final_post = final_post
            self.db.update_goal(
                goal_id,
                status=GoalStatus.PENDING_APPROVAL,
                final_post=final_post,
            )

            self.db.create_approval(goal_id, self.ceo.name, self.locale.t("msg.approval_note"))
            self._log(goal_id, self.ceo.name, self.locale.t("log.waiting_approval"))
            if self.visual:
                self.visual.waiting_approval()

            preview_path = self._write_preview(goal_id, context)
            return RunResult(
                goal_id=goal_id,
                status=GoalStatus.PENDING_APPROVAL,
                output_files=[str(preview_path)],
                message=self.locale.t("msg.pending_approval"),
            )
        except Exception as exc:
            if self.visual:
                self.visual.run_completed(status="failed")
            return RunResult(
                goal_id=goal_id,
                status=GoalStatus.FAILED,
                message=str(exc),
            )

    def approve(self, goal_id: int, note: str = "") -> RunResult:
        goal = self.db.get_goal(goal_id)
        if goal.status != GoalStatus.PENDING_APPROVAL:
            raise ValueError(f"Goal {goal_id}는 승인 대기 상태가 아닙니다. (현재: {goal.status.value})")

        approval = self.db.get_latest_pending_approval(goal_id)
        if approval:
            self.db.update_approval(approval.id, ApprovalDecision.APPROVED, note or self.locale.t("msg.approved_note"))

        self.db.update_goal(goal_id, status=GoalStatus.APPROVED)
        approved_note = note or self.locale.t("msg.approved_note")
        self._log(goal_id, self.ceo.name, self.locale.t("log.approved", note=approved_note))
        if self.visual:
            self.visual.approved(approved_note)

        return self._publish(goal_id, note)

    def reject(self, goal_id: int, feedback: str) -> RunResult:
        goal = self.db.get_goal(goal_id)
        if goal.status != GoalStatus.PENDING_APPROVAL:
            raise ValueError(f"Goal {goal_id}는 승인 대기 상태가 아닙니다. (현재: {goal.status.value})")

        approval = self.db.get_latest_pending_approval(goal_id)
        if approval:
            self.db.update_approval(approval.id, ApprovalDecision.REJECTED, feedback)

        self.db.update_goal(goal_id, status=GoalStatus.REJECTED)
        self._log(goal_id, self.ceo.name, f"반려: {feedback}")

        target_words, sns_count = self._length_config(goal.length)
        context = ContentContext(
            topic=goal.topic,
            length=goal.length,
            target_words=target_words,
            sns_count=sns_count,
            outline=goal.outline,
            research=goal.research,
            draft=goal.draft,
            final_post=goal.final_post,
            feedback=feedback,
        )

        self.db.update_goal(goal_id, status=GoalStatus.EDITING)
        final_post = self._run_task(
            goal_id,
            self.editor.name,
            self.locale.t("task.reedit"),
            lambda: self.editor.edit(context),
        )
        context.final_post = final_post
        self.db.update_goal(goal_id, status=GoalStatus.PENDING_APPROVAL, final_post=final_post)
        self.db.create_approval(goal_id, self.ceo.name, "재승인 대기")
        preview_path = self._write_preview(goal_id, context)

        return RunResult(
            goal_id=goal_id,
            status=GoalStatus.PENDING_APPROVAL,
            output_files=[str(preview_path)],
            message="피드백 반영 후 다시 승인 대기 중입니다.",
        )

    def _publish(self, goal_id: int, note: str = "") -> RunResult:
        goal = self.db.get_goal(goal_id)
        target_words, sns_count = self._length_config(goal.length)
        context = ContentContext(
            topic=goal.topic,
            length=goal.length,
            target_words=target_words,
            sns_count=sns_count,
            outline=goal.outline,
            research=goal.research,
            draft=goal.draft,
            final_post=goal.final_post,
        )

        self.db.update_goal(goal_id, status=GoalStatus.PUBLISHING)
        sns_posts = self._run_task(
            goal_id,
            self.sns.name,
            self.locale.t("task.sns"),
            lambda: self.sns.create_posts(context),
        )
        context.sns_posts = sns_posts
        self.db.update_goal(goal_id, status=GoalStatus.COMPLETED, sns_posts=sns_posts)

        files = self._write_outputs(goal_id, context)
        publish_note = note or "approved"
        self._log(goal_id, "System", self.locale.t("log.published", note=publish_note))
        if self.visual:
            self.visual.run_completed(status="completed")
        return RunResult(
            goal_id=goal_id,
            status=GoalStatus.COMPLETED,
            output_files=files,
            message=self.locale.t("msg.completed"),
        )

    def _goal_dir(self, goal_id: int) -> Path:
        path = self.output_dir / f"goal_{goal_id}"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _write_preview(self, goal_id: int, context: ContentContext) -> Path:
        goal_dir = self._goal_dir(goal_id)
        preview_path = goal_dir / "preview.md"
        preview_path.write_text(context.final_post, encoding="utf-8")
        return preview_path

    def _write_outputs(self, goal_id: int, context: ContentContext) -> list[str]:
        goal_dir = self._goal_dir(goal_id)
        post_path = goal_dir / "post.md"
        sns_path = goal_dir / "sns.txt"
        outline_path = goal_dir / "outline.json"
        research_path = goal_dir / "research.md"

        post_path.write_text(context.final_post, encoding="utf-8")
        sns_path.write_text(context.sns_posts, encoding="utf-8")
        outline_path.write_text(context.outline, encoding="utf-8")
        research_path.write_text(context.research, encoding="utf-8")

        return [str(post_path), str(sns_path), str(outline_path), str(research_path)]
