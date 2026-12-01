"""Data models for local multi-format document conversion (SDT-JRV-006; F-03, F-40, F-41)."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

REVIEW_THRESHOLD: float = 0.65
IMAGE_MAX_DEFAULT_CONFIDENCE: float = 0.35

# Optional sidecar hooks for OCR (F-41) and image captioning.
# A hook may return:
# - None (no output),
# - str (extracted text), or
# - tuple[str, float] (extracted text plus its own confidence in [0.0, 1.0]).
OcrHook = Callable[[Path], tuple[str, float] | str | None]
CaptionHook = Callable[[Path], tuple[str, float] | str | None]


@dataclass
class ConversionResult:
    """Outcome of converting a single local document to Markdown with a governance confidence score."""

    markdown: str
    confidence: float
    source_type: str
    warnings: list[str] = field(default_factory=list)
    needs_review: bool = False
    title: str = ""
    source_name: str = ""
    converter: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)
    review_path: str | None = None

    def __post_init__(self) -> None:
        self.confidence = round(max(0.0, min(1.0, float(self.confidence))), 4)
        self.warnings = list(dict.fromkeys(str(w) for w in self.warnings if str(w).strip()))
        if self.confidence < REVIEW_THRESHOLD:
            self.needs_review = True

    def to_dict(self) -> dict[str, Any]:
        """JSON-safe summary using only relative or basename references (never local OS paths)."""
        return {
            "source_type": self.source_type,
            "source_name": self.source_name,
            "title": self.title,
            "confidence": self.confidence,
            "needs_review": self.needs_review,
            "converter": self.converter,
            "warnings": list(self.warnings),
            "metadata": dict(self.metadata),
            "review_path": self.review_path,
            "markdown_chars": len(self.markdown),
        }
