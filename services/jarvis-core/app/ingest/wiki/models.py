"""Data models for the ingest-time Wiki compiler (SDT-JRV-006; F-02)."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ConvertedNote:
    """Normalized representation of a converted or vault note entering wiki compilation."""

    slug: str
    title: str
    markdown: str
    source_rel: str = ""
    source_type: str = "markdown"
    confidence: float = 1.0
    tags: tuple[str, ...] = ()
    concepts: tuple[str, ...] = ()
    needs_review: bool = False


@dataclass(frozen=True)
class WikiSourceRef:
    """Single source citation linked from a compiled wiki page back to its origin note."""

    source_slug: str
    source_title: str
    source_rel: str
    source_type: str
    confidence: float
    excerpt: str


@dataclass
class WikiCompileResult:
    """Summary of an ingest-time wiki compilation pass."""

    out_dir: str
    pages_written: list[str] = field(default_factory=list)
    pages_created: list[str] = field(default_factory=list)
    pages_updated: list[str] = field(default_factory=list)
    concepts: dict[str, list[str]] = field(default_factory=dict)
    backlinks: dict[str, list[str]] = field(default_factory=dict)
    source_notes_updated: list[str] = field(default_factory=list)
    skipped_unreviewed: list[str] = field(default_factory=list)
