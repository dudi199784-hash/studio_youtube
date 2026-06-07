from __future__ import annotations

from pathlib import Path


def load_prompt_file(path: Path) -> str:
    if not path.is_file():
        raise FileNotFoundError(f"프롬프트 파일 없음: {path}")
    return path.read_text(encoding="utf-8").strip()


def load_prompts_from_config(config: dict, config_dir: Path) -> dict[str, str]:
    raw = config.get("prompts") or {}
    loaded: dict[str, str] = {}
    for key, rel in raw.items():
        if not rel:
            continue
        path = Path(rel)
        if not path.is_absolute():
            path = config_dir / path
        loaded[key] = load_prompt_file(path)
    return loaded
