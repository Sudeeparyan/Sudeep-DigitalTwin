"""Ingest-time Wiki compiler generating interlinked SecondBrain wiki pages (SDT-JRV-006; F-02)."""
from __future__ import annotations

from .compiler import (
    DEFAULT_INGEST_DIR,
    DEFAULT_WIKI_DIR,
    SOURCE_LINKS_END,
    SOURCE_LINKS_START,
    WIKI_RELATED_END,
    WIKI_RELATED_START,
    WIKI_SOURCES_END,
    WIKI_SOURCES_START,
    compile_wiki,
    note_from_conversion,
    write_converted_note,
)
from .extractor import (
    extract_concepts,
    extract_excerpt,
    extract_frontmatter_tags,
    extract_headings,
    extract_wikilinks,
    normalize_concept_slug,
)
from .models import ConvertedNote, WikiCompileResult, WikiSourceRef

__all__ = [
    "ConvertedNote",
    "DEFAULT_INGEST_DIR",
    "DEFAULT_WIKI_DIR",
    "SOURCE_LINKS_END",
    "SOURCE_LINKS_START",
    "WIKI_RELATED_END",
    "WIKI_RELATED_START",
    "WIKI_SOURCES_END",
    "WIKI_SOURCES_START",
    "WikiCompileResult",
    "WikiSourceRef",
    "compile_wiki",
    "extract_concepts",
    "extract_excerpt",
    "extract_frontmatter_tags",
    "extract_headings",
    "extract_wikilinks",
    "normalize_concept_slug",
    "note_from_conversion",
    "write_converted_note",
]
