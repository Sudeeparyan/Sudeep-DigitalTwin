"""Pure deterministic confidence scoring for converted documents (SDT-JRV-006; F-03, R13)."""
from __future__ import annotations

import re

from .models import IMAGE_MAX_DEFAULT_CONFIDENCE

BASE_CONFIDENCE: dict[str, float] = {
    "markdown": 0.98,
    "text": 0.94,
    "json": 0.95,
    "csv": 0.94,
    "html": 0.90,
    "code": 0.94,
    "notebook": 0.93,
    "docx": 0.91,
    "pdf": 0.86,
    "image": 0.25,
    "media": 0.25,
    "unknown": 0.30,
}

# Penalties applied when specific extraction warnings are present.
WARNING_PENALTIES: dict[str, float] = {
    "empty_content": 0.65,
    "decode_lossy": 0.20,
    "malformed_json": 0.35,
    "malformed_csv": 0.25,
    "malformed_notebook": 0.40,
    "malformed_docx": 0.65,
    "invalid_pdf_header": 0.60,
    "no_text_layer": 0.60,
    "low_text_yield": 0.28,
    "image_ocr_required": 0.10,
    "sidecar_ocr_stub": 0.05,
    "unsupported_format": 0.55,
    "ocr_failed": 0.20,
}

_STRUCTURAL_RE = re.compile(r"(?m)^(?:#{1,6}\s+\S|[-*+]\s+\S|\|\s*\S.*\|)|```")
_WORD_RE = re.compile(r"[A-Za-z0-9]{2,}")


def _strip_frontmatter(text: str) -> str:
    if text.startswith("---\n"):
        end = text.find("\n---\n", 4)
        if end != -1:
            return text[end + 5 :]
    return text


def score_conversion(
    markdown: str,
    source_type: str,
    *,
    raw_size_bytes: int = 0,
    warnings: list[str] | tuple[str, ...] = (),
    base_override: float | None = None,
    has_ocr_text: bool = False,
) -> tuple[float, list[str]]:
    """Compute a deterministic confidence score in [0.0, 1.0] plus any quality warnings.

    Pure domain logic (R13): takes only extracted text and stats, never touches disk or network.
    """
    extra_warnings: list[str] = list(warnings)
    score = base_override if base_override is not None else BASE_CONFIDENCE.get(source_type, 0.40)

    body = _strip_frontmatter(markdown).strip()
    if not body:
        if "empty_content" not in extra_warnings:
            extra_warnings.append("empty_content")
        score = min(score, 0.15)
        return round(max(0.0, score), 4), list(dict.fromkeys(extra_warnings))

    # Measure printable ratio and replacement character noise.
    total_chars = len(body)
    printable = sum(1 for ch in body if ch.isprintable() or ch in "\n\r\t")
    replacement = body.count("\ufffd")
    printable_ratio = printable / total_chars
    replacement_ratio = replacement / total_chars

    if printable_ratio < 0.85:
        extra_warnings.append("low_printable_ratio")
        score -= (0.85 - printable_ratio) * 1.4
    if replacement_ratio > 0.02:
        extra_warnings.append("garbled_characters")
        score -= min(0.45, replacement_ratio * 3.0)

    # Check word yield (especially important for PDFs / binary containers).
    words = _WORD_RE.findall(body)
    if len(words) < 3 and source_type not in {"json", "csv"}:
        extra_warnings.append("minimal_text")
        score -= 0.25

    if source_type == "pdf" and raw_size_bytes >= 2048 and len(body) < 40 and "no_text_layer" not in extra_warnings:
        extra_warnings.append("low_text_yield")

    # Apply explicit warning penalties.
    for w in dict.fromkeys(extra_warnings):
        score -= WARNING_PENALTIES.get(w, 0.0)

    # Small structural bonus for cleanly structured Markdown (headings, tables, lists, fenced code).
    if source_type not in {"image", "media", "unknown"} and _STRUCTURAL_RE.search(body):
        score += 0.02

    # Hard caps for formats that fundamentally require human/OCR review unless sidecar succeeded.
    if source_type in {"image", "media"} and not has_ocr_text:
        score = min(score, IMAGE_MAX_DEFAULT_CONFIDENCE)
    if source_type == "pdf" and "no_text_layer" in extra_warnings and not has_ocr_text:
        score = min(score, IMAGE_MAX_DEFAULT_CONFIDENCE)
    if source_type == "unknown":
        score = min(score, 0.35)

    clamped = round(max(0.0, min(1.0, score)), 4)
    return clamped, list(dict.fromkeys(extra_warnings))
