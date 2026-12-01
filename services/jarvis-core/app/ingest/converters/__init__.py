"""Local multi-format document converters with confidence scoring and review tray (SDT-JRV-006)."""
from __future__ import annotations

from .models import (
    IMAGE_MAX_DEFAULT_CONFIDENCE,
    REVIEW_THRESHOLD,
    CaptionHook,
    ConversionResult,
    OcrHook,
)
from .pipeline import SUPPORTED_EXTENSIONS, convert_batch, convert_file
from .review_tray import REVIEW_TRAY_DIR, approve_review_item, list_review_tray, stage_to_review_tray
from .scoring import score_conversion

__all__ = [
    "CaptionHook",
    "ConversionResult",
    "IMAGE_MAX_DEFAULT_CONFIDENCE",
    "OcrHook",
    "REVIEW_THRESHOLD",
    "REVIEW_TRAY_DIR",
    "SUPPORTED_EXTENSIONS",
    "approve_review_item",
    "convert_batch",
    "convert_file",
    "list_review_tray",
    "score_conversion",
    "stage_to_review_tray",
]
