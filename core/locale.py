from __future__ import annotations

from dataclasses import dataclass


SUPPORTED_LANGS = ("en", "ko", "ko-mixed")


@dataclass(frozen=True)
class Locale:
    code: str
    label: str
    dashboard_title: str
    teams: dict[str, str]
    roles: dict[str, str]
    agent_display: dict[str, str]
    tasks: dict[str, str]
    logs: dict[str, str]
    visual: dict[str, str]
    messages: dict[str, str]

    def t(self, key: str, **kwargs: str) -> str:
        bucket, name = key.split(".", 1)
        table = {
            "task": self.tasks,
            "log": self.logs,
            "visual": self.visual,
            "msg": self.messages,
        }.get(bucket)
        if table is None:
            raise KeyError(key)
        text = table[name]
        if kwargs:
            return text.format(**kwargs)
        return text

    def agent_name(self, internal: str) -> str:
        return self.agent_display.get(internal, internal)


LOCALES: dict[str, Locale] = {
    "en": Locale(
        code="en",
        label="English",
        dashboard_title="Mini Content Team",
        teams={
            "strategy": "Strategy",
            "research": "Research Lab",
            "content": "Content Studio",
            "review": "Editorial",
            "publish": "Publishing",
        },
        roles={
            "ceo": "Goals, outline, final approval",
            "researcher": "Research and key points",
            "writer": "Blog draft writing",
            "editor": "Tone, structure, proofreading",
            "sns": "Short SNS posts",
        },
        agent_display={
            "CEO": "CEO",
            "Researcher": "Researcher",
            "Writer": "Writer",
            "Editor": "Editor",
            "SNS Agent": "SNS Agent",
            "System": "System",
        },
        tasks={
            "plan": "Plan goals and outline",
            "research": "Research key points",
            "write": "Write blog draft",
            "edit": "Review and improve draft",
            "sns": "Create SNS posts",
            "reedit": "Revise after feedback",
        },
        logs={
            "project_started": "New content project: {topic}",
            "task_started": "Started: {title}",
            "task_done": "Done: {title}",
            "task_failed": "Failed: {title} ({error})",
            "waiting_approval": "Waiting for final approval",
            "approved": "Approved: {note}",
            "published": "Published ({note})",
        },
        visual={
            "task_in_progress": "Working on: {title}",
            "task_done": "Finished: {title}",
            "handoff": "Handoff: {title}",
            "waiting_approval": "Waiting for your approval...",
            "approved_default": "Approved",
        },
        messages={
            "pending_approval": "Waiting for CEO approval. Run `approve <goal_id>`.",
            "completed": "Content team run completed.",
            "approval_note": "CEO final approval pending",
            "approved_note": "Approved",
        },
    ),
    "ko": Locale(
        code="ko",
        label="한국어",
        dashboard_title="미니 콘텐츠 팀",
        teams={
            "strategy": "전략실",
            "research": "리서치실",
            "content": "콘텐츠실",
            "review": "편집실",
            "publish": "배포실",
        },
        roles={
            "ceo": "목표·목차·최종 승인",
            "researcher": "핵심 포인트 조사",
            "writer": "블로그 초안 작성",
            "editor": "톤·구조·오타 검수",
            "sns": "SNS 짧은 글 작성",
        },
        agent_display={
            "CEO": "총괄",
            "Researcher": "리서처",
            "Writer": "작가",
            "Editor": "편집자",
            "SNS Agent": "SNS 담당",
            "System": "시스템",
        },
        tasks={
            "plan": "목표 및 목차 기획",
            "research": "핵심 포인트 조사",
            "write": "블로그 초안 작성",
            "edit": "초안 검수 및 개선",
            "sns": "SNS 짧은 글 생성",
            "reedit": "반려 피드백 반영 재검수",
        },
        logs={
            "project_started": "새 콘텐츠 프로젝트 시작: {topic}",
            "task_started": "시작: {title}",
            "task_done": "완료: {title}",
            "task_failed": "실패: {title} ({error})",
            "waiting_approval": "최종 승인 대기 중",
            "approved": "승인 완료: {note}",
            "published": "콘텐츠 발행 완료 ({note})",
        },
        visual={
            "task_in_progress": "{title} 진행 중...",
            "task_done": "{title} 완료",
            "handoff": "{title} 결과 전달",
            "waiting_approval": "최종 승인 대기 중...",
            "approved_default": "승인됨",
        },
        messages={
            "pending_approval": "CEO 승인 대기 중입니다. `approve <goal_id>` 로 승인하세요.",
            "completed": "콘텐츠 팀 작업이 완료되었습니다.",
            "approval_note": "CEO 최종 승인 대기",
            "approved_note": "승인됨",
        },
    ),
    "ko-mixed": Locale(
        code="ko-mixed",
        label="한국어+개발용어",
        dashboard_title="미니 콘텐츠 팀 · Dev Mode",
        teams={
            "strategy": "Strategy",
            "research": "Research Lab",
            "content": "Content Studio",
            "review": "Editorial",
            "publish": "Publishing",
        },
        roles={
            "ceo": "goal 쪼개고 approve 받는 총괄",
            "researcher": "자료 research해서 포인트 정리",
            "writer": "draft 글 쓰는 역할",
            "editor": "review하고 tone 맞추기",
            "sns": "SNS용 짧은 post 만들기",
        },
        agent_display={
            "CEO": "CEO",
            "Researcher": "Researcher",
            "Writer": "Writer",
            "Editor": "Editor",
            "SNS Agent": "SNS Agent",
            "System": "System",
        },
        tasks={
            "plan": "outline이랑 goal 기획하기",
            "research": "핵심 포인트 research",
            "write": "blog draft 작성",
            "edit": "draft review & polish",
            "sns": "SNS post 생성",
            "reedit": "feedback 반영해서 re-review",
        },
        logs={
            "project_started": "새 run 시작 — topic: {topic}",
            "task_started": "시작함 → {title}",
            "task_done": "끝냄 ✓ {title}",
            "task_failed": "실패... {title} ({error})",
            "waiting_approval": "approve 기다리는 중",
            "approved": "approve 완료: {note}",
            "published": "publish 완료 ({note})",
        },
        visual={
            "task_in_progress": "{title} 하는 중~",
            "task_done": "{title} 끝!",
            "handoff": "{title} 넘겨요 → next agent",
            "waiting_approval": "CEO approve 기다리는 중...",
            "approved_default": "OK, approve!",
        },
        messages={
            "pending_approval": "approve 대기 중. `approve <goal_id> --visual` 치면 됨.",
            "completed": "run completed — output 폴더 확인!",
            "approval_note": "CEO approve pending",
            "approved_note": "approved",
        },
    ),
}


def get_locale(lang: str | None) -> Locale:
    code = (lang or "ko-mixed").lower().replace("_", "-")
    if code not in LOCALES:
        supported = ", ".join(SUPPORTED_LANGS)
        raise ValueError(f"지원하지 않는 lang: {lang}. 사용 가능: {supported}")
    return LOCALES[code]


UI_PACKS: dict[str, dict[str, str]] = {
    "en": {
        "app_title": "PIXELPULSE",
        "mission_control": "Mission Control",
        "connecting": "connecting",
        "demo": "▶ Demo",
        "teams_btn": "Teams",
        "panel": "◧ Panel",
        "run_cost": "Run Cost",
        "logs_toggle": "▼ Logs",
        "pipeline": "Pipeline",
        "agent_activity": "Agent Activity",
        "active_runs": "Active Runs",
        "run_history": "Run History",
        "agent_comms": "Agent Comms",
        "event_log": "Event Log",
        "search": "Search...",
        "all_teams": "All Teams",
    },
    "ko": {
        "app_title": "픽셀펄스",
        "mission_control": "미션 컨트롤",
        "connecting": "연결 중",
        "demo": "▶ 데모",
        "teams_btn": "팀",
        "panel": "◧ 패널",
        "run_cost": "실행 비용",
        "logs_toggle": "▼ 로그",
        "pipeline": "파이프라인",
        "agent_activity": "에이전트 활동",
        "active_runs": "진행 중",
        "run_history": "실행 기록",
        "agent_comms": "에이전트 대화",
        "event_log": "이벤트 로그",
        "search": "검색...",
        "all_teams": "전체 팀",
    },
    "ko-mixed": {
        "app_title": "PIXELPULSE",
        "mission_control": "Mission Control",
        "connecting": "connecting",
        "demo": "▶ Demo",
        "teams_btn": "Teams",
        "panel": "◧ Panel",
        "run_cost": "Run Cost",
        "logs_toggle": "▼ Logs",
        "pipeline": "Pipeline",
        "agent_activity": "Agent Activity",
        "active_runs": "Active Runs",
        "run_history": "Run History",
        "agent_comms": "Agent Comms",
        "event_log": "Event Log",
        "search": "Search...",
        "all_teams": "All Teams",
    },
}


def locale_pack_for_pixelpulse(lang: str | None) -> dict:
    loc = get_locale(lang)
    return {
        "code": loc.code,
        "label": loc.label,
        "title": loc.dashboard_title,
        "teams": loc.teams,
        "roles": loc.roles,
        "ui": UI_PACKS[loc.code],
    }


YOUTUBE_PACKS: dict[str, dict] = {
    "en": {
        "title": "Studio Doeun",
        "teams": {
            "brand": "Brand Lab",
            "story": "Story Studio",
            "production": "Production",
            "assets": "Asset Studio",
            "ops": "Ops & HR",
        },
        "roles": {
            "brand_guard": "Channel DNA validation",
            "idea_scout": "Keyword & idea scouting",
            "story_writer": "Story draft writing",
            "story_reviewer": "Story competitiveness review",
            "synopsis_writer": "Synopsis & storyboard",
            "synopsis_reviewer": "Synopsis review",
            "project_pm": "Project folder & manifest",
            "art_director": "Scene images & naming",
            "thumbnail_designer": "Thumbnail concepts",
            "hr_manager": "Agent performance & HR",
        },
        "yt_ui": {
            "run": "Run",
            "keyword_ph": "Keyword",
            "status_running": "Running",
            "status_done": "Done",
            "status_err": "Error",
        },
        "team_phases": {
            "brand": "① IDEATION",
            "story": "② STORY",
            "production": "③ PRODUCTION",
            "assets": "④ ASSETS",
            "ops": "⑤ OPS & HR",
        },
    },
    "ko": {
        "title": "스튜디오 도은",
        "teams": {
            "brand": "브랜드실",
            "story": "스토리실",
            "production": "제작실",
            "assets": "에셋실",
            "ops": "운영·인사",
        },
        "roles": {
            "brand_guard": "채널 DNA 검증",
            "idea_scout": "키워드·아이디어 발굴",
            "story_writer": "스토리 초안",
            "story_reviewer": "스토리 경쟁력 검수",
            "synopsis_writer": "시놉·콘티 작성",
            "synopsis_reviewer": "시놉·콘티 검수",
            "project_pm": "프로젝트 폴더·manifest",
            "art_director": "씬 이미지·네이밍",
            "thumbnail_designer": "썸네일 3종",
            "hr_manager": "에이전트 실적·HR",
        },
        "yt_ui": {
            "run": "실행",
            "keyword_ph": "키워드",
            "status_running": "실행 중",
            "status_done": "완료",
            "status_err": "오류",
        },
        "team_phases": {
            "brand": "① 기획",
            "story": "② 스토리",
            "production": "③ 제작",
            "assets": "④ 에셋",
            "ops": "⑤ 운영·HR",
        },
    },
    "ko-mixed": {
        "title": "Studio Doeun",
        "teams": {
            "brand": "Brand Lab",
            "story": "Story Studio",
            "production": "Production",
            "assets": "Asset Studio",
            "ops": "Ops & HR",
        },
        "roles": {
            "brand_guard": "channel DNA guard",
            "idea_scout": "keyword·idea scout",
            "story_writer": "story draft",
            "story_reviewer": "story review",
            "synopsis_writer": "synopsis·conti",
            "synopsis_reviewer": "synopsis review",
            "project_pm": "project folder·manifest",
            "art_director": "scene asset·naming",
            "thumbnail_designer": "thumbnail 3 variants",
            "hr_manager": "HR·token metrics",
        },
        "yt_ui": {
            "run": "Run",
            "keyword_ph": "keyword",
            "status_running": "running",
            "status_done": "done",
            "status_err": "error",
        },
        "team_phases": {
            "brand": "① IDEATION",
            "story": "② STORY",
            "production": "③ PRODUCTION",
            "assets": "④ ASSETS",
            "ops": "⑤ OPS & HR",
        },
    },
}


def locale_pack_for_youtube_pixelpulse(lang: str | None) -> dict:
    loc = get_locale(lang)
    yt = YOUTUBE_PACKS.get(loc.code, YOUTUBE_PACKS["ko-mixed"])
    return {
        "code": loc.code,
        "label": loc.label,
        "title": yt["title"],
        "teams": yt["teams"],
        "roles": yt["roles"],
        "ui": UI_PACKS[loc.code],
        "yt_ui": yt.get("yt_ui", {}),
        "team_phases": yt.get("team_phases", {}),
        "app_title": yt["title"],
    }
