from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ImageGenResult:
    ok: bool
    path: Path | None = None
    error: str = ""
    bytes_written: int = 0


def _is_enabled(config: dict | None) -> bool:
    env = os.getenv("IMAGE_GENERATION", "").lower()
    if env in ("0", "false", "no"):
        return False
    if env in ("1", "true", "yes"):
        return True
    if config:
        images = config.get("images") or {}
        if "enabled" in images:
            return bool(images["enabled"])
    return False


def _model_and_size(config: dict | None) -> tuple[str, str]:
    images = (config or {}).get("images") or {}
    models = (config or {}).get("models") or {}
    model = (
        os.getenv("IMAGE_MODEL")
        or images.get("model")
        or models.get("image")
        or "gpt-image-1"
    )
    size = os.getenv("IMAGE_SIZE") or images.get("size") or "1536x1024"
    return model, size


def generate_reference_image(
    prompt: str,
    output_path: Path,
    config: dict | None = None,
) -> ImageGenResult:
    """Seedance 프롬프트 → OpenAI Images API → PNG 저장."""
    if not prompt.strip():
        return ImageGenResult(False, error="Seedance 프롬프트가 비어 있습니다.")

    if not os.getenv("OPENAI_API_KEY"):
        return ImageGenResult(False, error="OPENAI_API_KEY가 없습니다.")

    if not _is_enabled(config):
        return ImageGenResult(
            False,
            error="이미지 생성 꺼짐 — youtube.yaml images.enabled: true 또는 .env IMAGE_GENERATION=true",
        )

    model, size = _model_and_size(config)

    try:
        from openai import OpenAI

        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        output_path.parent.mkdir(parents=True, exist_ok=True)

        response = client.images.generate(
            model=model,
            prompt=prompt[:4000],
            size=size,
            n=1,
        )
        item = response.data[0]
        if getattr(item, "b64_json", None):
            import base64

            data = base64.b64decode(item.b64_json)
            output_path.write_bytes(data)
            return ImageGenResult(True, path=output_path, bytes_written=len(data))

        if getattr(item, "url", None):
            import urllib.request

            urllib.request.urlretrieve(item.url, output_path)
            nbytes = output_path.stat().st_size
            return ImageGenResult(True, path=output_path, bytes_written=nbytes)
    except Exception as exc:
        return ImageGenResult(False, error=f"{type(exc).__name__}: {exc}")

    return ImageGenResult(False, error="API 응답에 이미지 데이터가 없습니다.")
