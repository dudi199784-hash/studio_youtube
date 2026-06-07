from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

from core.llm import create_llm_client
from core.youtube.models import ProjectStatus
from core.youtube.orchestrator import YouTubeOrchestrator
from core.youtube.pixelpulse import YouTubePixelPulseBridge


class YouTubeDashboardService:
    """PixelPulse 대시보드에서 키워드 run 요청을 백그라운드로 실행."""

    def __init__(self, root: Path | None = None) -> None:
        self.root = root or Path(__file__).resolve().parents[2]
        self.pp = None
        self.bridge: YouTubePixelPulseBridge | None = None
        self._running = False
        self._lock = threading.Lock()
        self._last: dict[str, Any] = {}

    def attach(self, pp) -> None:
        self.pp = pp
        self.bridge = YouTubePixelPulseBridge(pp)

    def is_running(self) -> bool:
        return self._running

    def start_run(self, keyword: str, provider: str = "mock") -> dict[str, Any]:
        keyword = (keyword or "").strip()
        if not keyword:
            return {"ok": False, "error": "키워드를 입력하세요."}
        if len(keyword) > 120:
            return {"ok": False, "error": "키워드는 120자 이하로 입력하세요."}

        with self._lock:
            if self._running:
                return {"ok": False, "error": "이미 파이프라인이 실행 중입니다."}
            self._running = True

        self._last = {
            "keyword": keyword,
            "provider": provider,
            "status": "running",
            "project_id": None,
            "message": "실행 중…",
            "project_dir": "",
            "ok": True,
        }

        thread = threading.Thread(
            target=self._run_worker,
            args=(keyword, provider),
            daemon=True,
        )
        thread.start()
        return {
            "ok": True,
            "message": f"「{keyword}」파이프라인을 시작했습니다.",
            "keyword": keyword,
        }

    def _run_worker(self, keyword: str, provider: str) -> None:
        try:
            if self.bridge is None:
                raise RuntimeError("대시보드 서비스가 초기화되지 않았습니다.")
            orchestrator = YouTubeOrchestrator(
                config_path=self.root / "youtube.yaml",
                llm=create_llm_client(provider),
                visual=self.bridge,
            )
            result = orchestrator.run(keyword)
            self._last = {
                "ok": result.status != ProjectStatus.FAILED,
                "keyword": keyword,
                "provider": provider,
                "status": result.status.value,
                "project_id": result.project_id,
                "message": result.message,
                "project_dir": result.project_dir or "",
                "output_files": result.output_files,
            }
        except Exception as exc:
            self._last = {
                "ok": False,
                "keyword": keyword,
                "provider": provider,
                "status": "failed",
                "project_id": None,
                "message": str(exc),
                "error": str(exc),
                "project_dir": "",
            }
        finally:
            with self._lock:
                self._running = False

    def get_status(self) -> dict[str, Any]:
        return {"running": self._running, **self._last}

    def channel_info(self) -> dict[str, Any]:
        import yaml

        path = self.root / "youtube.yaml"
        with path.open("r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
        ch = config.get("channel", {})
        wf = config.get("workflow", {})
        return {
            "channel": ch.get("name", "YouTube"),
            "max_rejections": wf.get("max_rejections", 3),
            "providers": ["mock", "openai", "anthropic"],
        }
