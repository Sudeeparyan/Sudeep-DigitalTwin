"""Ingest-time Wiki compiler with idempotent bidirectional ``[[wiki-links]]`` (SDT-JRV-006; F-02).

Extracts concepts, entities, and tags from converted notes and writes or updates
structured SecondBrain-compatible Wiki pages under ``03-resources/wiki/<slug>.md``
(or a custom output directory). Managed HTML comment markers guarantee that repeat
runs update sections cleanly in place without creating duplicate blocks, while
preserving any human-authored notes outside the managed sections.
"""
from __future__ import annotations

import os
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from ...memory.notes import VaultNote, read_note
from ...memory.vault import clean_title, slugify
from ..converters.models import ConversionResult
from .extractor import (
    extract_concepts,
    extract_excerpt,
    extract_frontmatter_tags,
    normalize_concept_slug,
)
from .models import ConvertedNote, WikiCompileResult, WikiSourceRef

DEFAULT_WIKI_DIR = "03-resources/wiki"
DEFAULT_INGEST_DIR = "03-resources/ingested"

WIKI_SOURCES_START = "<!-- sdt-wiki:sources:start -->"
WIKI_SOURCES_END = "<!-- sdt-wiki:sources:end -->"
WIKI_RELATED_START = "<!-- sdt-wiki:related:start -->"
WIKI_RELATED_END = "<!-- sdt-wiki:related:end -->"
SOURCE_LINKS_START = "<!-- sdt-wiki:links:start -->"
SOURCE_LINKS_END = "<!-- sdt-wiki:links:end -->"

_FRONTMATTER_RE = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*\r?\n", re.DOTALL)
_SOURCE_LINE_RE = re.compile(r"^\s*-\s+\[\[([^\]|]+)(?:\|[^\]]+)?\]\]")
_RELATED_LINE_RE = re.compile(r"^\s*-\s+\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".{path.name}.tmp"
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def _normalize_tag(tag: str) -> str:
    return re.sub(r"[^a-z0-9_-]+", "-", tag.lower()).strip("-_")[:32]


def note_from_conversion(
    result: ConversionResult,
    *,
    source_rel: str = "",
    slug: str = "",
    title: str = "",
    tags: Sequence[str] = (),
    concepts: Sequence[str] = (),
) -> ConvertedNote:
    """Build a :class:`ConvertedNote` from a :class:`ConversionResult`."""
    chosen_title = clean_title(title or result.title or Path(result.source_name or "note").stem)
    chosen_slug = (
        slugify(slug)
        if slug
        else (Path(source_rel).stem if source_rel else slugify(Path(result.source_name or chosen_title).stem))
    )
    fm_tags = extract_frontmatter_tags(result.markdown)
    merged_tags = tuple(dict.fromkeys(_normalize_tag(t) for t in (*tags, *fm_tags) if _normalize_tag(t)))
    return ConvertedNote(
        slug=chosen_slug,
        title=chosen_title,
        markdown=result.markdown,
        source_rel=source_rel.replace("\\", "/"),
        source_type=result.source_type,
        confidence=result.confidence,
        tags=merged_tags,
        concepts=tuple(concepts),
        needs_review=result.needs_review,
    )


def write_converted_note(
    vault_root: Path | str,
    result: ConversionResult,
    *,
    dest_folder: str = DEFAULT_INGEST_DIR,
    tags: Sequence[str] = (),
    concepts: Sequence[str] = (),
    now: datetime | None = None,
) -> ConvertedNote:
    """Persist a converted document into the vault as a SecondBrain note and return a ``ConvertedNote``."""
    root = Path(vault_root)
    ts = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%d")
    title = clean_title(result.title or Path(result.source_name or "ingested").stem)
    stem = slugify(Path(result.source_name or title).stem)
    rel_dir = dest_folder.strip("/").replace("\\", "/")
    target = root / rel_dir / f"{stem}.md"

    fm_tags = extract_frontmatter_tags(result.markdown)
    merged_tags = list(dict.fromkeys(_normalize_tag(t) for t in (*tags, *fm_tags, result.source_type) if _normalize_tag(t)))
    body = _FRONTMATTER_RE.sub("", result.markdown, count=1).strip()

    content = "\n".join(
        [
            "---",
            f"title: {title}",
            "type: resource",
            "status: active",
            f"tags: [{', '.join(merged_tags)}]",
            f"source_name: {clean_title(result.source_name or target.name, 120)}",
            f"source_type: {result.source_type}",
            f"confidence: {result.confidence:.4f}",
            f"created: {ts}",
            f"updated: {ts}",
            "---",
            "",
            body or f"# {title}",
            "",
        ]
    )
    _atomic_write(target, content)
    source_rel = target.relative_to(root).as_posix()
    return ConvertedNote(
        slug=stem,
        title=title,
        markdown=content,
        source_rel=source_rel,
        source_type=result.source_type,
        confidence=result.confidence,
        tags=tuple(merged_tags),
        concepts=tuple(concepts),
        needs_review=result.needs_review,
    )


def _coerce_note(vault_root: Path, item: Any) -> ConvertedNote:
    if isinstance(item, ConvertedNote):
        return item
    if isinstance(item, VaultNote):
        return ConvertedNote(
            slug=item.slug,
            title=item.title,
            markdown=item.body,
            source_rel=item.rel,
            source_type=item.type,
            confidence=1.0,
            tags=item.tags,
            needs_review=False,
        )
    if isinstance(item, ConversionResult):
        return note_from_conversion(item)
    if isinstance(item, Path):
        resolved = item if item.is_absolute() else (vault_root / item)
        vn = read_note(vault_root, resolved)
        return _coerce_note(vault_root, vn)
    if isinstance(item, dict):
        title = clean_title(str(item.get("title") or item.get("slug") or "note"))
        slug = str(item.get("slug") or slugify(title))
        return ConvertedNote(
            slug=slug,
            title=title,
            markdown=str(item.get("markdown") or item.get("body") or ""),
            source_rel=str(item.get("source_rel") or item.get("rel") or "").replace("\\", "/"),
            source_type=str(item.get("source_type") or "markdown"),
            confidence=float(item.get("confidence", 1.0)),
            tags=tuple(str(t) for t in item.get("tags", ())),
            concepts=tuple(str(c) for c in item.get("concepts", ())),
            needs_review=bool(item.get("needs_review", False)),
        )
    raise TypeError(f"unsupported note object for compile_wiki: {type(item).__name__}")


def _extract_managed_block(text: str, start_marker: str, end_marker: str) -> str:
    s = text.find(start_marker)
    e = text.find(end_marker)
    if s == -1 or e == -1 or e < s:
        return ""
    return text[s + len(start_marker) : e].strip()


def _replace_managed_block(text: str, start_marker: str, end_marker: str, inner: str) -> tuple[str, bool]:
    replacement = f"{start_marker}\n{inner}\n{end_marker}"
    s = text.find(start_marker)
    e = text.find(end_marker)
    if s != -1 and e != -1 and e >= s:
        return text[:s] + replacement + text[e + len(end_marker) :], True
    return text, False


def _parse_existing_sources(existing_text: str) -> dict[str, str]:
    """Read existing managed source bullets keyed by normalized source slug."""
    block = _extract_managed_block(existing_text, WIKI_SOURCES_START, WIKI_SOURCES_END)
    entries: dict[str, str] = {}
    for line in block.splitlines():
        m = _SOURCE_LINE_RE.match(line)
        if m:
            key = normalize_concept_slug(m.group(1))
            if key:
                entries[key] = line.strip()
    return entries


def _parse_existing_related(existing_text: str) -> dict[str, str]:
    block = _extract_managed_block(existing_text, WIKI_RELATED_START, WIKI_RELATED_END)
    entries: dict[str, str] = {}
    for line in block.splitlines():
        m = _RELATED_LINE_RE.match(line)
        if m:
            slug = normalize_concept_slug(m.group(1))
            label = (m.group(2) or m.group(1)).strip()
            if slug:
                entries[slug] = label
    return entries


def _format_source_bullet(ref: WikiSourceRef) -> str:
    rel_part = f" (`{ref.source_rel}`)" if ref.source_rel else ""
    return (
        f"- [[{ref.source_slug}|{ref.source_title}]]{rel_part} "
        f"— *{ref.source_type}*, confidence `{ref.confidence:.2f}`: {ref.excerpt}"
    )


def _update_wiki_frontmatter(existing_text: str, title: str, tags: list[str], date_str: str, sources_count: int) -> str:
    m = _FRONTMATTER_RE.match(existing_text)
    if not m:
        return existing_text
    fm = m.group(1)
    created_match = re.search(r"(?m)^created:\s*(\S+)", fm)
    created = created_match.group(1) if created_match else date_str

    existing_tags = extract_frontmatter_tags(existing_text)
    merged_tags = list(dict.fromkeys(_normalize_tag(t) for t in ("wiki", *existing_tags, *tags) if _normalize_tag(t)))

    new_fm = "\n".join(
        [
            "---",
            f"title: {clean_title(title)}",
            "type: wiki",
            "status: active",
            f"tags: [{', '.join(merged_tags)}]",
            f"created: {created}",
            f"updated: {date_str}",
            f"sources_count: {sources_count}",
            "---",
            "",
        ]
    )
    return new_fm + existing_text[m.end() :]


def _render_new_wiki_page(
    title: str,
    tags: list[str],
    date_str: str,
    source_lines: list[str],
    related_lines: list[str],
    summary_excerpt: str,
) -> str:
    merged_tags = list(dict.fromkeys(_normalize_tag(t) for t in ("wiki", *tags) if _normalize_tag(t)))
    sources_inner = "\n".join(source_lines) if source_lines else "_No linked sources yet._"
    related_inner = "\n".join(related_lines) if related_lines else "_No related concepts yet._"
    return "\n".join(
        [
            "---",
            f"title: {clean_title(title)}",
            "type: wiki",
            "status: active",
            f"tags: [{', '.join(merged_tags)}]",
            f"created: {date_str}",
            f"updated: {date_str}",
            f"sources_count: {len(source_lines)}",
            "---",
            "",
            f"# {clean_title(title)}",
            "",
            "## Summary",
            "",
            summary_excerpt or f"Compiled knowledge page for **{clean_title(title)}**.",
            "",
            "## Sources",
            "",
            WIKI_SOURCES_START,
            sources_inner,
            WIKI_SOURCES_END,
            "",
            "## Related Concepts",
            "",
            WIKI_RELATED_START,
            related_inner,
            WIKI_RELATED_END,
            "",
        ]
    )


def _update_source_backlinks(
    vault_root: Path,
    source_rel: str,
    concept_pairs: list[tuple[str, str]],
) -> bool:
    """Insert or update a managed ``## Wiki Links`` section on a source note (idempotent)."""
    if not source_rel or not concept_pairs:
        return False
    source_path = vault_root / source_rel
    if not source_path.is_file():
        return False

    original = source_path.read_text(encoding="utf-8")

    # Merge any existing managed wiki links with the newly compiled ones.
    existing_block = _extract_managed_block(original, SOURCE_LINKS_START, SOURCE_LINKS_END)
    merged: dict[str, str] = {}
    for line in existing_block.splitlines():
        m = _RELATED_LINE_RE.match(line)
        if m:
            s = normalize_concept_slug(m.group(1))
            if s:
                merged[s] = (m.group(2) or m.group(1)).strip()
    for slug, title in concept_pairs:
        merged[slug] = title

    lines = [f"- [[{slug}|{merged[slug]}]]" for slug in sorted(merged)]
    inner = "\n".join(lines)

    updated, replaced = _replace_managed_block(original, SOURCE_LINKS_START, SOURCE_LINKS_END, inner)
    if not replaced:
        sep = "\n\n" if not original.endswith("\n\n") else ""
        if not original.endswith("\n"):
            sep = "\n\n"
        elif original.endswith("\n") and not original.endswith("\n\n"):
            sep = "\n"
        updated = (
            original
            + sep
            + "## Wiki Links\n\n"
            + f"{SOURCE_LINKS_START}\n{inner}\n{SOURCE_LINKS_END}\n"
        )

    if updated == original:
        return False
    _atomic_write(source_path, updated)
    return True


def compile_wiki(
    vault_root: Path | str,
    converted_notes: Sequence[ConvertedNote | VaultNote | ConversionResult | Path | dict[str, Any]],
    *,
    out_dir: str | Path = DEFAULT_WIKI_DIR,
    update_sources: bool = True,
    include_unreviewed: bool = False,
    max_concepts_per_note: int = 8,
    now: datetime | None = None,
) -> WikiCompileResult:
    """Compile converted notes into interlinked Wiki pages under ``03-resources/wiki/<slug>.md``.

    - Extracts key concepts, entities, and tags from each accepted note.
    - Writes or updates one structured Wiki page per concept with ``[[source-slug|Title]]``
      backlinks and cross-links to co-occurring concepts.
    - Updates source notes on disk with a managed ``## Wiki Links`` section for bidirectional
      navigation without duplicating blocks on repeat runs.
    - Skips ``needs_review=True`` notes by default so low-confidence items wait in ``review_tray/``.
    """
    root = Path(vault_root)
    out_path = Path(out_dir) if Path(out_dir).is_absolute() else (root / out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    try:
        out_dir_rel = out_path.relative_to(root).as_posix()
    except ValueError:
        out_dir_rel = out_path.name

    date_str = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%d")
    report = WikiCompileResult(out_dir=out_dir_rel)

    notes: list[ConvertedNote] = []
    for raw_item in converted_notes:
        note = _coerce_note(root, raw_item)
        if note.needs_review and not include_unreviewed:
            report.skipped_unreviewed.append(note.slug)
            continue
        notes.append(note)

    # concept_slug -> display title, refs, tags, related concepts
    concept_titles: dict[str, str] = {}
    concept_refs: dict[str, dict[str, WikiSourceRef]] = defaultdict(dict)
    concept_tags: dict[str, set[str]] = defaultdict(set)
    concept_related: dict[str, dict[str, str]] = defaultdict(dict)
    note_concepts: dict[str, list[tuple[str, str]]] = {}

    for note in notes:
        extracted = extract_concepts(
            note.markdown,
            explicit_tags=note.tags,
            explicit_concepts=note.concepts,
            source_slug=note.slug,
            max_concepts=max_concepts_per_note,
        )
        if not extracted:
            # Ensure every ingested note contributes at least one concept anchored on its title.
            fallback_slug = normalize_concept_slug(note.title or note.slug)
            if fallback_slug:
                extracted = [(fallback_slug, note.title or note.slug)]

        note_concepts[note.slug] = extracted
        report.backlinks[note.slug] = [c_slug for c_slug, _ in extracted]

        for c_slug, c_title in extracted:
            concept_titles.setdefault(c_slug, c_title)
            excerpt = extract_excerpt(note.markdown, c_title)
            concept_refs[c_slug][note.slug] = WikiSourceRef(
                source_slug=note.slug,
                source_title=note.title,
                source_rel=note.source_rel,
                source_type=note.source_type,
                confidence=note.confidence,
                excerpt=excerpt,
            )
            for t in note.tags:
                nt = _normalize_tag(t)
                if nt:
                    concept_tags[c_slug].add(nt)
            for other_slug, other_title in extracted:
                if other_slug != c_slug:
                    concept_related[c_slug][other_slug] = other_title

    # Write or idempotently update each compiled wiki page.
    for c_slug in sorted(concept_refs):
        c_title = concept_titles[c_slug]
        page_path = out_path / f"{c_slug}.md"
        existed = page_path.is_file()
        existing_text = page_path.read_text(encoding="utf-8") if existed else ""

        merged_sources = _parse_existing_sources(existing_text) if existed else {}
        for s_slug, ref in concept_refs[c_slug].items():
            merged_sources[normalize_concept_slug(s_slug)] = _format_source_bullet(ref)

        merged_related = _parse_existing_related(existing_text) if existed else {}
        for r_slug, r_title in concept_related[c_slug].items():
            if r_slug != c_slug:
                merged_related[r_slug] = r_title

        source_lines = [merged_sources[k] for k in sorted(merged_sources)]
        related_lines = [f"- [[{k}|{merged_related[k]}]]" for k in sorted(merged_related)]
        tag_list = sorted(concept_tags[c_slug])
        report.concepts[c_slug] = sorted(merged_sources.keys())

        if existed:
            updated_text = _update_wiki_frontmatter(existing_text, c_title, tag_list, date_str, len(source_lines))
            sources_inner = "\n".join(source_lines) if source_lines else "_No linked sources yet._"
            related_inner = "\n".join(related_lines) if related_lines else "_No related concepts yet._"

            updated_text, replaced_sources = _replace_managed_block(
                updated_text, WIKI_SOURCES_START, WIKI_SOURCES_END, sources_inner
            )
            if not replaced_sources:
                updated_text = (
                    updated_text.rstrip()
                    + f"\n\n## Sources\n\n{WIKI_SOURCES_START}\n{sources_inner}\n{WIKI_SOURCES_END}\n"
                )
            updated_text, replaced_related = _replace_managed_block(
                updated_text, WIKI_RELATED_START, WIKI_RELATED_END, related_inner
            )
            if not replaced_related:
                updated_text = (
                    updated_text.rstrip()
                    + f"\n\n## Related Concepts\n\n{WIKI_RELATED_START}\n{related_inner}\n{WIKI_RELATED_END}\n"
                )
            if updated_text != existing_text:
                _atomic_write(page_path, updated_text)
                rel = page_path.relative_to(root).as_posix() if root in page_path.parents else page_path.name
                report.pages_updated.append(rel)
                report.pages_written.append(rel)
        else:
            first_ref = next(iter(concept_refs[c_slug].values()))
            new_text = _render_new_wiki_page(
                title=c_title,
                tags=tag_list,
                date_str=date_str,
                source_lines=source_lines,
                related_lines=related_lines,
                summary_excerpt=first_ref.excerpt,
            )
            _atomic_write(page_path, new_text)
            rel = page_path.relative_to(root).as_posix() if root in page_path.parents else page_path.name
            report.pages_created.append(rel)
            report.pages_written.append(rel)

    # Bidirectional step: write managed [[wiki-links]] back into source notes on disk.
    if update_sources:
        for note in notes:
            if not note.source_rel:
                continue
            # Never append backlinks to notes already living inside the wiki output directory.
            if note.source_rel.startswith(f"{out_dir_rel}/"):
                continue
            pairs = note_concepts.get(note.slug, [])
            if _update_source_backlinks(root, note.source_rel, pairs):
                report.source_notes_updated.append(note.source_rel)

    return report
