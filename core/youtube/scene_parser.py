from __future__ import annotations

import re

from core.youtube.project_fs import slugify


_SCENE_HEADER = re.compile(
    r"####\s*씬\s*(\d+)\.\s*(.+?)\s*`?\[([^\]`]+)\]`?",
    re.MULTILINE,
)


def _extract_section(block: str, label: str) -> str:
    pattern = rf"\*\*▸\s*{re.escape(label)}\s*\*\*\s*\n(.*?)(?=\n\*\*▸|\Z)"
    match = re.search(pattern, block, re.DOTALL | re.IGNORECASE)
    return match.group(1).strip() if match else ""


def parse_synopsis_sections(text: str) -> tuple[str, str]:
    """STEP 1 요약 → synopsis, 나머지(STEP 2·3) → conti."""
    if "STEP 1" in text:
        parts = re.split(r"###\s*STEP\s*2", text, maxsplit=1, flags=re.IGNORECASE)
        step1 = parts[0]
        conti = ("### STEP 2" + parts[1]) if len(parts) > 1 else ""
        synopsis = re.sub(
            r"^.*?###\s*STEP\s*1[^\n]*\n",
            "",
            step1,
            count=1,
            flags=re.DOTALL | re.IGNORECASE,
        ).strip()
        return synopsis, conti.strip() or text

    if "## Synopsis" in text:
        parts = text.split("## Conti")
        synopsis = parts[0].replace("## Synopsis", "").strip()
        conti = parts[1].strip() if len(parts) > 1 else ""
        return synopsis, conti

    return text[:800].strip(), text


def parse_mv_scenes(conti: str, character: str = "") -> list[dict]:
    """시놉시스 GPT STEP 2 출력에서 씬 목록 추출."""
    headers = list(_SCENE_HEADER.finditer(conti))
    if not headers:
        return []

    scenes: list[dict] = []
    for idx, match in enumerate(headers):
        order = int(match.group(1))
        title = match.group(2).strip()
        scene_type = match.group(3).strip()
        start = match.end()
        end = headers[idx + 1].start() if idx + 1 < len(headers) else len(conti)
        block = conti[start:end].strip()

        reference_idea = _extract_section(block, "참조 이미지 아이디어 (자연어)")
        transition = _extract_section(block, "장면 전환 방식")
        seedance = _extract_section(block, "Seedance 프롬프트")

        type_slug = "인물" if "인물" in scene_type else "인서트"
        title_slug = slugify(title).replace("-", "")[:20] or f"scene{order:02d}"
        filename = f"{order:02d}_{title_slug}-{type_slug}.md"

        scenes.append(
            {
                "order": order,
                "title": title,
                "scene_type": scene_type,
                "filename": filename,
                "cut_description": reference_idea or title,
                "reference_idea": reference_idea,
                "transition": transition,
                "seedance_prompt": seedance,
                "image_prompt": seedance,
                "raw_block": match.group(0) + "\n" + block,
            }
        )

    return scenes
