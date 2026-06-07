from __future__ import annotations

from fastapi import Request
from fastapi.responses import JSONResponse


def register_youtube_routes(app, service) -> None:
    @app.get("/partner/api/yt/info")
    async def yt_info() -> JSONResponse:
        return JSONResponse(service.channel_info())

    @app.get("/partner/api/yt/status")
    async def yt_status() -> JSONResponse:
        return JSONResponse(service.get_status())

    @app.post("/partner/api/yt/run")
    async def yt_run(http_request: Request) -> JSONResponse:
        data = await http_request.json()
        keyword = str(data.get("keyword", "")).strip()
        provider = str(data.get("provider", "mock") or "mock")
        if provider not in ("mock", "openai", "anthropic"):
            return JSONResponse(
                {"ok": False, "error": f"지원하지 않는 provider: {provider}"},
                status_code=400,
            )
        result = service.start_run(keyword, provider=provider)
        code = 200 if result.get("ok") else 409 if "실행 중" in result.get("error", "") else 400
        return JSONResponse(result, status_code=code)
