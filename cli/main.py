from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.db import Database
from core.llm import create_llm_client
from core.models import GoalStatus
from core.orchestrator import ContentTeamOrchestrator
from core.pixelpulse_bridge import PixelPulseBridge, create_pixelpulse, start_dashboard
from core.locale import SUPPORTED_LANGS, get_locale
from cli import youtube_cli

app = typer.Typer(help="미니 콘텐츠 팀 — 로컬 AI 조직 MVP")
app.add_typer(youtube_cli.app, name="yt", help="유튜브 AI 조직 파이프라인")
console = Console()

_DASHBOARD_PP = None
_DASHBOARD_BRIDGE = None
_DASHBOARD_LANG: str | None = None


def _make_orchestrator(
    provider: str | None = None,
    visual: PixelPulseBridge | None = None,
    lang: str | None = None,
) -> ContentTeamOrchestrator:
    def on_log(agent: str, message: str) -> None:
        console.print(f"[dim][{agent}][/dim] {message}")

    return ContentTeamOrchestrator(
        config_path=ROOT / "config.yaml",
        llm=create_llm_client(provider),
        on_log=on_log,
        visual=visual,
        lang=lang,
    )


def _reset_dashboard() -> None:
    global _DASHBOARD_PP, _DASHBOARD_BRIDGE, _DASHBOARD_LANG
    _DASHBOARD_PP = None
    _DASHBOARD_BRIDGE = None
    _DASHBOARD_LANG = None


def _ensure_dashboard(
    port: int = 8765,
    open_browser: bool = True,
    lang: str | None = None,
) -> PixelPulseBridge:
    global _DASHBOARD_PP, _DASHBOARD_BRIDGE, _DASHBOARD_LANG
    locale = get_locale(lang)
    if _DASHBOARD_BRIDGE is None or _DASHBOARD_LANG != locale.code:
        _reset_dashboard()
        _DASHBOARD_LANG = locale.code
        _DASHBOARD_PP = create_pixelpulse(locale)
        _DASHBOARD_BRIDGE = PixelPulseBridge(_DASHBOARD_PP, locale)
        thread = threading.Thread(
            target=start_dashboard,
            kwargs={
                "pp": _DASHBOARD_PP,
                "port": port,
                "open_browser": open_browser,
                "default_lang": locale.code,
            },
            daemon=True,
        )
        thread.start()
        time.sleep(1.5)
    return _DASHBOARD_BRIDGE


@app.command()
def run(
    topic: str = typer.Argument(..., help="블로그 주제"),
    length: str = typer.Option("short", help="글 길이: short | medium | long"),
    provider: str = typer.Option(None, help="LLM provider: openai | anthropic | mock"),
    lang: str = typer.Option(None, help="언어: en | ko | ko-mixed"),
) -> None:
    """콘텐츠 팀 파이프라인 실행 (승인 전까지)"""
    locale = get_locale(lang)
    console.print(Panel.fit(
        f"[bold]주제[/bold]: {topic}\n[length]{length}[/length]\n[dim]lang: {locale.label}[/dim]",
        title="미니 콘텐츠 팀",
    ))
    orchestrator = _make_orchestrator(provider, lang=lang)

    with console.status("[bold green]에이전트 팀 작업 중..."):
        result = orchestrator.run_until_approval(topic, length)

    if result.status == GoalStatus.FAILED:
        console.print(f"[red]실패:[/red] {result.message}")
        raise typer.Exit(code=1)

    console.print(f"\n[green]Goal #{result.goal_id}[/green] — {result.message}")
    for path in result.output_files:
        console.print(f"  preview: {path}")
    console.print(f"\n다음 명령: [bold]python -m cli.main approve {result.goal_id}[/bold]")


@app.command("run-visual")
def run_visual(
    topic: str = typer.Argument(..., help="블로그 주제"),
    length: str = typer.Option("short", help="글 길이: short | medium | long"),
    provider: str = typer.Option(None, help="LLM provider: openai | anthropic | mock"),
    port: int = typer.Option(8765, help="PixelPulse 대시보드 포트"),
    keep_alive: bool = typer.Option(True, help="작업 후 대시보드 유지"),
    lang: str = typer.Option(None, help="언어: en | ko | ko-mixed"),
) -> None:
    """PixelPulse 픽셀 대시보드 + 콘텐츠 팀 실행"""
    locale = get_locale(lang)
    console.print(Panel.fit(
        f"[bold]주제[/bold]: {topic}\n[length]{length}[/length]\n"
        f"[dim]lang: {locale.label}[/dim]\n"
        f"dashboard: [link=http://localhost:{port}]http://localhost:{port}[/link]",
        title=locale.dashboard_title,
    ))
    bridge = _ensure_dashboard(port=port, open_browser=True, lang=lang)
    orchestrator = _make_orchestrator(provider, visual=bridge, lang=lang)

    with console.status("[bold green]에이전트 팀 작업 중... (대시보드에서 실시간 확인)"):
        result = orchestrator.run_until_approval(topic, length)

    if result.status == GoalStatus.FAILED:
        console.print(f"[red]실패:[/red] {result.message}")
        raise typer.Exit(code=1)

    console.print(f"\n[green]Goal #{result.goal_id}[/green] — {result.message}")
    for path in result.output_files:
        console.print(f"  preview: {path}")
    console.print(
        f"\n대시보드: [link=http://localhost:{port}]http://localhost:{port}[/link]\n"
        f"승인: [bold]python -m cli.main approve {result.goal_id} --visual --lang {locale.code}[/bold]"
    )
    if keep_alive:
        console.print("\n[dim]대시보드를 유지 중... 종료하려면 Ctrl+C[/dim]")
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            console.print("[dim]대시보드 종료[/dim]")


@app.command()
def dashboard(
    port: int = typer.Option(8765, help="PixelPulse 대시보드 포트"),
    lang: str = typer.Option(None, help="언어: en | ko | ko-mixed"),
) -> None:
    """PixelPulse 대시보드만 실행 (데모 모드)"""
    locale = get_locale(lang)
    console.print(f"[bold]{locale.dashboard_title}[/bold] → http://localhost:{port}")
    console.print(f"[dim]lang: {locale.label}[/dim]")
    console.print("종료: Ctrl+C")
    pp = create_pixelpulse(locale)
    start_dashboard(pp, port=port, open_browser=True, default_lang=locale.code)


@app.command("langs")
def list_langs() -> None:
    """지원 언어 목록"""
    table = Table(title="Languages")
    table.add_column("Code")
    table.add_column("Label")
    table.add_column("Dashboard Title")
    for code in SUPPORTED_LANGS:
        loc = get_locale(code)
        table.add_row(code, loc.label, loc.dashboard_title)
    console.print(table)


@app.command()
def approve(
    goal_id: int = typer.Argument(..., help="Goal ID"),
    note: str = typer.Option("", help="승인 메모"),
    provider: str = typer.Option(None, help="LLM provider"),
    visual: bool = typer.Option(False, help="PixelPulse 대시보드 연동"),
    port: int = typer.Option(8765, help="PixelPulse 포트"),
    lang: str = typer.Option(None, help="언어: en | ko | ko-mixed"),
) -> None:
    """CEO 승인 후 SNS 글 생성 및 최종 저장"""
    bridge = _ensure_dashboard(port=port, open_browser=visual, lang=lang) if visual else None
    orchestrator = _make_orchestrator(provider, visual=bridge, lang=lang)
    with console.status("[bold green]승인 처리 및 SNS 생성 중..."):
        result = orchestrator.approve(goal_id, note)

    console.print(f"[green]Goal #{result.goal_id}[/green] — {result.message}")
    for path in result.output_files:
        console.print(f"  output: {path}")


@app.command("reject")
def reject_goal(
    goal_id: int = typer.Argument(..., help="Goal ID"),
    feedback: str = typer.Option(..., prompt="반려 사유", help="Editor에게 전달할 피드백"),
    provider: str = typer.Option(None, help="LLM provider"),
) -> None:
    """CEO 반려 → Editor 재검수"""
    orchestrator = _make_orchestrator(provider)
    with console.status("[bold yellow]반려 처리 및 재검수 중..."):
        result = orchestrator.reject(goal_id, feedback)

    console.print(f"[yellow]Goal #{result.goal_id}[/yellow] — {result.message}")
    for path in result.output_files:
        console.print(f"  preview: {path}")


@app.command()
def status(
    goal_id: int = typer.Argument(..., help="Goal ID"),
) -> None:
    """Goal 상태, task, log 조회"""
    db = Database(ROOT / "state.db")
    goal = db.get_goal(goal_id)
    tasks = db.list_tasks(goal_id)
    logs = db.list_logs(goal_id)

    console.print(Panel.fit(
        f"[bold]#{goal.id}[/bold] {goal.topic}\n"
        f"status: [cyan]{goal.status.value}[/cyan]\n"
        f"length: {goal.length}",
        title="Goal",
    ))

    task_table = Table(title="Tasks")
    task_table.add_column("ID")
    task_table.add_column("Agent")
    task_table.add_column("Title")
    task_table.add_column("Status")
    for task in tasks:
        task_table.add_row(str(task.id), task.agent, task.title, task.status.value)
    console.print(task_table)

    log_table = Table(title="Logs")
    log_table.add_column("Agent")
    log_table.add_column("Message")
    for log in logs[-10:]:
        log_table.add_row(log.agent, log.message)
    console.print(log_table)


@app.command("list")
def list_goals() -> None:
    """최근 Goal 목록"""
    db = Database(ROOT / "state.db")
    goals = db.list_goals()

    table = Table(title="Recent Goals")
    table.add_column("ID")
    table.add_column("Topic")
    table.add_column("Status")
    table.add_column("Length")
    for goal in goals:
        table.add_row(str(goal.id), goal.topic[:40], goal.status.value, goal.length)
    console.print(table)


if __name__ == "__main__":
    app()
