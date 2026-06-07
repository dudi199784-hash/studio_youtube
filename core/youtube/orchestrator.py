from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional

import yaml

from core.llm import LLMClient, create_llm_client
from core.youtube.agents import (
    ArtDirectorAgent,
    BrandGuardAgent,
    HRManagerAgent,
    IdeaScoutAgent,
    StoryReviewerAgent,
    StoryWriterAgent,
    SynopsisReviewerAgent,
    SynopsisWriterAgent,
    ThumbnailDesignerAgent,
    parse_json_list,
)
from core.youtube.scene_parser import parse_mv_scenes, parse_synopsis_sections
from core.youtube.prompts import load_prompts_from_config
from core.image_client import generate_reference_image
from core.youtube.db import YouTubeDatabase
from core.youtube.hr import HRManager
from core.youtube.models import (
    ChannelProfile,
    ProjectRunResult,
    ProjectStatus,
    ReviewDecision,
    ReviewResult,
    TaskStatus,
    YouTubeContext,
)
from core.youtube.project_fs import create_project_tree, scene_image_name, scene_png_path, slugify


LogCallback = Optional[Callable[[str, str], None]]
VisualCallback = Optional[object]


class YouTubeOrchestrator:
    def __init__(
        self,
        config_path: str | Path = "youtube.yaml",
        db: YouTubeDatabase | None = None,
        llm: LLMClient | None = None,
        on_log: LogCallback = None,
        visual: VisualCallback = None,
    ) -> None:
        self.config_path = Path(config_path)
        with self.config_path.open("r", encoding="utf-8") as f:
            self.config = yaml.safe_load(f)

        self.db = db or YouTubeDatabase(self.config.get("db_path", "youtube.db"))
        self.on_log = on_log
        self.visual = visual

        ch = self.config["channel"]
        self.channel = ChannelProfile(
            name=ch["name"],
            concept=ch["concept"],
            tone=ch["tone"],
            audience=ch["audience"],
            video_length_minutes=int(ch.get("video_length_minutes", 8)),
            forbidden=list(ch.get("forbidden", [])),
            thumbnail_style=ch.get("thumbnail_style", ""),
        )
        wf = self.config.get("workflow", {})
        self.max_rejections = int(wf.get("max_rejections", 3))
        self.idea_candidates = int(wf.get("idea_candidates", 3))
        self.scene_count = int(wf.get("scene_count", 10))

        hr_cfg = self.config.get("hr", {})
        self.hr = HRManager(
            self.db,
            min_approval_rate=float(hr_cfg.get("min_approval_rate", 0.5)),
            min_tasks=int(hr_cfg.get("min_tasks_before_review", 2)),
        )

        prompts = load_prompts_from_config(self.config, self.config_path.parent)
        models_cfg = self.config.get("models", {})
        if llm is None and models_cfg.get("text"):
            self.llm = create_llm_client(model=models_cfg["text"])
        else:
            self.llm = llm or create_llm_client()

        self.brand_guard = BrandGuardAgent(self.llm, self.channel)
        self.idea_scout = IdeaScoutAgent(self.llm, self.channel)
        self.story_writer = StoryWriterAgent(
            self.llm, self.channel, system_override=prompts.get("story_writer")
        )
        self.story_reviewer = StoryReviewerAgent(self.llm, self.channel)
        self.synopsis_writer = SynopsisWriterAgent(
            self.llm, self.channel, system_override=prompts.get("synopsis_writer")
        )
        self.synopsis_reviewer = SynopsisReviewerAgent(self.llm, self.channel)
        self.art_director = ArtDirectorAgent(
            self.llm, self.channel, system_override=prompts.get("image_generation")
        )
        self.thumbnail_designer = ThumbnailDesignerAgent(self.llm, self.channel)
        self.hr_agent = HRManagerAgent(self.llm, self.channel)

        self.output_dir = Path(self.config.get("output_dir", "output/youtube"))
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def _agent_display(self, agent_id: str) -> str:
        agents = self.config.get("agents", {})
        if agent_id in agents:
            return agents[agent_id].get("name", agent_id)
        return agent_id

    def _log(self, project_id: int, agent_id: str, message: str) -> None:
        display = self._agent_display(agent_id)
        self.db.log(project_id, display, message)
        if self.on_log:
            self.on_log(display, message)

    def _run_task(
        self,
        project_id: int,
        agent_id: str,
        title: str,
        action: Callable[[], str],
        handoff_to: str | None = None,
    ) -> str:
        agent = self._get_agent(agent_id)
        task = self.db.create_task(project_id, self._agent_display(agent_id), title)
        self.db.update_task(task.id, status=TaskStatus.IN_PROGRESS)
        self._log(project_id, agent_id, f"시작: {title}")
        if self.visual:
            self.visual.task_started(agent_id, title)

        system = agent.system_prompt if agent else ""
        try:
            result = action()
            tokens = self.hr.estimate_tokens(system, title, result)
            self.db.update_task(
                task.id,
                status=TaskStatus.DONE,
                result=result[:500],
                tokens_est=tokens,
            )
            self.hr.record_task_done(agent_id, tokens)
            self._log(project_id, agent_id, f"완료: {title}")
            if self.visual:
                self.visual.task_completed(agent_id, title, result, to_agent=handoff_to)
            return result
        except Exception as exc:
            self.hr.record_task_failed(agent_id)
            self.db.update_task(task.id, status=TaskStatus.FAILED, result=str(exc))
            self._log(project_id, agent_id, f"실패: {title} ({exc})")
            if self.visual:
                self.visual.task_failed(agent_id, str(exc))
            self.db.update_project(project_id, status=ProjectStatus.FAILED)
            raise

    def _get_agent(self, agent_id: str):
        return {
            "brand_guard": self.brand_guard,
            "idea_scout": self.idea_scout,
            "story_writer": self.story_writer,
            "story_reviewer": self.story_reviewer,
            "synopsis_writer": self.synopsis_writer,
            "synopsis_reviewer": self.synopsis_reviewer,
            "art_director": self.art_director,
            "thumbnail_designer": self.thumbnail_designer,
            "hr_manager": self.hr_agent,
        }.get(agent_id)

    def _review_loop(
        self,
        project_id: int,
        context: YouTubeContext,
        *,
        writer_id: str,
        reviewer_id: str,
        write_title: str,
        review_title: str,
        write_fn: Callable[[], str],
        set_content: Callable[[str], None],
        get_content: Callable[[], str],
        rejection_field: str,
        next_on_pass: str,
    ) -> bool:
        rejections = 0
        feedback = context.feedback

        while True:
            context.feedback = feedback
            content = self._run_task(
                project_id,
                writer_id,
                write_title if rejections == 0 else f"{write_title} (수정 {rejections})",
                write_fn,
                handoff_to=reviewer_id,
            )
            set_content(content)

            review_raw = self._run_task(
                project_id,
                reviewer_id,
                review_title,
                lambda: self._get_agent(reviewer_id).review(context),  # type: ignore[union-attr]
                handoff_to="idea_scout" if rejections + 1 >= self.max_rejections else writer_id,
            )
            review = ReviewResult.from_llm_json(review_raw)
            passed = review.decision == ReviewDecision.PASS
            self.hr.record_review(reviewer_id, passed)

            if passed:
                self._log(project_id, reviewer_id, f"통과 (score={review.score}): {review.reason}")
                context.feedback = ""
                return True

            rejections += 1
            feedback = review.feedback or review.reason
            self._log(
                project_id,
                reviewer_id,
                f"거부 {rejections}/{self.max_rejections}: {review.reason}",
            )
            self.db.update_project(project_id, **{rejection_field: rejections})

            if rejections >= self.max_rejections:
                return False

    def run(self, keyword: str) -> ProjectRunResult:
        project = self.db.create_project(keyword)
        project_id = project.id
        context = YouTubeContext(
            keyword=keyword,
            channel=self.channel,
            scene_count=self.scene_count,
        )

        try:
            if self.visual:
                self.visual.run_started(project_id, keyword)

            self._log(project_id, "system", f"프로젝트 시작: {keyword}")

            idea = self._run_task(
                project_id,
                "idea_scout",
                "키워드 → 아이디어 확장",
                lambda: self.idea_scout.expand_keyword(context),
                handoff_to="brand_guard",
            )
            context.idea = idea
            self.db.update_project(project_id, idea=idea, status=ProjectStatus.IDEATION)

            self._run_task(
                project_id,
                "brand_guard",
                "채널 DNA 검증",
                lambda: self.brand_guard.validate_idea(context),
                handoff_to="story_writer",
            )

            if not self._run_story_phase(project_id, context):
                return self._escalate_ideas(project_id, context, "스토리 검수 3회 거부")

            if not self._run_synopsis_phase(project_id, context):
                return self._escalate_ideas(project_id, context, "시놉 검수 3회 거부")

            return self._run_assets_phase(project_id, context)

        except Exception as exc:
            if self.visual:
                self.visual.run_completed(status="failed")
            return ProjectRunResult(
                project_id=project_id,
                status=ProjectStatus.FAILED,
                message=str(exc),
            )

    def _run_story_phase(self, project_id: int, context: YouTubeContext) -> bool:
        self.db.update_project(project_id, status=ProjectStatus.STORY_DRAFT)

        def write() -> str:
            return self.story_writer.write(context)

        def set_story(text: str) -> None:
            context.story = text
            self.db.update_project(project_id, story=text)

        ok = self._review_loop(
            project_id,
            context,
            writer_id="story_writer",
            reviewer_id="story_reviewer",
            write_title="스토리 작성",
            review_title="스토리 검수",
            write_fn=write,
            set_content=set_story,
            get_content=lambda: context.story,
            rejection_field="story_rejections",
            next_on_pass="synopsis_writer",
        )
        if ok:
            self.db.update_project(project_id, status=ProjectStatus.SYNOPSIS)
        return ok

    def _run_synopsis_phase(self, project_id: int, context: YouTubeContext) -> bool:
        context.feedback = ""

        def write() -> str:
            raw = self.synopsis_writer.write(context)
            synopsis, conti = parse_synopsis_sections(raw)
            context.synopsis = synopsis
            context.conti = conti or raw
            self.db.update_project(project_id, synopsis=synopsis, conti=context.conti)
            return raw

        def set_raw(_: str) -> None:
            pass

        ok = self._review_loop(
            project_id,
            context,
            writer_id="synopsis_writer",
            reviewer_id="synopsis_reviewer",
            write_title="시놉·콘티 작성",
            review_title="시놉·콘티 검수",
            write_fn=write,
            set_content=set_raw,
            get_content=lambda: context.synopsis + context.conti,
            rejection_field="synopsis_rejections",
            next_on_pass="project_pm",
        )
        if ok:
            self.db.update_project(project_id, status=ProjectStatus.ASSETS)
        return ok

    def _run_assets_phase(self, project_id: int, context: YouTubeContext) -> ProjectRunResult:
        scenes = parse_mv_scenes(context.conti, context.keyword)
        if not scenes:
            scenes_raw = self._run_task(
                project_id,
                "art_director",
                "씬 이미지·네이밍 계획 (fallback)",
                lambda: self.art_director.plan_scenes(context),
                handoff_to="art_director",
            )
            scenes = parse_json_list(scenes_raw)
        if not scenes:
            scenes = [
                {
                    "order": i,
                    "filename": f"{i:02d}_scene-cut.md",
                    "cut_description": f"씬 {i}",
                    "image_prompt": f"Scene {i} for {context.keyword}",
                    "title": f"씬 {i}",
                    "scene_type": "",
                    "seedance_prompt": "",
                }
                for i in range(1, min(self.scene_count, 10) + 1)
            ]

        project = self.db.get_project(project_id)
        for scene in scenes:
            scene["image_file"] = scene_image_name(project, scene)

        for idx, scene in enumerate(scenes):
            order = scene["order"]
            handoff = "art_director" if idx + 1 < len(scenes) else "thumbnail_designer"

            def _gen_png(s: dict = scene) -> str:
                seedance = s.get("seedance_prompt") or s.get("image_prompt", "")
                if not seedance:
                    return "Seedance 프롬프트 없음 — PNG 생략"
                png_path = scene_png_path(self.output_dir, self.config, project, s)
                result = generate_reference_image(seedance, png_path, config=self.config)
                if result.ok:
                    return f"PNG 저장: {png_path.name} ({result.bytes_written // 1024} KB)"
                return f"PNG 저장 실패: {result.error}"

            self._run_task(
                project_id,
                "art_director",
                f"씬 {order} 참조 이미지 ({scene.get('title', order)})",
                _gen_png,
                handoff_to=handoff,
            )

        thumbs_raw = self._run_task(
            project_id,
            "thumbnail_designer",
            "썸네일 3종 기획",
            lambda: self.thumbnail_designer.design(context),
            handoff_to="hr_manager",
        )
        thumbnails = parse_json_list(thumbs_raw)
        if not thumbnails:
            thumbnails = [
                {"concept": "A", "text": context.keyword, "prompt": "youtube thumbnail"},
                {"concept": "B", "text": "?", "prompt": "youtube thumbnail variant"},
                {"concept": "C", "text": "!", "prompt": "youtube thumbnail variant 2"},
            ]

        project = self.db.get_project(project_id)
        root, manifest = create_project_tree(
            self.output_dir,
            project,
            context,
            scenes,
            thumbnails,
            config=self.config,
        )

        manifest_path = root / "manifest.json"
        if manifest_path.is_file():
            import json

            from core.youtube.project_fs import format_storyboard_markdown

            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            for item, scene in zip(data.get("scenes", []), scenes):
                png_name = scene.get("image_file", "")
                if (root / "scene" / png_name).is_file():
                    item["image"] = f"scene/{png_name}"
                    item["image_ready"] = True
            manifest_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

            storyboard_dir = self.config.get("storage", {}).get("storyboard_dir", "storyboard")
            slug = slugify(project.keyword)
            board_path = root / storyboard_dir / f"{slug}.md"
            board_path.write_text(
                format_storyboard_markdown(project, context, scenes),
                encoding="utf-8",
            )
        manifest_str = root.joinpath("manifest.json").read_text(encoding="utf-8")
        self.db.update_project(
            project_id,
            project_dir=str(root),
            manifest=manifest_str,
            status=ProjectStatus.HR_REVIEW,
        )

        recs = self.hr.evaluate_agents()
        rec_text = "\n".join(f"- {r.agent_id}: {r.action} ({r.reason})" for r in recs)
        probation = self.hr.apply_replacements(recs)

        hr_report = self._run_task(
            project_id,
            "hr_manager",
            "세션 HR 리포트",
            lambda: self.hr_agent.session_report(self.hr.metrics_summary(), rec_text),
            handoff_to=None,
        )
        (root / "hr_report.md").write_text(hr_report, encoding="utf-8")
        if probation:
            (root / "hr_actions.txt").write_text("\n".join(probation), encoding="utf-8")

        self.db.update_project(project_id, status=ProjectStatus.COMPLETED)
        self._log(project_id, "system", f"프로젝트 완료: {root}")
        if self.visual:
            self.visual.run_completed(status="completed")

        files = [
            str(root / "manifest.json"),
            str(root / "story" / f"{slugify(project.keyword)}.md"),
            str(root / "storyboard" / f"{slugify(project.keyword)}.md"),
            str(root / "hr_report.md"),
        ]
        return ProjectRunResult(
            project_id=project_id,
            status=ProjectStatus.COMPLETED,
            output_files=files,
            project_dir=str(root),
            message="유튜브 프로젝트 패키지 생성 완료",
        )

    def regenerate_scene_images(self, keyword: str) -> list[str]:
        """DB에 저장된 conti에서 씬 PNG만 다시 생성 (스토리·시놉 재실행 없음)."""
        projects = self.db.list_projects()
        project = next((p for p in projects if p.keyword == keyword), None)
        if not project:
            raise ValueError(f"프로젝트 없음: {keyword}")

        context = YouTubeContext(
            keyword=project.keyword,
            channel=self.channel,
            story=project.story,
            synopsis=project.synopsis,
            conti=project.conti,
        )
        scenes = parse_mv_scenes(project.conti, project.keyword)
        if not scenes:
            raise ValueError(f"씬 파싱 실패 — conti 형식 확인: {keyword}")

        logs: list[str] = []
        for scene in scenes:
            scene["image_file"] = scene_image_name(project, scene)
            seedance = scene.get("seedance_prompt") or scene.get("image_prompt", "")
            if not seedance:
                logs.append(f"씬 {scene['order']}: 프롬프트 없음 — 생략")
                continue
            png_path = scene_png_path(self.output_dir, self.config, project, scene)
            result = generate_reference_image(seedance, png_path, config=self.config)
            if result.ok:
                logs.append(f"씬 {scene['order']}: {png_path.name} ({result.bytes_written // 1024} KB)")
            else:
                logs.append(f"씬 {scene['order']}: 실패 — {result.error}")

        if project.synopsis or project.conti:
            from core.youtube.project_fs import format_storyboard_markdown

            slug = slugify(project.keyword)
            board_path = self.output_dir / "storyboard" / f"{slug}.md"
            board_path.write_text(
                format_storyboard_markdown(project, context, scenes),
                encoding="utf-8",
            )
            logs.append(f"storyboard 갱신: {board_path}")

        return logs

    def _escalate_ideas(
        self,
        project_id: int,
        context: YouTubeContext,
        reason: str,
    ) -> ProjectRunResult:
        self.db.update_project(project_id, status=ProjectStatus.NEEDS_NEW_IDEA)
        alternatives = self._run_task(
            project_id,
            "idea_scout",
            f"새 아이디어 {self.idea_candidates}종 제안",
            lambda: self.idea_scout.propose_alternatives(context, self.idea_candidates, reason),
            handoff_to=None,
        )
        out_dir = self.output_dir / f"EP{project_id:03d}_needs_idea"
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "alternatives.json").write_text(alternatives, encoding="utf-8")
        (out_dir / "failure_reason.txt").write_text(reason, encoding="utf-8")

        if self.visual:
            self.visual.run_completed(status="needs_idea")

        return ProjectRunResult(
            project_id=project_id,
            status=ProjectStatus.NEEDS_NEW_IDEA,
            output_files=[str(out_dir / "alternatives.json")],
            project_dir=str(out_dir),
            message=f"{reason} — idea_scout가 새 아이디어를 제안했습니다. `yt run <새키워드>`로 재시도하세요.",
        )
