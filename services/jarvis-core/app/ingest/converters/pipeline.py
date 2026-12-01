"""Governed local document conversion pipeline (SDT-JRV-006; F-03, F-40, F-41).

Pipeline order:
  1. Optional ``markitdown`` pass (F-40) when installed and enabled for rich formats.
  2. Local stdlib format converter (10+ format families, zero required third-party installs).
  3. Deterministic confidence scorer (F-03) + OCR fallback hook (F-41).
  4. Automatic staging to ``review_tray/`` when ``confidence < REVIEW_THRESHOLD`` (0.65).
"""
from __future__ import annotations

import importlib
import re
from pathlib import Path
from typing import Callable, Sequence

from .formats import (
    convert_code,
    convert_csv,
    convert_docx,
    convert_html,
    convert_image_or_media,
    convert_ipynb,
    convert_json,
    convert_markdown,
    convert_pdf,
    convert_text,
)
from .models import CaptionHook, ConversionResult, OcrHook, REVIEW_THRESHOLD
from .review_tray import REVIEW_TRAY_DIR, stage_to_review_tray
from .scoring import score_conversion

# Formats where optional markitdown (F-40) adds value over raw text reads.
_MARKITDOWN_EXTENSIONS = frozenset({".docx", ".pdf", ".html", ".htm", ".xlsx", ".pptx"})

SUPPORTED_EXTENSIONS: dict[str, str] = {
    ".md": "markdown",
    ".markdown": "markdown",
    ".txt": "text",
    ".log": "text",
    ".rst": "text",
    ".yaml": "text",
    ".yml": "text",
    ".toml": "text",
    ".html": "html",
    ".htm": "html",
    ".json": "json",
    ".jsonl": "json",
    ".csv": "csv",
    ".tsv": "csv",
    ".py": "code",
    ".ts": "code",
    ".tsx": "code",
    ".js": "code",
    ".jsx": "code",
    ".ipynb": "notebook",
    ".docx": "docx",
    ".pdf": "pdf",
    ".png": "image",
    ".jpg": "image",
    ".jpeg": "image",
    ".webp": "image",
    ".gif": "image",
    ".bmp": "image",
    ".tif": "image",
    ".tiff": "image",
    ".svg": "image",
    ".mp3": "media",
    ".wav": "media",
    ".mp4": "media",
    ".mov": "media",
}


def _try_markitdown(path: Path) -> str | None:
    """Attempt optional local markitdown conversion if the package is installed."""
    try:
        mod = importlib.import_module("markitdown")
    except ImportError:
        return None
    cls = getattr(mod, "MarkItDown", None)
    if cls is None:
        return None
    try:
        converter = cls()
        res = converter.convert(str(path))
        text = getattr(res, "text_content", None) or getattr(res, "markdown", None)
        if isinstance(text, str) and text.strip():
            return text.strip()
    except Exception:  # noqa: BLE001 - fall back to stdlib converter cleanly
        return None
    return None


def _convert_unknown(path: Path) -> ConversionResult:
    raw = path.read_bytes()
    warnings = ["unsupported_format"]
    try:
        decoded = raw.decode("utf-8")
        preview = decoded.strip()[:2000]
    except UnicodeDecodeError:
        warnings.append("decode_lossy")
        preview = ""

    title = re.sub(r"[-_]+", " ", path.stem).strip().title() or path.name
    markdown = (
        f"# {title}\n\n{preview}"
        if preview
        else f"# {title}\n\n> Review required: unsupported binary file `{path.name}` ({len(raw)} bytes)."
    )
    confidence, all_warnings = score_conversion(
        markdown, "unknown", raw_size_bytes=len(raw), warnings=warnings
    )
    return ConversionResult(
        markdown=markdown,
        confidence=confidence,
        source_type="unknown",
        warnings=all_warnings,
        title=title,
        source_name=path.name,
        converter="stdlib:unknown",
        metadata={"extension": path.suffix.lower(), "size_bytes": len(raw)},
    )


def convert_file(
    path: Path | str,
    *,
    vault_root: Path | str | None = None,
    review_threshold: float = REVIEW_THRESHOLD,
    use_markitdown: bool = True,
    ocr_hook: OcrHook | None = None,
    caption_hook: CaptionHook | None = None,
    stage_review: bool = True,
    tray_dir: str = REVIEW_TRAY_DIR,
) -> ConversionResult:
    """Convert a local file into governed Markdown with confidence scoring and review-tray routing."""
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(f"source file not found: {source.name}")

    ext = source.suffix.lower()
    source_type = SUPPORTED_EXTENSIONS.get(ext, "unknown")
    result: ConversionResult | None = None

    # Step 1: Optional markitdown pass (F-40) for rich document formats.
    if use_markitdown and ext in _MARKITDOWN_EXTENSIONS:
        md_text = _try_markitdown(source)
        if md_text:
            conf, warns = score_conversion(md_text, source_type, raw_size_bytes=source.stat().st_size)
            title = re.sub(r"[-_]+", " ", source.stem).strip().title() or source.name
            for line in md_text.splitlines():
                if line.strip().startswith("#"):
                    heading = line.strip().lstrip("#").strip()
                    if heading:
                        title = heading
                        break
            result = ConversionResult(
                markdown=md_text,
                confidence=conf,
                source_type=source_type,
                warnings=warns,
                title=title,
                source_name=source.name,
                converter="markitdown",
                metadata={"extension": ext},
            )

    # Step 2: Clean stdlib converters (always available, zero external deps).
    if result is None:
        dispatch: dict[str, Callable[[Path], ConversionResult]] = {
            "markdown": convert_markdown,
            "text": convert_text,
            "html": convert_html,
            "json": convert_json,
            "csv": convert_csv,
            "code": convert_code,
            "notebook": convert_ipynb,
            "docx": convert_docx,
        }
        if source_type == "pdf":
            result = convert_pdf(source, ocr_hook=ocr_hook)
        elif source_type in {"image", "media"}:
            result = convert_image_or_media(source, ocr_hook=ocr_hook, caption_hook=caption_hook)
        elif source_type in dispatch:
            result = dispatch[source_type](source)
        else:
            result = _convert_unknown(source)

    # Step 3: Enforce custom review threshold if caller overrode default 0.65.
    result.needs_review = result.confidence < review_threshold

    # Step 4: Auto-stage low-confidence conversions to review_tray/ when vault_root is supplied.
    if result.needs_review and stage_review and vault_root is not None:
        stage_to_review_tray(result, source, vault_root, tray_dir=tray_dir)

    return result


def convert_batch(
    paths: Sequence[Path | str],
    *,
    vault_root: Path | str | None = None,
    review_threshold: float = REVIEW_THRESHOLD,
    use_markitdown: bool = True,
    ocr_hook: OcrHook | None = None,
    caption_hook: CaptionHook | None = None,
    stage_review: bool = True,
    tray_dir: str = REVIEW_TRAY_DIR,
) -> list[ConversionResult]:
    """Convert multiple local files through the governed conversion pipeline."""
    return [
        convert_file(
            p,
            vault_root=vault_root,
            review_threshold=review_threshold,
            use_markitdown=use_markitdown,
            ocr_hook=ocr_hook,
            caption_hook=caption_hook,
            stage_review=stage_review,
            tray_dir=tray_dir,
        )
        for p in paths
    ]
