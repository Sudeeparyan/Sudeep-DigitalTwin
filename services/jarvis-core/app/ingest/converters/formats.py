"""Stdlib multi-format document converters (SDT-JRV-006; F-03, F-40, F-41).

Covers 10 format families locally with zero external dependencies:
Markdown, plain text, HTML, JSON/JSONL, CSV/TSV, source code (.py/.ts/.js),
Jupyter notebooks (.ipynb), Word documents (.docx), PDFs (.pdf with stream/text
extraction and scanned-PDF fallback), and image/media sidecar OCR/caption hooks.
"""
from __future__ import annotations

import ast
import csv
import html
import io
import json
import re
import struct
import xml.etree.ElementTree as ET
import zipfile
import zlib
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from .models import CaptionHook, ConversionResult, OcrHook
from .scoring import score_conversion

_CODE_LANG: dict[str, str] = {
    ".py": "python",
    ".ts": "typescript",
    ".tsx": "tsx",
    ".js": "javascript",
    ".jsx": "jsx",
}

_TS_SYMBOL_RE = re.compile(
    r"(?m)^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?(function|class|interface|type|const|enum)\s+([A-Za-z_][A-Za-z0-9_]*)"
)
_TS_IMPORT_RE = re.compile(r"""(?m)^\s*import\s+.*?\s+from\s+['"]([^'"]+)['"]""")
_TS_DOCBLOCK_RE = re.compile(r"\A\s*/\*\*(.*?)\*/", re.DOTALL)

_W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_DC_NS = "http://purl.org/dc/elements/1.1/"

_STREAM_RE = re.compile(rb"stream\r?\n(.*?)\r?\nendstream", re.DOTALL)
_BT_ET_RE = re.compile(rb"BT\b(.*?)\bET", re.DOTALL)
_PDF_TITLE_RE = re.compile(rb"/Title\s*\(([^)]{1,200})\)")


def _read_text(path: Path) -> tuple[str, list[str]]:
    raw = path.read_bytes()
    warnings: list[str] = []
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        warnings.append("decode_lossy")
        text = raw.decode("utf-8", errors="replace")
    return text.replace("\r\n", "\n").replace("\r", "\n"), warnings


def _title_from_stem(path: Path) -> str:
    return re.sub(r"[-_]+", " ", path.stem).strip().title() or path.name


def _first_heading(markdown: str) -> str:
    for line in markdown.splitlines():
        s = line.strip()
        if s.startswith("#"):
            text = s.lstrip("#").strip()
            if text:
                return text
    return ""


def _invoke_hook(hook: OcrHook | CaptionHook | None, path: Path) -> tuple[str, float | None, str | None]:
    """Call an optional OCR/caption hook safely, returning (text, reported_confidence, error_warning)."""
    if hook is None:
        return "", None, None
    try:
        out = hook(path)
    except Exception:  # noqa: BLE001 - sidecar hooks must never crash local ingestion
        return "", None, "ocr_failed"
    if out is None:
        return "", None, None
    if isinstance(out, tuple) and len(out) == 2:
        text, conf = out
        return str(text or "").strip(), float(conf), None
    return str(out).strip(), None, None


# ---------------------------------------------------------------------------
# 1. Markdown & 2. Plain Text
# ---------------------------------------------------------------------------
def convert_markdown(path: Path) -> ConversionResult:
    text, warnings = _read_text(path)
    markdown = text.strip()
    title = _first_heading(markdown) or _title_from_stem(path)
    confidence, all_warnings = score_conversion(
        markdown, "markdown", raw_size_bytes=path.stat().st_size, warnings=warnings
    )
    return ConversionResult(
        markdown=markdown,
        confidence=confidence,
        source_type="markdown",
        warnings=all_warnings,
        title=title,
        source_name=path.name,
        converter="stdlib:markdown",
        metadata={"extension": path.suffix.lower()},
    )


def convert_text(path: Path) -> ConversionResult:
    text, warnings = _read_text(path)
    body = text.strip()
    title = _title_from_stem(path)
    if body:
        first_line = body.splitlines()[0].strip()
        if 3 <= len(first_line) <= 90 and not first_line.endswith("."):
            title = first_line
        markdown = f"# {title}\n\n{body}"
    else:
        markdown = ""
    confidence, all_warnings = score_conversion(
        markdown, "text", raw_size_bytes=path.stat().st_size, warnings=warnings
    )
    return ConversionResult(
        markdown=markdown,
        confidence=confidence,
        source_type="text",
        warnings=all_warnings,
        title=title,
        source_name=path.name,
        converter="stdlib:text",
        metadata={"extension": path.suffix.lower(), "lines": len(body.splitlines())},
    )


# ---------------------------------------------------------------------------
# 3. HTML (.html / .htm) via stdlib HTMLParser
# ---------------------------------------------------------------------------
class _MarkdownHTMLParser(HTMLParser):
    _SKIP_TAGS = frozenset({"script", "style", "noscript", "svg", "template"})
    _HEADING_TAGS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title: str = ""
        self._skip_depth: int = 0
        self._in_title: bool = False
        self._in_pre: bool = False
        self._in_code: bool = False
        self._link_href: str | None = None
        self._link_text: list[str] = []
        self._buf: list[str] = []
        self._blocks: list[str] = []
        self._heading_level: int = 0
        self._list_stack: list[str] = []
        self._in_li: bool = False
        self._table_rows: list[list[str]] = []
        self._current_row: list[str] | None = None
        self._current_cell: list[str] | None = None

    def _flush_inline(self) -> str:
        text = "".join(self._buf)
        self._buf.clear()
        if self._in_pre:
            return text.strip("\n")
        return re.sub(r"\s+", " ", text).strip()

    def _emit_block(self, block: str) -> None:
        cleaned = block.strip()
        if cleaned:
            self._blocks.append(cleaned)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in self._SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return

        attr_map = dict(attrs)
        if t == "title":
            self._in_title = True
        elif t in self._HEADING_TAGS:
            self._emit_block(self._flush_inline())
            self._heading_level = self._HEADING_TAGS[t]
        elif t in {"p", "div", "section", "article", "blockquote"}:
            self._emit_block(self._flush_inline())
        elif t == "br":
            self._buf.append("\n")
        elif t == "pre":
            self._emit_block(self._flush_inline())
            self._in_pre = True
        elif t == "code" and not self._in_pre:
            self._in_code = True
            self._buf.append("`")
        elif t == "a":
            self._link_href = attr_map.get("href")
            self._link_text = []
        elif t in {"ul", "ol"}:
            self._emit_block(self._flush_inline())
            self._list_stack.append(t)
        elif t == "li":
            self._emit_block(self._flush_inline())
            self._in_li = True
        elif t == "table":
            self._emit_block(self._flush_inline())
            self._table_rows = []
        elif t == "tr":
            self._current_row = []
        elif t in {"th", "td"}:
            self._current_cell = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self._SKIP_TAGS:
            self._skip_depth = max(0, self._skip_depth - 1)
            return
        if self._skip_depth > 0:
            return

        if t == "title":
            self._in_title = False
        elif t in self._HEADING_TAGS:
            text = self._flush_inline()
            if text:
                level = self._heading_level or self._HEADING_TAGS[t]
                self._emit_block(f"{'#' * level} {text}")
            self._heading_level = 0
        elif t in {"p", "blockquote"}:
            text = self._flush_inline()
            if text:
                prefix = "> " if t == "blockquote" else ""
                self._emit_block(f"{prefix}{text}")
        elif t == "pre":
            code = self._flush_inline()
            self._in_pre = False
            if code:
                self._emit_block(f"```\n{code}\n```")
        elif t == "code" and not self._in_pre:
            if self._in_code:
                self._buf.append("`")
            self._in_code = False
        elif t == "a":
            label = re.sub(r"\s+", " ", "".join(self._link_text)).strip()
            href = (self._link_href or "").strip()
            rendered = f"[{label}]({href})" if label and href else (label or href)
            if self._current_cell is not None:
                self._current_cell.append(rendered)
            else:
                self._buf.append(rendered)
            self._link_href = None
            self._link_text = []
        elif t == "li":
            text = self._flush_inline()
            if text:
                indent = "  " * max(0, len(self._list_stack) - 1)
                self._emit_block(f"{indent}- {text}")
            self._in_li = False
        elif t in {"ul", "ol"}:
            if self._list_stack:
                self._list_stack.pop()
        elif t in {"th", "td"} and self._current_cell is not None and self._current_row is not None:
            cell = re.sub(r"\s+", " ", "".join(self._current_cell)).strip()
            self._current_row.append(cell.replace("|", r"\|"))
            self._current_cell = None
        elif t == "tr" and self._current_row is not None:
            if any(c.strip() for c in self._current_row):
                self._table_rows.append(self._current_row)
            self._current_row = None
        elif t == "table" and self._table_rows:
            self._emit_block(_format_md_table(self._table_rows))
            self._table_rows = []

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        if self._in_title:
            self.title = (self.title + data).strip()
            return
        if self._link_href is not None:
            self._link_text.append(data)
            return
        if self._current_cell is not None:
            self._current_cell.append(data)
            return
        self._buf.append(data)

    def render(self) -> str:
        tail = self._flush_inline()
        if tail:
            self._emit_block(tail)
        return "\n\n".join(self._blocks)


def _format_md_table(rows: list[list[str]]) -> str:
    if not rows:
        return ""
    width = max(len(r) for r in rows)
    norm = [r + [""] * (width - len(r)) for r in rows]
    header = norm[0]
    sep = ["---"] * width
    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join(sep) + " |",
    ]
    for r in norm[1:]:
        lines.append("| " + " | ".join(r) + " |")
    return "\n".join(lines)


def convert_html(path: Path) -> ConversionResult:
    raw, warnings = _read_text(path)
    parser = _MarkdownHTMLParser()
    parser.feed(raw)
    parser.close()
    rendered = parser.render().strip()
    title = html.unescape(parser.title).strip() or _first_heading(rendered) or _title_from_stem(path)
    if rendered and not rendered.startswith("#"):
        markdown = f"# {title}\n\n{rendered}"
    else:
        markdown = rendered
    confidence, all_warnings = score_conversion(
        markdown, "html", raw_size_bytes=path.stat().st_size, warnings=warnings
    )
    return ConversionResult(
        markdown=markdown,
        confidence=confidence,
        source_type="html",
        warnings=all_warnings,
        title=title,
        source_name=path.name,
        converter="stdlib:html",
        metadata={"extension": path.suffix.lower()},
    )


# ---------------------------------------------------------------------------
# 4. JSON / JSONL
# ---------------------------------------------------------------------------
def convert_json(path: Path) -> ConversionResult:
    raw, warnings = _read_text(path)
    title = _title_from_stem(path)
    metadata: dict[str, Any] = {"extension": path.suffix.lower()}
    summary_lines: list[str] = []
    pretty = raw.strip()

    try:
        if path.suffix.lower() == ".jsonl":
            records = [json.loads(line) for line in raw.splitlines() if line.strip()]
            metadata["record_count"] = len(records)
            summary_lines.append(f"- Records: `{len(records)}`")
            if records and isinstance(records[0], dict):
                keys = list(records[0].keys())[:12]
                summary_lines.append(f"- Keys: {', '.join(f'`{k}`' for k in keys)}")
            pretty = json.dumps(records, indent=2, ensure_ascii=False)
        else:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                keys = list(parsed.keys())
                metadata["top_level_keys"] = keys[:20]
                if isinstance(parsed.get("title"), str) and parsed["title"].strip():
                    title = parsed["title"].strip()
                elif isinstance(parsed.get("name"), str) and parsed["name"].strip():
                    title = parsed["name"].strip()
                summary_lines.append(f"- Structure: JSON object ({len(keys)} keys)")
                if keys:
                    summary_lines.append(f"- Keys: {', '.join(f'`{k}`' for k in keys[:12])}")
            elif isinstance(parsed, list):
                metadata["item_count"] = len(parsed)
                summary_lines.append(f"- Structure: JSON array ({len(parsed)} items)")
            else:
                summary_lines.append(f"- Value: `{parsed!r}`")
            pretty = json.dumps(parsed, indent=2, ensure_ascii=False)
    except json.JSONDecodeError:
        warnings.append("malformed_json")

    parts = [f"# {title}"]
    if summary_lines:
        parts.append("## Summary\n\n" + "\n".join(summary_lines))
    if pretty:
        parts.append(f"## Data\n\n```json\n{pretty}\n```")
    markdown = "\n\n".join(parts) if pretty else ""

    confidence, all_warnings = score_conversion(
        markdown, "json", raw_size_bytes=path.stat().st_size, warnings=warnings
    )
    return ConversionResult(
        markdown=markdown,
        confidence=confidence,
        source_type="json",
        warnings=all_warnings,
        title=title,
        source_name=path.name,
        converter="stdlib:json",
        metadata=metadata,
    )


# ---------------------------------------------------------------------------
# 5. CSV / TSV
# ---------------------------------------------------------------------------
def convert_csv(path: Path) -> ConversionResult:
    raw, warnings = _read_text(path)
    title = _title_from_stem(path)
    delimiter = "\t" if path.suffix.lower() == ".tsv" else ","
    rows: list[list[str]] = []
    try:
        reader = csv.reader(io.StringIO(raw), delimiter=delimiter)
        for row in reader:
            if any(cell.strip() for cell in row):
                rows.append([cell.strip().replace("|", r"\|") for cell in row])
    except csv.Error:
        warnings.append("malformed_csv")

    if rows:
        table = _format_md_table(rows)
        markdown = f"# {title}\n\n- Rows: `{max(0, len(rows) - 1)}`\n- Columns: `{len(rows[0])}`\n\n{table}"
    else:
        markdown = ""

    confidence, all_warnings = score_conversion(
        markdown, "csv", raw_size_bytes=path.stat().st_size, warnings=warnings
    )
    return ConversionResult(
        markdown=markdown,
        confidence=confidence,
        source_type="csv",
        warnings=all_warnings,
        title=title,
        source_name=path.name,
        converter="stdlib:csv",
        metadata={
            "extension": path.suffix.lower(),
            "rows": max(0, len(rows) - 1),
            "columns": len(rows[0]) if rows else 0,
        },
    )


# ---------------------------------------------------------------------------
# 6. Source code (.py / .ts / .tsx / .js / .jsx)
# ---------------------------------------------------------------------------
def convert_code(path: Path) -> ConversionResult:
    raw, warnings = _read_text(path)
    ext = path.suffix.lower()
    lang = _CODE_LANG.get(ext, "text")
    title = _title_from_stem(path)
    docstring = ""
    symbols: list[str] = []
    imports: list[str] = []

    if ext == ".py":
        try:
            tree = ast.parse(raw)
            docstring = (ast.get_docstring(tree) or "").strip()
            for node in tree.body:
                if isinstance(node, ast.ClassDef):
                    symbols.append(f"class `{node.name}`")
                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    symbols.append(f"def `{node.name}`")
                elif isinstance(node, ast.Import):
                    imports.extend(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imports.append(node.module)
        except SyntaxError:
            warnings.append("syntax_parse_fallback")
    else:
        doc_match = _TS_DOCBLOCK_RE.search(raw)
        if doc_match:
            docstring = re.sub(r"(?m)^\s*\*\s?", "", doc_match.group(1)).strip()
        for kind, name in _TS_SYMBOL_RE.findall(raw):
            symbols.append(f"{kind} `{name}`")
        imports = _TS_IMPORT_RE.findall(raw)

    sections = [f"# {title}"]
    if docstring:
        sections.append(docstring)
    if symbols:
        sections.append("## Symbols\n\n" + "\n".join(f"- {s}" for s in dict.fromkeys(symbols)))
    if imports:
        sections.append("## Imports\n\n" + ", ".join(f"`{i}`" for i in dict.fromkeys(imports)))
    if raw.strip():
        sections.append(f"## Source ({lang})\n\n```{lang}\n{raw.strip()}\n```")
    markdown = "\n\n".join(sections) if raw.strip() else ""

    confidence, all_warnings = score_conversion(
        markdown, "code", raw_size_bytes=path.stat().st_size, warnings=warnings
    )
    return ConversionResult(
        markdown=markdown,
        confidence=confidence,
        source_type="code",
        warnings=all_warnings,
        title=title,
        source_name=path.name,
        converter=f"stdlib:code:{lang}",
        metadata={"language": lang, "symbols": len(symbols), "imports": len(imports)},
    )


# ---------------------------------------------------------------------------
# 7. Jupyter Notebook (.ipynb)
# ---------------------------------------------------------------------------
def _cell_text(source: Any) -> str:
    if isinstance(source, list):
        return "".join(str(part) for part in source)
    return str(source or "")


def convert_ipynb(path: Path) -> ConversionResult:
    raw, warnings = _read_text(path)
    title = _title_from_stem(path)
    metadata: dict[str, Any] = {"extension": ".ipynb"}
    parts: list[str] = []

    try:
        nb = json.loads(raw)
        if not isinstance(nb, dict) or not isinstance(nb.get("cells"), list):
            raise ValueError("missing cells array")
        lang = (
            nb.get("metadata", {}).get("kernelspec", {}).get("language")
            or nb.get("metadata", {}).get("language_info", {}).get("name")
            or "python"
        )
        metadata["language"] = lang
        metadata["cell_count"] = len(nb["cells"])

        for idx, cell in enumerate(nb["cells"], start=1):
            ctype = cell.get("cell_type", "")
            content = _cell_text(cell.get("source")).strip()
            if not content:
                continue
            if ctype == "markdown":
                parts.append(content)
            elif ctype == "code":
                parts.append(f"```{lang}\n{content}\n```")
                outputs = cell.get("outputs") or []
                out_snippets: list[str] = []
                for out in outputs[:3]:
                    if out.get("output_type") == "stream":
                        txt = _cell_text(out.get("text")).strip()
                        if txt:
                            out_snippets.append(txt[:400])
                    elif out.get("output_type") in {"execute_result", "display_data"}:
                        data = out.get("data") or {}
                        txt = _cell_text(data.get("text/plain")).strip()
                        if txt:
                            out_snippets.append(txt[:400])
                if out_snippets:
                    joined = "\n".join(out_snippets)
                    parts.append(f"> Output (cell {idx}):\n>\n> ```text\n> {joined}\n> ```")
            else:
                parts.append(content)
    except (json.JSONDecodeError, ValueError, TypeError):
        warnings.append("malformed_notebook")

    body = "\n\n".join(parts).strip()
    detected_title = _first_heading(body)
    if detected_title:
        title = detected_title
        markdown = body
    elif body:
        markdown = f"# {title}\n\n{body}"
    else:
        markdown = ""

    confidence, all_warnings = score_conversion(
        markdown, "notebook", raw_size_bytes=path.stat().st_size, warnings=warnings
    )
    return ConversionResult(
        markdown=markdown,
        confidence=confidence,
        source_type="notebook",
        warnings=all_warnings,
        title=title,
        source_name=path.name,
        converter="stdlib:ipynb",
        metadata=metadata,
    )


# ---------------------------------------------------------------------------
# 8. Word Document (.docx) via stdlib zipfile + ElementTree
# ---------------------------------------------------------------------------
def _docx_paragraph_text(p_elem: ET.Element) -> str:
    pieces: list[str] = []
    for elem in p_elem.iter():
        tag = elem.tag
        if tag == f"{{{_W_NS}}}t" and elem.text:
            pieces.append(elem.text)
        elif tag == f"{{{_W_NS}}}tab":
            pieces.append("\t")
        elif tag in {f"{{{_W_NS}}}br", f"{{{_W_NS}}}cr"}:
            pieces.append("\n")
    return "".join(pieces).strip()


def _docx_heading_level(p_elem: ET.Element) -> int:
    p_pr = p_elem.find(f"{{{_W_NS}}}pPr")
    if p_pr is None:
        return 0
    p_style = p_pr.find(f"{{{_W_NS}}}pStyle")
    if p_style is None:
        return 0
    val = (p_style.attrib.get(f"{{{_W_NS}}}val") or "").strip().lower()
    if val == "title":
        return 1
    m = re.match(r"heading\s*([1-6])", val)
    return int(m.group(1)) if m else 0


def _docx_is_list_item(p_elem: ET.Element) -> bool:
    p_pr = p_elem.find(f"{{{_W_NS}}}pPr")
    return p_pr is not None and p_pr.find(f"{{{_W_NS}}}numPr") is not None


def convert_docx(path: Path) -> ConversionResult:
    warnings: list[str] = []
    title = _title_from_stem(path)
    blocks: list[str] = []
    metadata: dict[str, Any] = {"extension": ".docx"}

    try:
        with zipfile.ZipFile(path, "r") as zf:
            if "word/document.xml" not in zf.namelist():
                raise ValueError("missing word/document.xml")

            if "docProps/core.xml" in zf.namelist():
                try:
                    core_root = ET.fromstring(zf.read("docProps/core.xml"))
                    dc_title = core_root.find(f".//{{{_DC_NS}}}title")
                    if dc_title is not None and dc_title.text and dc_title.text.strip():
                        title = dc_title.text.strip()
                except ET.ParseError:
                    pass

            doc_root = ET.fromstring(zf.read("word/document.xml"))
            body = doc_root.find(f"{{{_W_NS}}}body")
            if body is None:
                raise ValueError("missing w:body")

            para_count = 0
            table_count = 0
            for child in body:
                if child.tag == f"{{{_W_NS}}}p":
                    text = _docx_paragraph_text(child)
                    if not text:
                        continue
                    para_count += 1
                    level = _docx_heading_level(child)
                    if level:
                        blocks.append(f"{'#' * level} {text}")
                    elif _docx_is_list_item(child):
                        blocks.append(f"- {text}")
                    else:
                        blocks.append(text)
                elif child.tag == f"{{{_W_NS}}}tbl":
                    rows: list[list[str]] = []
                    for tr in child.findall(f"{{{_W_NS}}}tr"):
                        row_cells: list[str] = []
                        for tc in tr.findall(f"{{{_W_NS}}}tc"):
                            cell_parts = [_docx_paragraph_text(p) for p in tc.findall(f"{{{_W_NS}}}p")]
                            cell_text = " ".join(c for c in cell_parts if c).replace("|", r"\|")
                            row_cells.append(cell_text)
                        if any(c.strip() for c in row_cells):
                            rows.append(row_cells)
                    if rows:
                        table_count += 1
                        blocks.append(_format_md_table(rows))
            metadata["paragraphs"] = para_count
            metadata["tables"] = table_count
    except (zipfile.BadZipFile, ET.ParseError, ValueError, KeyError):
        warnings.append("malformed_docx")

    body_md = "\n\n".join(blocks).strip()
    detected = _first_heading(body_md)
    if detected:
        title = detected
        markdown = body_md
    elif body_md:
        markdown = f"# {title}\n\n{body_md}"
    else:
        markdown = ""

    confidence, all_warnings = score_conversion(
        markdown, "docx", raw_size_bytes=path.stat().st_size, warnings=warnings
    )
    return ConversionResult(
        markdown=markdown,
        confidence=confidence,
        source_type="docx",
        warnings=all_warnings,
        title=title,
        source_name=path.name,
        converter="stdlib:docx",
        metadata=metadata,
    )


# ---------------------------------------------------------------------------
# 9. PDF (.pdf) — stream/text object extractor + scanned PDF fallback + OCR hook
# ---------------------------------------------------------------------------
def _unescape_pdf_literal(data: bytes) -> str:
    out = bytearray()
    i = 0
    n = len(data)
    while i < n:
        b = data[i]
        if b == ord("\\") and i + 1 < n:
            nxt = data[i + 1]
            if nxt == ord("n"):
                out.append(ord("\n"))
                i += 2
            elif nxt == ord("r"):
                out.append(ord("\r"))
                i += 2
            elif nxt == ord("t"):
                out.append(ord("\t"))
                i += 2
            elif nxt == ord("b"):
                out.append(0x08)
                i += 2
            elif nxt == ord("f"):
                out.append(0x0C)
                i += 2
            elif nxt in (ord("("), ord(")"), ord("\\")):
                out.append(nxt)
                i += 2
            elif nxt in (ord("\r"), ord("\n")):
                i += 2
                if nxt == ord("\r") and i < n and data[i] == ord("\n"):
                    i += 1
            elif ord("0") <= nxt <= ord("7"):
                oct_digits = data[i + 1 : i + 4]
                m = re.match(rb"[0-7]{1,3}", oct_digits)
                if m:
                    out.append(int(m.group(0), 8) & 0xFF)
                    i += 1 + len(m.group(0))
                else:
                    i += 2
            else:
                out.append(nxt)
                i += 2
        else:
            out.append(b)
            i += 1
    try:
        return out.decode("utf-8")
    except UnicodeDecodeError:
        return out.decode("latin-1", errors="replace")


def _decode_pdf_hex(hex_bytes: bytes) -> str:
    cleaned = re.sub(rb"\s+", b"", hex_bytes)
    if len(cleaned) % 2 == 1:
        cleaned += b"0"
    try:
        raw = bytes.fromhex(cleaned.decode("ascii"))
    except ValueError:
        return ""
    if raw.startswith(b"\xfe\xff"):
        return raw[2:].decode("utf-16-be", errors="replace")
    return raw.decode("latin-1", errors="replace")


def _extract_strings_from_bt_block(block: bytes) -> list[str]:
    """Extract literal and hex text runs from a PDF BT...ET content block."""
    tokens: list[str] = []
    i = 0
    n = len(block)
    while i < n:
        ch = block[i]
        if ch == ord("("):
            depth = 1
            start = i + 1
            i += 1
            while i < n and depth > 0:
                if block[i] == ord("\\"):
                    i += 2
                    continue
                if block[i] == ord("("):
                    depth += 1
                elif block[i] == ord(")"):
                    depth -= 1
                i += 1
            lit = block[start : i - 1]
            # Peek ahead to ensure a text-showing operator (Tj, ', ") or TJ array follows soon.
            text = _unescape_pdf_literal(lit)
            if text:
                tokens.append(text)
        elif ch == ord("<") and i + 1 < n and block[i + 1] != ord("<"):
            end = block.find(b">", i + 1)
            if end != -1:
                text = _decode_pdf_hex(block[i + 1 : end])
                if text:
                    tokens.append(text)
                i = end + 1
            else:
                i += 1
        elif ch == ord("["):
            # Handle TJ array: [(Hello) -20 (World)] TJ
            end = block.find(b"]", i + 1)
            if end != -1 and block[end + 1 : end + 10].lstrip().startswith(b"TJ"):
                arr = block[i + 1 : end]
                parts: list[str] = []
                j = 0
                m = len(arr)
                while j < m:
                    if arr[j] == ord("("):
                        depth = 1
                        s = j + 1
                        j += 1
                        while j < m and depth > 0:
                            if arr[j] == ord("\\"):
                                j += 2
                                continue
                            if arr[j] == ord("("):
                                depth += 1
                            elif arr[j] == ord(")"):
                                depth -= 1
                            j += 1
                        parts.append(_unescape_pdf_literal(arr[s : j - 1]))
                    elif arr[j] == ord("<"):
                        h_end = arr.find(b">", j + 1)
                        if h_end != -1:
                            parts.append(_decode_pdf_hex(arr[j + 1 : h_end]))
                            j = h_end + 1
                        else:
                            j += 1
                    else:
                        # Large negative kerning implies a space between glyphs.
                        num_match = re.match(rb"-?\d+(?:\.\d+)?", arr[j:])
                        if num_match:
                            try:
                                if float(num_match.group(0)) <= -120:
                                    parts.append(" ")
                            except ValueError:
                                pass
                            j += len(num_match.group(0))
                        else:
                            j += 1
                joined = "".join(parts).strip()
                if joined:
                    tokens.append(joined)
                i = end + 1
            else:
                i += 1
        else:
            i += 1
    return tokens


def _extract_pdf_text(raw: bytes) -> tuple[str, int]:
    """Extract text from uncompressed and FlateDecode PDF content streams."""
    lines: list[str] = []
    stream_count = 0

    candidates: list[bytes] = []
    for match in _STREAM_RE.finditer(raw):
        stream_count += 1
        blob = match.group(1)
        decompressed = None
        for wbits in (zlib.MAX_WBITS, -zlib.MAX_WBITS):
            try:
                decompressed = zlib.decompress(blob, wbits)
                break
            except zlib.error:
                continue
        candidates.append(decompressed if decompressed is not None else blob)

    # Also inspect raw bytes directly in case a minimal PDF puts BT..ET inline without stream tags.
    if not candidates:
        candidates.append(raw)

    for content in candidates:
        for bt_match in _BT_ET_RE.finditer(content):
            extracted = _extract_strings_from_bt_block(bt_match.group(1))
            if extracted:
                line = " ".join(s.strip() for s in extracted if s.strip())
                if line:
                    lines.append(line)

    return "\n\n".join(lines).strip(), stream_count


def convert_pdf(path: Path, *, ocr_hook: OcrHook | None = None) -> ConversionResult:
    raw = path.read_bytes()
    warnings: list[str] = []
    title = _title_from_stem(path)
    metadata: dict[str, Any] = {"extension": ".pdf", "size_bytes": len(raw)}
    converter = "stdlib:pdf"
    has_ocr_text = False
    base_override: float | None = None

    if not raw.startswith(b"%PDF-"):
        warnings.append("invalid_pdf_header")

    title_match = _PDF_TITLE_RE.search(raw[:4096])
    if title_match:
        decoded_title = _unescape_pdf_literal(title_match.group(1)).strip()
        if decoded_title:
            title = decoded_title

    extracted, stream_count = _extract_pdf_text(raw)
    metadata["streams_scanned"] = stream_count

    if extracted and len(re.findall(r"[A-Za-z0-9]{2,}", extracted)) >= 3:
        markdown = f"# {title}\n\n{extracted}"
    else:
        warnings.append("no_text_layer")
        ocr_text, ocr_conf, ocr_err = _invoke_hook(ocr_hook, path)
        if ocr_err:
            warnings.append(ocr_err)
        if ocr_text:
            has_ocr_text = True
            converter = "ocr_hook:pdf"
            markdown = f"# {title}\n\n{ocr_text}"
            if ocr_conf is not None:
                base_override = ocr_conf
            else:
                base_override = 0.72
            warnings = [w for w in warnings if w != "no_text_layer"]
        else:
            markdown = (
                f"# {title}\n\n"
                f"> Review required: no extractable text layer detected in `{path.name}` "
                f"({len(raw)} bytes, {stream_count} stream(s)). Route through OCR sidecar or manual transcription."
            )

    confidence, all_warnings = score_conversion(
        markdown,
        "pdf",
        raw_size_bytes=len(raw),
        warnings=warnings,
        base_override=base_override,
        has_ocr_text=has_ocr_text,
    )
    return ConversionResult(
        markdown=markdown,
        confidence=confidence,
        source_type="pdf",
        warnings=all_warnings,
        title=title,
        source_name=path.name,
        converter=converter,
        metadata=metadata,
    )


# ---------------------------------------------------------------------------
# 10. Image / Media Stub with sidecar OCR & caption hooks
# ---------------------------------------------------------------------------
def _probe_image_dimensions(raw: bytes, ext: str) -> tuple[int, int] | None:
    try:
        if ext == ".png" and len(raw) >= 24 and raw[:8] == b"\x89PNG\r\n\x1a\n":
            w, h = struct.unpack(">II", raw[16:24])
            return int(w), int(h)
        if ext == ".gif" and len(raw) >= 10 and raw[:6] in (b"GIF87a", b"GIF89a"):
            w, h = struct.unpack("<HH", raw[6:10])
            return int(w), int(h)
        if ext == ".bmp" and len(raw) >= 26 and raw[:2] == b"BM":
            w, h = struct.unpack("<ii", raw[18:26])
            return abs(int(w)), abs(int(h))
        if ext in {".jpg", ".jpeg"} and len(raw) >= 4 and raw[:2] == b"\xff\xd8":
            i = 2
            while i + 9 < len(raw):
                if raw[i] != 0xFF:
                    break
                marker = raw[i + 1]
                if marker in (0xC0, 0xC1, 0xC2):
                    h, w = struct.unpack(">HH", raw[i + 5 : i + 9])
                    return int(w), int(h)
                if i + 4 > len(raw):
                    break
                seg_len = struct.unpack(">H", raw[i + 2 : i + 4])[0]
                if seg_len < 2:
                    break
                i += 2 + seg_len
    except struct.error:
        return None
    return None


def convert_image_or_media(
    path: Path,
    *,
    ocr_hook: OcrHook | None = None,
    caption_hook: CaptionHook | None = None,
) -> ConversionResult:
    raw = path.read_bytes()
    ext = path.suffix.lower()
    is_image = ext in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff", ".svg"}
    source_type = "image" if is_image else "media"
    title = _title_from_stem(path)
    warnings: list[str] = []
    metadata: dict[str, Any] = {"extension": ext, "size_bytes": len(raw)}

    dims = _probe_image_dimensions(raw, ext) if is_image else None
    if dims:
        metadata["width"], metadata["height"] = dims

    ocr_text, ocr_conf, ocr_err = _invoke_hook(ocr_hook, path)
    cap_text, cap_conf, cap_err = _invoke_hook(caption_hook, path)
    if ocr_err:
        warnings.append(ocr_err)
    if cap_err:
        warnings.append(cap_err)

    has_sidecar = bool(ocr_text or cap_text)
    sections = [f"# {title}", f"- Media file: `{path.name}` ({source_type}, {len(raw)} bytes)"]
    if dims:
        sections.append(f"- Dimensions: `{dims[0]}x{dims[1]}`")

    if cap_text:
        sections.append(f"## Caption\n\n{cap_text}")
    if ocr_text:
        sections.append(f"## OCR Transcript\n\n{ocr_text}")

    if not has_sidecar:
        warnings.append("image_ocr_required")
        warnings.append("sidecar_ocr_stub")
        sections.append(
            "> Review required: image/media sidecar OCR and caption hooks returned no text. "
            "Staged for manual captioning or local OCR review."
        )
        base_override = 0.28
        converter = "stub:image_media"
    else:
        conf_candidates = [c for c in (ocr_conf, cap_conf) if c is not None]
        base_override = max(conf_candidates) if conf_candidates else 0.35
        converter = "sidecar:ocr_caption"

    markdown = "\n\n".join(sections)
    confidence, all_warnings = score_conversion(
        markdown,
        source_type,
        raw_size_bytes=len(raw),
        warnings=warnings,
        base_override=base_override,
        has_ocr_text=has_sidecar and base_override > 0.35,
    )
    return ConversionResult(
        markdown=markdown,
        confidence=confidence,
        source_type=source_type,
        warnings=all_warnings,
        title=title,
        source_name=path.name,
        converter=converter,
        metadata=metadata,
    )
