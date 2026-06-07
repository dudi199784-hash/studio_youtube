from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from core.locale import (
    SUPPORTED_LANGS,
    get_locale,
    locale_pack_for_pixelpulse,
    locale_pack_for_youtube_pixelpulse,
)

PARTNER_STATIC = Path(__file__).resolve().parent.parent / "ui" / "pixelpulse"
LANG_COOKIE = "partner_lang"
INJECT_HEAD = '<script>window.PARTNER_DEFAULT_LANG="{lang}";</script>'
INJECT_BODY = (
    '<link rel="stylesheet" href="/partner/static/lang-switcher.css">'
    '<script src="/partner/static/lang-boot.js"></script>'
)
INJECT_YT_HEAD = (
    '<script>window.PARTNER_YT_MODE=true;window.PARTNER_APP_TITLE="{app_title}";</script>'
)
INJECT_YT_BODY = (
    '<link rel="stylesheet" href="/partner/static/youtube-theme.css">'
    '<script src="/partner/static/youtube-theme.js"></script>'
    '<link rel="stylesheet" href="/partner/static/yt-control.css">'
    '<script src="/partner/static/yt-control.js"></script>'
)


def _read_lang_from_request(request, default_lang: str) -> str:
    cookie = request.cookies.get(LANG_COOKIE)
    if cookie in SUPPORTED_LANGS:
        return cookie
    query = request.query_params.get("lang")
    if query in SUPPORTED_LANGS:
        return query
    return default_lang


def _localize_config(config: dict[str, Any], lang: str, youtube: bool = False) -> dict[str, Any]:
    pack = locale_pack_for_youtube_pixelpulse(lang) if youtube else locale_pack_for_pixelpulse(lang)
    localized = dict(config)
    localized["title"] = pack["title"]

    teams = localized.get("teams", {})
    team_phases = pack.get("team_phases", {})
    for team_id, team_data in teams.items():
        updated = dict(team_data)
        if team_id in pack["teams"]:
            updated["label"] = pack["teams"][team_id]
        if team_id in team_phases:
            updated["phase"] = team_phases[team_id]
        teams[team_id] = updated
    localized["teams"] = teams

    roles = dict(localized.get("agent_roles", {}))
    for agent_id in list(roles.keys()):
        if agent_id in pack["roles"]:
            roles[agent_id] = pack["roles"][agent_id]
    localized["agent_roles"] = roles

    agents = localized.get("agents", {})
    for agent_id, agent_data in agents.items():
        if agent_id in pack["roles"]:
            updated = dict(agent_data)
            updated["role"] = pack["roles"][agent_id]
            agents[agent_id] = updated
    localized["agents"] = agents

    if youtube:
        localized["team_phases"] = team_phases
        localized["agent_display_names"] = _youtube_agent_display_names()
        localized["yt_ui"] = pack.get("yt_ui", {})
    return localized


def _youtube_agent_display_names() -> dict[str, str]:
    import yaml

    yt_path = Path(__file__).resolve().parent.parent / "youtube.yaml"
    if not yt_path.exists():
        return {}
    with yt_path.open("r", encoding="utf-8") as f:
        yt = yaml.safe_load(f)
    names: dict[str, str] = {}
    for agent_id, meta in yt.get("agents", {}).items():
        names[agent_id] = meta.get("name", agent_id.replace("_", " ").title())
    return names


async def _response_body(response) -> bytes:
    body = b""
    async for chunk in response.body_iterator:
        body += chunk
    return body


def patch_youtube_controls(app, service) -> None:
    from core.youtube.api_routes import register_youtube_routes

    register_youtube_routes(app, service)


def patch_pixelpulse_app(
    app,
    default_lang: str = "ko-mixed",
    youtube_service=None,
    inject_lang: bool = True,
) -> None:
    from fastapi import Request
    from fastapi.responses import HTMLResponse, JSONResponse, Response
    from fastapi.staticfiles import StaticFiles

    if PARTNER_STATIC.exists():
        app.mount("/partner/static", StaticFiles(directory=str(PARTNER_STATIC)), name="partner-static")

    if youtube_service is not None:
        patch_youtube_controls(app, youtube_service)

    youtube_mode = youtube_service is not None

    @app.get("/partner/api/locales")
    async def partner_locales() -> JSONResponse:
        pack_fn = locale_pack_for_youtube_pixelpulse if youtube_mode else locale_pack_for_pixelpulse
        return JSONResponse({code: pack_fn(code) for code in SUPPORTED_LANGS})

    @app.middleware("http")
    async def partner_localization(request: Request, call_next):
        lang = _read_lang_from_request(request, default_lang)
        response = await call_next(request)

        if request.query_params.get("lang") in SUPPORTED_LANGS:
            response.set_cookie(LANG_COOKIE, request.query_params["lang"], max_age=60 * 60 * 24 * 365)

        if request.url.path == "/api/config" and response.status_code == 200:
            body = await _response_body(response)
            config = json.loads(body.decode())
            headers = dict(response.headers)
            headers.pop("content-length", None)
            return JSONResponse(_localize_config(config, lang, youtube=youtube_mode), headers=headers)

        if request.url.path == "/" and response.status_code == 200:
            if hasattr(response, "path") and response.path:
                html = Path(response.path).read_text(encoding="utf-8")
            else:
                html = (await _response_body(response)).decode()

            head_inject = INJECT_HEAD.format(lang=lang) if inject_lang else ""
            body_inject = INJECT_BODY if inject_lang else ""
            if youtube_service is not None:
                yt_pack = locale_pack_for_youtube_pixelpulse(lang)
                app_title = yt_pack["title"]
                head_inject += INJECT_YT_HEAD.format(app_title=app_title)
                body_inject = INJECT_YT_BODY + body_inject
                html = html.replace(
                    '<h1 class="topbar__title">PIXELPULSE</h1>',
                    f'<h1 class="topbar__title">{app_title}</h1>',
                )
                html = html.replace(
                    "<title>PixelPulse — Agent Office</title>",
                    f"<title>{app_title}</title>",
                )
            html = html.replace("</head>", head_inject + "\n</head>")
            html = html.replace("</body>", body_inject + "\n</body>")
            resp = HTMLResponse(html)
            if request.cookies.get(LANG_COOKIE) != lang:
                resp.set_cookie(LANG_COOKIE, lang, max_age=60 * 60 * 24 * 365)
            return resp

        return response


def serve_pixelpulse(
    pp,
    port: int = 8765,
    open_browser: bool = True,
    default_lang: str = "ko-mixed",
    youtube_service=None,
    inject_lang: bool = True,
) -> None:
    import threading
    import webbrowser

    import uvicorn

    app = pp._create_app()
    patch_pixelpulse_app(
        app,
        default_lang=default_lang,
        youtube_service=youtube_service,
        inject_lang=inject_lang,
    )

    if open_browser:
        lang_q = f"?lang={default_lang}" if inject_lang else ""
        timer = threading.Timer(1.5, lambda: webbrowser.open(f"http://localhost:{port}{lang_q}"))
        timer.daemon = True
        timer.start()

    uvicorn.run(app, host="0.0.0.0", port=port, log_level="warning")


def serve_youtube_pixelpulse(
    pp,
    port: int = 8765,
    open_browser: bool = True,
    root: Path | None = None,
    default_lang: str | None = None,
) -> None:
    from core.youtube.dashboard_service import YouTubeDashboardService
    import yaml

    project_root = root or Path(__file__).resolve().parent.parent
    if default_lang is None:
        yt_path = project_root / "youtube.yaml"
        if yt_path.exists():
            with yt_path.open("r", encoding="utf-8") as f:
                default_lang = yaml.safe_load(f).get("default_lang", "ko-mixed")
        else:
            default_lang = "ko-mixed"

    service = YouTubeDashboardService(project_root)
    service.attach(pp)
    serve_pixelpulse(
        pp,
        port=port,
        open_browser=open_browser,
        default_lang=default_lang,
        youtube_service=service,
        inject_lang=True,
    )
