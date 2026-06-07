from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

from core.youtube.models import YouTubeContext, YouTubeProject


def slugify(text: str) -> str:
    cleaned = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE)
    cleaned = re.sub(r"[\s_]+", "-", cleaned.strip())
    return cleaned[:40] or "project"


def _storage_dirs(config: dict, base_dir: Path) -> tuple[Path, Path, Path, Path]:
    storage = config.get("storage") or {}
    root = base_dir
    story = root / storage.get("story_dir", "story")
    storyboard = root / storage.get("storyboard_dir", "storyboard")
    scene = root / storage.get("scene_dir", "scene")
    for path in (root, story, storyboard, scene):
        path.mkdir(parents=True, exist_ok=True)
    return root, story, storyboard, scene


def format_story_markdown(project: YouTubeProject, context: YouTubeContext) -> str:
    today = date.today().isoformat()
    body = context.story.strip()
    if not body.startswith("#"):
        body = body.replace("\n\n", "\n\n")

    idea_block = ""
    if context.idea.strip():
        idea_block = f"\n## 기획 메모\n\n{context.idea.strip()}\n\n---\n\n"

    return f"""---
title: "{project.keyword} — 스토리"
channel: "{context.channel.name}"
project_id: {project.id}
date: {today}
---

# {project.keyword}

> **스튜디오 도은** · 인물 서사 스토리 · EP{project.id:03d} · {today}

---

{idea_block}## 본문

{body}
"""


def format_storyboard_markdown(
    project: YouTubeProject,
    context: YouTubeContext,
    scenes: list[dict],
) -> str:
    today = date.today().isoformat()
    slug = slugify(project.keyword)
    lines = [
        "---",
        f'title: "{project.keyword} — MV 스토리보드"',
        f'channel: "{context.channel.name}"',
        f"project_id: {project.id}",
        f"date: {today}",
        "---",
        "",
        f"# {project.keyword} — MV 스토리보드",
        "",
        f"> **스튜디오 도은** · Seedance 2.0 · EP{project.id:03d} · {today}",
        "",
        "---",
        "",
        "## 시놉시스",
        "",
        context.synopsis.strip() or "_(시놉시스 없음)_",
        "",
        "---",
        "",
        "## 씬 구성",
        "",
    ]

    for scene in scenes:
        order = int(scene["order"])
        title = scene.get("title", f"씬 {order}")
        scene_type = scene.get("scene_type", "")
        png_name = scene.get("image_file") or scene["filename"].replace(".md", ".png")
        reference = scene.get("reference_idea", scene.get("cut_description", ""))
        transition = scene.get("transition", "")
        seedance = scene.get("seedance_prompt", scene.get("image_prompt", ""))

        lines.extend(
            [
                f"### 씬 {order}. {title}",
                "",
                f"| 항목 | 내용 |",
                f"|------|------|",
                f"| 유형 | `{scene_type}` |",
                f"| 전환 | {transition or '—'} |",
                "",
            ]
        )

        if png_name:
            lines.extend(
                [
                    f"![씬 {order} — {title}](../scene/{png_name})",
                    "",
                ]
            )

        if reference:
            lines.extend(
                [
                    "#### 참조 이미지 아이디어",
                    "",
                    f"> {reference.replace(chr(10), chr(10) + '> ')}",
                    "",
                ]
            )

        if seedance:
            lines.extend(
                [
                    "#### Seedance 프롬프트",
                    "",
                    "```text",
                    seedance,
                    "```",
                    "",
                ]
            )

        lines.append("---")
        lines.append("")

    if context.conti.strip():
        table_match = re.search(
            r"\| 씬 번호 \|.*?(?=\n---|\n##|\Z)",
            context.conti,
            re.DOTALL,
        )
        if table_match:
            lines.extend(["## 씬 흐름 요약표", "", table_match.group(0).strip(), "", "---", ""])

        lines.extend(["## 원본 스토리board 데이터", "", context.conti.strip(), ""])

    lines.extend(
        [
            "",
            "## 파일 위치",
            "",
            f"- 스토리: [`story/{slug}.md`](../story/{slug}.md)",
            f"- 이미지: `scene/{slug}_*.png`",
            "",
        ]
    )

    return "\n".join(lines)


def scene_image_name(project: YouTubeProject, scene: dict) -> str:
    slug = slugify(project.keyword)
    order = int(scene["order"])
    stem = Path(scene["filename"]).stem
    if stem.startswith(f"{order:02d}_"):
        return f"{slug}_{stem}.png"
    return f"{slug}_{order:02d}_{stem}.png"


def create_project_tree(
    base_dir: Path,
    project: YouTubeProject,
    context: YouTubeContext,
    scenes: list[dict],
    thumbnails: list[dict],
    config: dict | None = None,
) -> tuple[Path, dict]:
    root, story_dir, storyboard_dir, scene_dir = _storage_dirs(config or {}, base_dir)
    slug = slugify(project.keyword)

    for scene in scenes:
        scene["image_file"] = scene_image_name(project, scene)

    story_path = story_dir / f"{slug}.md"
    storyboard_path = storyboard_dir / f"{slug}.md"
    story_path.write_text(format_story_markdown(project, context), encoding="utf-8")
    storyboard_path.write_text(
        format_storyboard_markdown(project, context, scenes),
        encoding="utf-8",
    )

    scene_files: list[dict] = []
    for scene in scenes:
        order = int(scene["order"])
        png_name = scene["image_file"]
        png_path = scene_dir / png_name
        entry: dict = {
            "order": order,
            "title": scene.get("title", ""),
            "scene_type": scene.get("scene_type", ""),
            "cut": scene.get("cut_description", ""),
            "seedance_prompt": scene.get("seedance_prompt", ""),
            "image": f"scene/{png_name}",
            "storyboard_ref": f"storyboard/{slug}.md#씬-{order}",
        }
        if png_path.is_file():
            entry["image_ready"] = True
        scene_files.append(entry)

    thumb_files: list[dict] = []
    thumb_dir = root / "thumbnail"
    thumb_dir.mkdir(exist_ok=True)
    for idx, thumb in enumerate(thumbnails, start=1):
        name = f"{slug}_thumb_{chr(64 + idx)}.md"
        path = thumb_dir / name
        path.write_text(
            f"# Thumbnail {chr(64 + idx)} — {project.keyword}\n\n"
            f"| 항목 | 내용 |\n|------|------|\n"
            f"| Concept | {thumb.get('concept', '')} |\n"
            f"| Text | {thumb.get('text', '')} |\n\n"
            f"## Prompt\n\n```text\n{thumb.get('prompt', '')}\n```\n",
            encoding="utf-8",
        )
        thumb_files.append({"file": f"thumbnail/{name}", "concept": thumb.get("concept", "")})

    manifest = {
        "project_id": project.id,
        "keyword": project.keyword,
        "channel": context.channel.name,
        "status": project.status.value if hasattr(project.status, "value") else project.status,
        "paths": {
            "root": str(root),
            "story": f"story/{slug}.md",
            "storyboard": f"storyboard/{slug}.md",
            "scene_dir": "scene/",
        },
        "scenes": scene_files,
        "thumbnails": thumb_files,
    }
    manifest_path = root / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    meta_dir = root / "meta"
    meta_dir.mkdir(exist_ok=True)
    titles = {
        "candidates": [
            f"{project.keyword} — 그가 남긴 이야기",
            f"{project.keyword} MV",
            f"스튜디오 도은 | {project.keyword}",
        ]
    }
    (meta_dir / f"{slug}_titles.json").write_text(
        json.dumps(titles, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return root, manifest


def scene_png_path(base_dir: Path, config: dict, project: YouTubeProject, scene: dict) -> Path:
    _, _, _, scene_dir = _storage_dirs(config, base_dir)
    return scene_dir / scene_image_name(project, scene)
