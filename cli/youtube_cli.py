from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

import typer
import yaml
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.llm import create_llm_client
from core.pixelpulse_server import serve_youtube_pixelpulse
from core.youtube.db import YouTubeDatabase
from core.youtube.hr import HRManager
from core.youtube.models import ProjectStatus
from core.youtube.orchestrator import YouTubeOrchestrator
from core.youtube.pixelpulse import YouTubePixelPulseBridge, create_youtube_pixelpulse

app = typer.Typer(help="유튜브 AI 조직 — 키워드 → 스토리 → 검수 → 에셋 패키지")
console = Console()

_YT_PP = None
_YT_BRIDGE = None


def _load_config() -> dict:
    path = ROOT / "youtube.yaml"
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _make_orchestrator(
    provider: str | None = None,
    visual: YouTubePixelPulseBridge | None = None,
) -> YouTubeOrchestrator:
    def on_log(agent: str, message: str) -> None:
        console.print(f"[dim][{agent}][/dim] {message}")

    return YouTubeOrchestrator(
        config_path=ROOT / "youtube.yaml",
        llm=create_llm_client(provider),
        on_log=on_log,
        visual=visual,
    )


def _ensure_yt_dashboard(port: int = 8765, lang: str | None = None) -> YouTubePixelPulseBridge:
    global _YT_PP, _YT_BRIDGE
    if _YT_BRIDGE is None:
        config = _load_config()
        _YT_PP = create_youtube_pixelpulse(config, lang=lang)
        _YT_BRIDGE = YouTubePixelPulseBridge(_YT_PP, lang=lang)
        thread = threading.Thread(
            target=serve_youtube_pixelpulse,
            kwargs={
                "pp": _YT_PP,
                "port": port,
                "open_browser": True,
                "root": ROOT,
                "default_lang": lang or _load_config().get("default_lang", "ko-mixed"),
            },
            daemon=True,
        )
        thread.start()
        time.sleep(1.5)
    return _YT_BRIDGE


@app.command("run")
def run_project(
    keyword: str = typer.Argument(..., help="시작 키워드 (예: 사과, 아침루틴)"),
    provider: str = typer.Option("mock", help="LLM: mock | openai | anthropic"),
    visual: bool = typer.Option(False, "--visual", "-v", help="PixelPulse 대시보드"),
    port: int = typer.Option(8765, help="대시보드 포트"),
    lang: str = typer.Option(None, help="UI 언어"),
) -> None:
    """키워드 하나로 유튜브 프로젝트 파이프라인 실행"""
    config = _load_config()
    console.print(Panel.fit(
        f"[bold]키워드[/bold]: {keyword}\n"
        f"[dim]채널: {config['channel']['name']}[/dim]\n"
        f"[dim]검수 거부 한도: {config['workflow']['max_rejections']}회[/dim]",
        title="YouTube AI Org",
    ))

    bridge = _ensure_yt_dashboard(port=port, lang=lang) if visual else None
    orchestrator = _make_orchestrator(provider, visual=bridge)

    with console.status("[bold green]조직 파이프라인 실행 중..."):
        result = orchestrator.run(keyword)

    color = "green" if result.status == ProjectStatus.COMPLETED else "yellow"
    if result.status == ProjectStatus.FAILED:
        color = "red"
    console.print(f"\n[{color}]Project #{result.project_id}[/{color}] — {result.message}")
    if result.project_dir:
        console.print(f"  folder: {result.project_dir}")
    for path in result.output_files:
        console.print(f"  file: {path}")

    if visual and bridge:
        console.print(f"\n대시보드: http://localhost:{port}")
        console.print("[dim]Ctrl+C로 종료[/dim]")
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            pass


@app.command("images")
def regenerate_images(
    keyword: str = typer.Argument(..., help="인물명 (예: 김연경)"),
) -> None:
    """저장된 storyboard/conti에서 참조 이미지(PNG)만 다시 생성"""
    orchestrator = _make_orchestrator("openai")
    try:
        logs = orchestrator.regenerate_scene_images(keyword)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc

    for line in logs:
        color = "green" if "KB)" in line or "갱신" in line else "yellow" if "생략" in line else "red"
        console.print(f"[{color}]{line}[/{color}]")


@app.command("list")
def list_projects() -> None:
    """최근 유튜브 프로젝트 목록"""
    db = YouTubeDatabase(ROOT / "youtube.db")
    projects = db.list_projects()
    table = Table(title="YouTube Projects")
    table.add_column("ID")
    table.add_column("Keyword")
    table.add_column("Status")
    table.add_column("Rejections")
    for p in projects:
        table.add_row(
            str(p.id),
            p.keyword[:30],
            p.status.value,
            f"story={p.story_rejections} syn={p.synopsis_rejections}",
        )
    console.print(table)


@app.command("status")
def project_status(project_id: int = typer.Argument(..., help="Project ID")) -> None:
    """프로젝트 상세"""
    db = YouTubeDatabase(ROOT / "youtube.db")
    project = db.get_project(project_id)
    tasks = db.list_tasks(project_id)

    console.print(Panel.fit(
        f"#{project.id} {project.keyword}\n"
        f"status: {project.status.value}\n"
        f"dir: {project.project_dir or '(none)'}",
        title="Project",
    ))

    t = Table(title="Tasks")
    t.add_column("Agent")
    t.add_column("Title")
    t.add_column("Status")
    t.add_column("Tokens~")
    for task in tasks:
        t.add_row(task.agent, task.title[:40], task.status.value, str(task.tokens_est))
    console.print(t)


@app.command("agents")
def agent_metrics() -> None:
    """인사팀 — 에이전트 실적"""
    config = _load_config()
    db = YouTubeDatabase(ROOT / "youtube.db")
    hr = HRManager(
        db,
        min_approval_rate=float(config.get("hr", {}).get("min_approval_rate", 0.5)),
    )
    table = Table(title="Agent Metrics (HR)")
    table.add_column("Agent")
    table.add_column("Tasks")
    table.add_column("Pass/Reject")
    table.add_column("Tokens~")
    table.add_column("Status")
    table.add_column("HR Action")
    rec_map = {r.agent_id: r for r in hr.evaluate_agents()}
    for m in db.list_agent_metrics():
        r = rec_map.get(m.agent_id)
        table.add_row(
            m.agent_id,
            str(m.tasks_done),
            f"{m.reviews_pass}/{m.reviews_reject}",
            str(m.tokens_est),
            m.status,
            r.action if r else "-",
        )
    console.print(table)


@app.command("dashboard")
def dashboard_only(
    port: int = typer.Option(8765),
    lang: str = typer.Option(None),
) -> None:
    """YouTube 조직 PixelPulse 대시보드 (키워드 입력 + Run 지원)"""
    config = _load_config()
    pp = create_youtube_pixelpulse(config, lang=lang)
    console.print(Panel.fit(
        f"[bold]YouTube Org Dashboard[/bold]\n"
        f"URL: [link=http://localhost:{port}]http://localhost:{port}[/link]\n"
        f"채널: {config['channel']['name']}\n\n"
        "[dim]상단 바에서 키워드 입력 → Run 클릭[/dim]\n"
        "[dim]종료: Ctrl+C[/dim]",
        title="Mission Control",
    ))
    serve_youtube_pixelpulse(
        pp,
        port=port,
        open_browser=True,
        root=ROOT,
        default_lang=lang or config.get("default_lang", "ko-mixed"),
    )


if __name__ == "__main__":
    app()
