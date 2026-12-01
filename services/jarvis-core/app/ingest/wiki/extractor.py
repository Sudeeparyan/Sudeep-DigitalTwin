"""Pure deterministic concept, entity, and tag extraction for wiki compilation (SDT-JRV-006; F-02, R13)."""
from __future__ import annotations

import re
from collections import Counter

_FRONTMATTER_RE = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*\r?\n", re.DOTALL)
_WIKILINK_RE = re.compile(r"\[\[([^\]|#]+)(?:\|([^\]]+))?(?:#[^\]]*)?\]\]")
_HEADING_RE = re.compile(r"^(#{1,3})\s+(.+?)\s*$")
_FENCE_RE = re.compile(r"^```")
_BACKTICK_RE = re.compile(r"`([A-Za-z][A-Za-z0-9_.-]{2,32})`")
_PROPER_PHRASE_RE = re.compile(r"\b([A-Z][a-zA-Z0-9]+(?:\s+[A-Z][a-zA-Z0-9]+){1,3})\b")
_TAG_LINE_RE = re.compile(r"(?m)^tags:\s*\[([^\]]*)\]\s*$")
_TAG_BLOCK_RE = re.compile(r"(?m)^tags:\s*\n((?:\s*-\s+\S+.*\n?)+)")

_GENERIC_HEADINGS = frozenset(
    {
        "summary",
        "overview",
        "introduction",
        "conclusion",
        "notes",
        "sources",
        "references",
        "data",
        "symbols",
        "imports",
        "metadata",
        "caption",
        "output",
        "wiki links",
        "related concepts",
        "ocr transcript",
        "table of contents",
    }
)

_STOP_SLUGS = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "from",
        "this",
        "that",
        "into",
        "about",
        "none",
        "true",
        "false",
        "null",
        "todo",
        "note",
        "file",
        "wiki",
        "capture",
        "review",
        "active",
        "resource",
        "draft",
        "untitled",
        "return",
        "import",
        "export",
        "class",
        "function",
        "const",
        "type",
        "def",
        "async",
        "await",
        "self",
        "str",
        "int",
        "float",
        "bool",
        "list",
        "dict",
        "path",
        "json",
        "text",
        "markdown",
        "html",
        "csv",
        "code",
        "notebook",
        "docx",
        "pdf",
        "image",
        "media",
        "unknown",
        "data",
        "value",
        "values",
        "result",
        "results",
        "index",
        "source",
        "sources",
        "summary",
    }
)


def normalize_concept_slug(text: str, limit: int = 48) -> str:
    """Normalize a concept title or tag into a SecondBrain-compatible lowercase hyphen slug."""
    words = re.findall(r"[a-z0-9]+", text.lower())
    slug = ""
    for w in words:
        nxt = f"{slug}-{w}" if slug else w
        if len(nxt) > limit:
            break
        slug = nxt
    return slug


def _display_title(raw: str) -> str:
    cleaned = re.sub(r"[*_`]+", "", raw).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned:
        return ""
    # Preserve intentional acronyms / PascalCase while nicely titling hyphenated tags.
    if "-" in cleaned and cleaned.islower():
        return " ".join(part.upper() if len(part) <= 3 and part in {"rag", "ai", "ml", "ocr", "pdf", "csv", "sql", "api", "mcp", "vrm", "hud", "llm", "cli", "fts", "pbr"} else part.capitalize() for part in cleaned.split("-"))
    if cleaned.islower() and len(cleaned) <= 4 and cleaned in {"rag", "ai", "ml", "ocr", "pdf", "csv", "sql", "api", "mcp", "vrm", "hud", "llm", "cli", "fts", "pbr"}:
        return cleaned.upper()
    if cleaned.islower():
        return cleaned.title()
    return cleaned


def strip_frontmatter(markdown: str) -> str:
    return _FRONTMATTER_RE.sub("", markdown, count=1)


def extract_frontmatter_tags(markdown: str) -> list[str]:
    """Parse ``tags: [a, b]`` or YAML bullet lists from frontmatter without external deps."""
    m = _FRONTMATTER_RE.match(markdown)
    if not m:
        return []
    fm = m.group(1)
    tags: list[str] = []
    inline = _TAG_LINE_RE.search(fm)
    if inline:
        for part in inline.group(1).split(","):
            t = part.strip().strip("'\"")
            if t:
                tags.append(t)
    block = _TAG_BLOCK_RE.search(fm)
    if block:
        for line in block.group(1).splitlines():
            t = line.strip().lstrip("-").strip().strip("'\"")
            if t:
                tags.append(t)
    return list(dict.fromkeys(tags))


def extract_wikilinks(markdown: str) -> list[tuple[str, str]]:
    """Return ``(slug, label)`` pairs for explicit ``[[wiki-links]]`` in the note."""
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for target, alias in _WIKILINK_RE.findall(markdown):
        slug = normalize_concept_slug(target)
        if not slug or slug in seen or slug in _STOP_SLUGS:
            continue
        seen.add(slug)
        label = _display_title(alias or target)
        out.append((slug, label or slug))
    return out


def _prose_lines(markdown: str) -> list[str]:
    body = strip_frontmatter(markdown)
    lines: list[str] = []
    in_fence = False
    for line in body.splitlines():
        if _FENCE_RE.match(line.strip()):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if line.strip().startswith("<!-- sdt-wiki:"):
            continue
        lines.append(line)
    return lines


def extract_headings(markdown: str) -> list[str]:
    """Return non-generic H1-H3 headings outside fenced code blocks."""
    headings: list[str] = []
    for line in _prose_lines(markdown):
        m = _HEADING_RE.match(line.strip())
        if not m:
            continue
        text = re.sub(r"[*_`]+", "", m.group(2)).strip()
        low = text.lower()
        if not text or low in _GENERIC_HEADINGS or low.startswith("source ("):
            continue
        headings.append(text)
    return headings


def extract_concepts(
    markdown: str,
    *,
    explicit_tags: tuple[str, ...] | list[str] = (),
    explicit_concepts: tuple[str, ...] | list[str] = (),
    source_slug: str = "",
    max_concepts: int = 8,
) -> list[tuple[str, str]]:
    """Extract ranked unique ``(slug, title)`` concepts from a converted note.

    Combines explicit concepts, frontmatter & passed tags, existing ``[[wiki-links]]``,
    meaningful headings, multi-word capitalized entities, and technical inline code terms.
    """
    ordered: dict[str, str] = {}
    self_slug = normalize_concept_slug(source_slug) if source_slug else ""

    def _add(raw_label: str, *, allow_self: bool = False) -> None:
        if len(ordered) >= max_concepts:
            return
        slug = normalize_concept_slug(raw_label)
        if not slug or len(slug) < 2 or slug in _STOP_SLUGS:
            return
        if not allow_self and self_slug and slug == self_slug:
            return
        if slug not in ordered:
            ordered[slug] = _display_title(raw_label) or slug

    # 1. Explicit concepts supplied by caller.
    for c in explicit_concepts:
        _add(c, allow_self=True)

    # 2. Tags (caller + YAML frontmatter).
    for tag in list(explicit_tags) + extract_frontmatter_tags(markdown):
        _add(tag)

    # 3. Existing explicit [[wiki-links]] (ignoring managed wiki-links block).
    body_before_managed = markdown.split("<!-- sdt-wiki:links:start -->", 1)[0]
    for slug, label in extract_wikilinks(body_before_managed):
        if len(ordered) >= max_concepts:
            break
        if slug != self_slug and slug not in ordered and slug not in _STOP_SLUGS:
            ordered[slug] = label

    # 4. Meaningful headings.
    for heading in extract_headings(body_before_managed):
        if len(heading.split()) <= 6:
            _add(heading)

    # 5. Multi-word Proper Noun / Technical Entity phrases & technical backtick terms.
    prose_text = "\n".join(_prose_lines(body_before_managed))
    entity_counts: Counter[str] = Counter()
    entity_labels: dict[str, str] = {}

    for phrase in _PROPER_PHRASE_RE.findall(prose_text):
        slug = normalize_concept_slug(phrase)
        if slug and slug not in _STOP_SLUGS and slug != self_slug and phrase.lower() not in _GENERIC_HEADINGS:
            entity_counts[slug] += 2
            entity_labels.setdefault(slug, phrase.strip())

    for term in _BACKTICK_RE.findall(prose_text):
        # Skip filenames with extensions or pure lowercase noise.
        if "." in term or term.startswith(("http", "0x")):
            continue
        if any(ch.isupper() for ch in term) or "_" in term or "-" in term:
            slug = normalize_concept_slug(term)
            if slug and len(slug) >= 3 and slug not in _STOP_SLUGS and slug != self_slug:
                entity_counts[slug] += 1
                entity_labels.setdefault(slug, term)

    for slug, _count in entity_counts.most_common():
        if len(ordered) >= max_concepts:
            break
        if slug not in ordered:
            ordered[slug] = entity_labels[slug]

    return list(ordered.items())


def extract_excerpt(markdown: str, concept_title: str, *, max_len: int = 180) -> str:
    """Return a clean single-line excerpt describing how ``markdown`` relates to ``concept_title``."""
    body_before_managed = markdown.split("<!-- sdt-wiki:links:start -->", 1)[0]
    lines = _prose_lines(body_before_managed)
    needle = concept_title.lower().strip()
    fallback = ""

    for raw in lines:
        s = raw.strip()
        if not s or s.startswith("#") or s.startswith("|") or s.startswith("<!--"):
            continue
        cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
        cleaned = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", cleaned)
        cleaned = re.sub(r"\[\[([^\]]+)\]\]", r"\1", cleaned)
        cleaned = re.sub(r"^[>*\-+]+\s+", "", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        if len(cleaned) < 12:
            continue
        if not fallback:
            fallback = cleaned
        if needle and needle in cleaned.lower():
            return (cleaned[: max_len - 1].rstrip() + "...") if len(cleaned) > max_len else cleaned

    chosen = fallback or concept_title
    return (chosen[: max_len - 1].rstrip() + "...") if len(chosen) > max_len else chosen
