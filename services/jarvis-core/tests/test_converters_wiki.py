"""Tests for local multi-format converters, review tray, and ingest-time Wiki compiler (SDT-JRV-006)."""
from __future__ import annotations

import json
import struct
import sys
import types
import zipfile
import zlib
from datetime import datetime, timezone
from pathlib import Path

import pytest

from app.ingest.converters import (
    IMAGE_MAX_DEFAULT_CONFIDENCE,
    REVIEW_THRESHOLD,
    ConversionResult,
    approve_review_item,
    convert_batch,
    convert_file,
    list_review_tray,
    score_conversion,
)
from app.ingest.wiki import (
    SOURCE_LINKS_START,
    WIKI_SOURCES_START,
    compile_wiki,
    write_converted_note,
)
from app.memory.notes import OWNER, read_note
from app.memory.vault import Vault


# ---------------------------------------------------------------------------
# Binary fixture builders (genuine valid files on disk, zero external deps)
# ---------------------------------------------------------------------------
def _make_docx(path: Path, *, title: str, heading: str, paragraphs: list[str], bullets: list[str], table: list[list[str]]) -> Path:
    w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    parts = [
        f'<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>{heading}</w:t></w:r></w:p>'
    ]
    for para in paragraphs:
        parts.append(f"<w:p><w:r><w:t>{para}</w:t></w:r></w:p>")
    for item in bullets:
        parts.append(f"<w:p><w:pPr><w:numPr/></w:pPr><w:r><w:t>{item}</w:t></w:r></w:p>")
    if table:
        rows_xml = []
        for row in table:
            cells_xml = "".join(f"<w:tc><w:p><w:r><w:t>{cell}</w:t></w:r></w:p></w:tc>" for cell in row)
            rows_xml.append(f"<w:tr>{cells_xml}</w:tr>")
        parts.append(f"<w:tbl>{''.join(rows_xml)}</w:tbl>")

    doc_xml = f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="{w_ns}"><w:body>{"".join(parts)}</w:body></w:document>'
    core_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f"<dc:title>{title}</dc:title>"
        "</cp:coreProperties>"
    )
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", doc_xml)
        zf.writestr("docProps/core.xml", core_xml)
    return path


def _make_text_pdf(path: Path, *, title: str, lines: list[str], compress: bool = True) -> Path:
    ops = [b"BT", b"/F1 12 Tf", b"72 720 Td"]
    for idx, line in enumerate(lines):
        escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)").encode("latin-1")
        if idx % 2 == 0:
            ops.append(b"(" + escaped + b") Tj")
        else:
            words = escaped.split(b" ")
            tj_parts = b" -180 ".join(b"(" + w + b")" for w in words)
            ops.append(b"[" + tj_parts + b"] TJ")
        ops.append(b"0 -18 Td")
    ops.append(b"ET")
    stream_body = b"\n".join(ops)
    if compress:
        stream_bytes = zlib.compress(stream_body)
        filter_entry = b"/Filter /FlateDecode "
    else:
        stream_bytes = stream_body
        filter_entry = b""

    pdf = (
        b"%PDF-1.4\n"
        b"1 0 obj\n<< /Title (" + title.encode("latin-1") + b") >>\nendobj\n"
        b"2 0 obj\n<< " + filter_entry + f"/Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
        + stream_bytes
        + b"\nendstream\nendobj\n%%EOF\n"
    )
    path.write_bytes(pdf)
    return path


def _make_scanned_pdf(path: Path) -> Path:
    """Create a realistic binary image-only PDF with zero text objects (BT..ET)."""
    fake_image_bytes = bytes(range(256)) * 12
    pdf = (
        b"%PDF-1.4\n"
        b"1 0 obj\n<< /Type /XObject /Subtype /Image /Width 800 /Height 600 /Length "
        + str(len(fake_image_bytes)).encode("ascii")
        + b" >>\nstream\n"
        + fake_image_bytes
        + b"\nendstream\nendobj\n%%EOF\n"
    )
    path.write_bytes(pdf)
    return path


def _make_png(path: Path, *, width: int = 640, height: int = 480) -> Path:
    """Minimal valid PNG signature + IHDR chunk for stdlib dimension probing."""
    sig = b"\x89PNG\r\n\x1a\n"
    ihdr_data = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    ihdr = struct.pack(">I", len(ihdr_data)) + b"IHDR" + ihdr_data + struct.pack(">I", zlib.crc32(b"IHDR" + ihdr_data) & 0xFFFFFFFF)
    iend = struct.pack(">I", 0) + b"IEND" + struct.pack(">I", zlib.crc32(b"IEND") & 0xFFFFFFFF)
    path.write_bytes(sig + ihdr + iend)
    return path


# ---------------------------------------------------------------------------
# 10-fixture corpus across 10 formats (8 high-confidence + 2 low-confidence)
# ---------------------------------------------------------------------------
@pytest.fixture
def ten_fixture_files(tmp_path: Path) -> dict[str, Path]:
    src = tmp_path / "inputs"
    src.mkdir()

    md = src / "rag-architecture.md"
    md.write_text(
        "---\n"
        "title: Hybrid RAG Architecture\n"
        "tags: [rag, hybrid-search, sqlite]\n"
        "---\n\n"
        "# Hybrid RAG Architecture\n\n"
        "Hybrid Search combines BM25 keyword retrieval with Vector Embeddings in `SQLite`.\n"
        "See also [[knowledge-graph]] for entity traversal across Second Brain notes.\n",
        encoding="utf-8",
    )

    txt = src / "field-notes.txt"
    txt.write_text(
        "Local Ingestion Field Notes\n\n"
        "Every converted file receives a deterministic confidence score before entering the Knowledge Graph.\n"
        "Hybrid Search and Local Whisper keep inference private on this workstation.\n",
        encoding="utf-8",
    )

    html = src / "design-spec.html"
    html.write_text(
        "<!doctype html><html><head><title>Knowledge Hub Spec</title>"
        "<style>body{color:#fff}</style><script>alert('ignore me')</script></head>"
        "<body><h1>Knowledge Hub Pipeline</h1>"
        "<p>Documents pass through <a href='https://example.invalid/spec'>Local Converters</a> into Markdown.</p>"
        "<h2>Governance Rules</h2><ul><li>Confidence below 0.65 routes to review tray</li>"
        "<li>Wiki Compiler links Knowledge Graph concepts back to source notes</li></ul>"
        "<table><tr><th>Stage</th><th>Output</th></tr><tr><td>Convert</td><td>Markdown</td></tr></table>"
        "</body></html>",
        encoding="utf-8",
    )

    jsn = src / "router-policy.json"
    jsn.write_text(
        json.dumps(
            {
                "name": "Hybrid Router Policy",
                "tiers": ["local-ollama", "owner-cli", "cloud-fallback"],
                "daily_budget_usd": 2.0,
                "hybrid_search": True,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    csv_file = src / "benchmark-metrics.csv"
    csv_file.write_text(
        "model,recall_at_5,latency_ms\n"
        "bm25-sqlite,0.93,18\n"
        "hybrid-vector,0.97,42\n",
        encoding="utf-8",
    )

    py_file = src / "memory_engine.py"
    py_file.write_text(
        '"""Memory Engine combining Hybrid Search and Knowledge Graph indexing."""\n'
        "from pathlib import Path\n\n"
        "class HybridIndex:\n"
        "    def search(self, query: str) -> list[str]:\n"
        "        return [query]\n\n"
        "def sync_vault(root: Path) -> int:\n"
        "    return 1\n",
        encoding="utf-8",
    )

    ipynb = src / "retrieval_lab.ipynb"
    ipynb.write_text(
        json.dumps(
            {
                "cells": [
                    {
                        "cell_type": "markdown",
                        "metadata": {},
                        "source": ["# Retrieval Evaluation Lab\n", "\nTesting Hybrid Search recall on Second Brain fixtures."],
                    },
                    {
                        "cell_type": "code",
                        "metadata": {},
                        "source": ["scores = [0.91, 0.94, 0.96]\n", "print(round(sum(scores) / len(scores), 3))\n"],
                        "outputs": [{"output_type": "stream", "name": "stdout", "text": ["0.937\n"]}],
                    },
                ],
                "metadata": {"kernelspec": {"language": "python"}},
                "nbformat": 4,
                "nbformat_minor": 5,
            }
        ),
        encoding="utf-8",
    )

    docx = _make_docx(
        src / "project-brief.docx",
        title="Second Brain Ingestion Brief",
        heading="Second Brain Ingestion Brief",
        paragraphs=["The Wiki Compiler builds structured concept pages for Hybrid Search and Knowledge Graph recall."],
        bullets=["Score every converted file deterministically", "Stage low-confidence captures into the review tray"],
        table=[["Format", "Handler"], ["DOCX", "stdlib zipfile xml"], ["PDF", "stream parser + OCR hook"]],
    )

    scanned_pdf = _make_scanned_pdf(src / "scanned-whiteboard.pdf")
    png_img = _make_png(src / "architecture-diagram.png", width=1280, height=720)

    return {
        "md": md,
        "txt": txt,
        "html": html,
        "json": jsn,
        "csv": csv_file,
        "py": py_file,
        "ipynb": ipynb,
        "docx": docx,
        "scanned_pdf": scanned_pdf,
        "png": png_img,
    }


# ---------------------------------------------------------------------------
# Converter + Confidence + Review Tray tests
# ---------------------------------------------------------------------------
def test_ten_fixtures_across_ten_formats_score_and_route_review_tray(ten_fixture_files, vault):
    paths = list(ten_fixture_files.values())
    assert len(paths) == 10

    results = convert_batch(paths, vault_root=vault, use_markitdown=False)
    by_name = {r.source_name: r for r in results}
    source_types = {r.source_type for r in results}

    # 9 distinct source_type families across 10 files (markdown, text, html, json, csv, code, notebook, docx, pdf, image = 10!)
    assert len(source_types) == 10
    assert source_types == {"markdown", "text", "html", "json", "csv", "code", "notebook", "docx", "pdf", "image"}

    # High-confidence formats convert cleanly and stay out of the review tray.
    high_names = [
        "rag-architecture.md",
        "field-notes.txt",
        "design-spec.html",
        "router-policy.json",
        "benchmark-metrics.csv",
        "memory_engine.py",
        "retrieval_lab.ipynb",
        "project-brief.docx",
    ]
    for name in high_names:
        res = by_name[name]
        assert isinstance(res, ConversionResult)
        assert res.confidence >= REVIEW_THRESHOLD, f"{name} unexpectedly low: {res.confidence} {res.warnings}"
        assert res.needs_review is False
        assert res.review_path is None
        assert len(res.markdown.strip()) > 30

    # Format-specific fidelity checks.
    assert "ignore me" not in by_name["design-spec.html"].markdown
    assert "[Local Converters](https://example.invalid/spec)" in by_name["design-spec.html"].markdown
    assert "| Stage | Output |" in by_name["design-spec.html"].markdown
    assert "| model | recall_at_5 | latency_ms |" in by_name["benchmark-metrics.csv"].markdown
    assert "class `HybridIndex`" in by_name["memory_engine.py"].markdown
    assert "def `sync_vault`" in by_name["memory_engine.py"].markdown
    assert "0.937" in by_name["retrieval_lab.ipynb"].markdown
    assert "| DOCX | stdlib zipfile xml |" in by_name["project-brief.docx"].markdown

    # Low-confidence fixtures (scanned PDF + image stub) score <= 0.35 and route to review_tray/.
    scanned = by_name["scanned-whiteboard.pdf"]
    assert scanned.confidence <= IMAGE_MAX_DEFAULT_CONFIDENCE
    assert scanned.needs_review is True
    assert "no_text_layer" in scanned.warnings
    assert scanned.review_path is not None and scanned.review_path.startswith("review_tray/")

    diagram = by_name["architecture-diagram.png"]
    assert diagram.confidence <= IMAGE_MAX_DEFAULT_CONFIDENCE
    assert diagram.needs_review is True
    assert "image_ocr_required" in diagram.warnings
    assert diagram.metadata["width"] == 1280 and diagram.metadata["height"] == 720
    assert diagram.review_path is not None and diagram.review_path.startswith("review_tray/")

    # Review tray manifests exist on disk and never leak local OS paths (R16).
    tray_items = list_review_tray(vault)
    assert len(tray_items) == 2
    assert {item["source_name"] for item in tray_items} == {"scanned-whiteboard.pdf", "architecture-diagram.png"}
    for item in tray_items:
        assert item["needs_review"] is True
        assert item["confidence"] < REVIEW_THRESHOLD
        assert (vault / item["markdown_rel"]).is_file()
        raw_manifest = json.dumps(item)
        assert "C:\\" not in raw_manifest and "/Users/" not in raw_manifest


def test_text_layer_pdf_and_typescript_code_convert_with_high_confidence(tmp_path: Path):
    pdf_flate = _make_text_pdf(
        tmp_path / "retrieval-paper.pdf",
        title="Hybrid Retrieval Paper",
        lines=[
            "Hybrid Retrieval combines BM25 and dense vectors for high recall.",
            "Every converted note is linked into the Second Brain wiki.",
        ],
        compress=True,
    )
    pdf_plain = _make_text_pdf(
        tmp_path / "notes-plain.pdf",
        title="Plain Stream PDF",
        lines=["Uncompressed PDF stream text extraction works cleanly without dependencies."],
        compress=False,
    )
    ts_file = tmp_path / "world_hud.ts"
    ts_file.write_text(
        "/** HUD overlay controller for Twin Level and Wiki Library panel. */\n"
        "import { TwinState } from './state';\n\n"
        "export interface HudMetrics {\n"
        "  drawCalls: number;\n"
        "}\n\n"
        "export function renderHud(state: TwinState): HudMetrics {\n"
        "  return { drawCalls: 42 };\n"
        "}\n",
        encoding="utf-8",
    )

    r_flate = convert_file(pdf_flate, use_markitdown=False)
    assert r_flate.source_type == "pdf"
    assert r_flate.confidence >= REVIEW_THRESHOLD
    assert r_flate.needs_review is False
    assert "Hybrid Retrieval combines BM25" in r_flate.markdown
    assert "Second Brain wiki" in r_flate.markdown

    r_plain = convert_file(pdf_plain, use_markitdown=False)
    assert r_plain.confidence >= REVIEW_THRESHOLD
    assert "Uncompressed PDF stream text extraction" in r_plain.markdown

    r_ts = convert_file(ts_file, use_markitdown=False)
    assert r_ts.source_type == "code"
    assert r_ts.confidence >= REVIEW_THRESHOLD
    assert "interface `HudMetrics`" in r_ts.markdown
    assert "function `renderHud`" in r_ts.markdown
    assert "`./state`" in r_ts.markdown


def test_ocr_and_caption_hooks_and_review_tray_approval(tmp_path: Path, vault: Path):
    scanned = _make_scanned_pdf(tmp_path / "scan-notes.pdf")
    img = _make_png(tmp_path / "whiteboard.png", width=800, height=600)

    # Without OCR hook -> low confidence, staged to review tray.
    staged = convert_file(scanned, vault_root=vault, use_markitdown=False)
    assert staged.needs_review is True
    assert staged.review_path == "review_tray/scan-notes.md"

    # Owner approves the staged review item -> promoted into 03-resources/ingested/.
    promoted = approve_review_item(vault, "scan-notes")
    assert promoted.is_file()
    assert promoted.relative_to(vault).as_posix() == "03-resources/ingested/scan-notes.md"
    promoted_text = promoted.read_text(encoding="utf-8")
    assert "status: active" in promoted_text and "reviewed: true" in promoted_text
    assert list_review_tray(vault) == []

    # With a strong local OCR sidecar hook -> scanned PDF recovers above threshold.
    recovered = convert_file(
        scanned,
        vault_root=vault,
        use_markitdown=False,
        ocr_hook=lambda _p: ("Scanned architecture notes explaining Hybrid Search and Vector Indexing.", 0.86),
    )
    assert recovered.needs_review is False
    assert recovered.confidence >= REVIEW_THRESHOLD
    assert recovered.converter == "ocr_hook:pdf"
    assert "Hybrid Search" in recovered.markdown

    # Low-confidence caption stub on image still keeps confidence <= 0.35 and routes to review tray.
    low_img = convert_file(
        img,
        vault_root=vault,
        use_markitdown=False,
        caption_hook=lambda _p: ("blurry diagram", 0.30),
    )
    assert low_img.confidence <= IMAGE_MAX_DEFAULT_CONFIDENCE
    assert low_img.needs_review is True
    assert len(list_review_tray(vault)) == 1


def test_optional_markitdown_used_when_installed_and_falls_back_cleanly(tmp_path: Path, monkeypatch):
    html_file = tmp_path / "sample.html"
    html_file.write_text("<html><body><h1>Fallback Doc</h1><p>Reliable stdlib conversion.</p></body></html>", encoding="utf-8")

    # Simulate an installed markitdown module returning clean Markdown.
    fake_mod = types.ModuleType("markitdown")

    class _FakeMarkItDown:
        def convert(self, _path: str):
            return types.SimpleNamespace(text_content="# MarkItDown Heading\n\nConverted via optional markitdown backend.")

    fake_mod.MarkItDown = _FakeMarkItDown  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "markitdown", fake_mod)

    res = convert_file(html_file, use_markitdown=True)
    assert res.converter == "markitdown"
    assert res.confidence >= REVIEW_THRESHOLD
    assert "Converted via optional markitdown backend." in res.markdown

    # Simulate markitdown raising an error -> clean stdlib fallback with zero crash.
    class _BrokenMarkItDown:
        def convert(self, _path: str):
            raise RuntimeError("markitdown parse boom")

    fake_mod.MarkItDown = _BrokenMarkItDown  # type: ignore[attr-defined]
    fallback = convert_file(html_file, use_markitdown=True)
    assert fallback.converter == "stdlib:html"
    assert fallback.confidence >= REVIEW_THRESHOLD
    assert "Reliable stdlib conversion." in fallback.markdown


def test_corrupt_and_empty_files_score_low_and_stage_to_review_tray(tmp_path: Path, vault: Path):
    bad_docx = tmp_path / "corrupt.docx"
    bad_docx.write_bytes(b"not a zip archive at all")

    bad_json = tmp_path / "broken.json"
    bad_json.write_text("{not valid json", encoding="utf-8")

    empty_txt = tmp_path / "blank.txt"
    empty_txt.write_text("   \n\n  ", encoding="utf-8")

    r_docx = convert_file(bad_docx, vault_root=vault, use_markitdown=False)
    r_json = convert_file(bad_json, vault_root=vault, use_markitdown=False)
    r_empty = convert_file(empty_txt, vault_root=vault, use_markitdown=False)

    assert r_docx.needs_review is True and "malformed_docx" in r_docx.warnings
    assert r_json.needs_review is True and "malformed_json" in r_json.warnings
    assert r_empty.needs_review is True and "empty_content" in r_empty.warnings
    assert len(list_review_tray(vault)) == 3

    # Pure scoring sanity check.
    low_score, low_warns = score_conversion("", "text")
    assert low_score < REVIEW_THRESHOLD and "empty_content" in low_warns


# ---------------------------------------------------------------------------
# Ingest-time Wiki Compiler tests (bidirectional backlinks + idempotency)
# ---------------------------------------------------------------------------
def test_compile_wiki_creates_interlinked_pages_and_bidirectional_backlinks(ten_fixture_files, vault: Path):
    now = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
    results = convert_batch(list(ten_fixture_files.values()), vault_root=vault, use_markitdown=False)

    # Persist accepted notes into the vault; keep low-confidence items unpersisted (they live in review_tray/).
    ingested_notes = []
    for res in results:
        if res.needs_review:
            # Pass raw ConversionResult too to prove compile_wiki skips needs_review items automatically.
            ingested_notes.append(res)
        else:
            ingested_notes.append(write_converted_note(vault, res, now=now))

    report = compile_wiki(vault, ingested_notes, now=now)

    # The 2 low-confidence files (scanned PDF + PNG) were skipped from wiki compilation.
    assert len(report.skipped_unreviewed) == 2
    assert set(report.skipped_unreviewed) == {"scanned-whiteboard", "architecture-diagram"}

    # Structured wiki pages were created under 03-resources/wiki/<slug>.md.
    wiki_dir = vault / "03-resources" / "wiki"
    assert wiki_dir.is_dir()
    assert len(report.pages_created) >= 5
    assert "hybrid-search" in report.concepts
    assert "knowledge-graph" in report.concepts

    # Multiple converted files converged on shared wiki concepts with backlinks!
    hs_page = wiki_dir / "hybrid-search.md"
    assert hs_page.is_file()
    hs_text = hs_page.read_text(encoding="utf-8")
    assert "[[rag-architecture|" in hs_text
    assert "[[field-notes|" in hs_text or "[[project-brief|" in hs_text

    # Compiled wiki pages parse cleanly with SecondBrain's read_note and default to OWNER visibility (R16).
    parsed_wiki = read_note(vault, hs_page)
    assert parsed_wiki.type == "wiki"
    assert parsed_wiki.visibility == OWNER
    assert "rag-architecture" in parsed_wiki.links
    assert "wiki" in parsed_wiki.tags

    # Bidirectional check: source note on disk links back to compiled wiki pages.
    source_path = vault / "03-resources" / "ingested" / "rag-architecture.md"
    source_text = source_path.read_text(encoding="utf-8")
    assert "## Wiki Links" in source_text
    assert "[[hybrid-search|" in source_text
    parsed_source = read_note(vault, source_path)
    assert "hybrid-search" in parsed_source.links

    # Vault note discovery includes the new wiki pages automatically.
    all_rels = {p.relative_to(vault).as_posix() for p in Vault(vault).note_paths()}
    assert "03-resources/wiki/hybrid-search.md" in all_rels


def test_compile_wiki_is_idempotent_and_preserves_manual_notes(ten_fixture_files, vault: Path):
    now = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
    res_md = convert_file(ten_fixture_files["md"], vault_root=vault, use_markitdown=False)
    res_txt = convert_file(ten_fixture_files["txt"], vault_root=vault, use_markitdown=False)
    n1 = write_converted_note(vault, res_md, now=now)
    n2 = write_converted_note(vault, res_txt, now=now)

    first = compile_wiki(vault, [n1, n2], now=now)
    assert len(first.pages_created) > 0
    assert first.pages_updated == []

    hs_page = vault / "03-resources" / "wiki" / "hybrid-search.md"
    src_note = vault / "03-resources" / "ingested" / "rag-architecture.md"
    hs_before = hs_page.read_text(encoding="utf-8")
    src_before = src_note.read_text(encoding="utf-8")

    # Second run with identical inputs: zero writes, zero duplicate blocks or markers.
    second = compile_wiki(vault, [n1, n2], now=now)
    assert second.pages_created == []
    assert second.pages_updated == []
    assert second.source_notes_updated == []
    assert hs_page.read_text(encoding="utf-8") == hs_before
    assert src_note.read_text(encoding="utf-8") == src_before
    assert hs_before.count(WIKI_SOURCES_START) == 1
    assert src_before.count(SOURCE_LINKS_START) == 1

    # Add manual owner notes outside the managed block and ingest a third file mentioning Hybrid Search.
    manual_note = "\n## Owner Notes\n\nKeep BM25 weight tuned at 0.4 for short queries.\n"
    hs_page.write_text(hs_before + manual_note, encoding="utf-8")

    res_docx = convert_file(ten_fixture_files["docx"], vault_root=vault, use_markitdown=False)
    n3 = write_converted_note(vault, res_docx, now=now)
    third = compile_wiki(vault, [n3], now=now)

    assert "03-resources/wiki/hybrid-search.md" in third.pages_updated
    hs_after = hs_page.read_text(encoding="utf-8")
    assert "Keep BM25 weight tuned at 0.4 for short queries." in hs_after
    assert "[[rag-architecture|" in hs_after
    assert "[[project-brief|" in hs_after
    assert hs_after.count(WIKI_SOURCES_START) == 1
    assert hs_after.count("[[rag-architecture|") == 1


def test_compile_wiki_supports_custom_out_dir(ten_fixture_files, vault: Path):
    res_md = convert_file(ten_fixture_files["md"], vault_root=vault, use_markitdown=False)
    note = write_converted_note(vault, res_md)
    report = compile_wiki(vault, [note], out_dir="03-resources/custom-wiki")
    assert report.out_dir == "03-resources/custom-wiki"
    assert (vault / "03-resources" / "custom-wiki" / "hybrid-search.md").is_file()


def test_additional_format_variants_and_review_tray_no_overwrite(tmp_path: Path, vault: Path):
    js_file = tmp_path / "helper.js"
    js_file.write_text(
        "/** Small helper for link normalization. */\n"
        "export function normalizeLink(slug) { return slug.toLowerCase(); }\n",
        encoding="utf-8",
    )
    tsv_file = tmp_path / "metrics.tsv"
    tsv_file.write_text("metric\tscore\nrecall\t0.95\nmrr\t0.89\n", encoding="utf-8")
    jsonl_file = tmp_path / "events.jsonl"
    jsonl_file.write_text('{"event": "ingest", "ok": true}\n{"event": "compile", "ok": true}\n', encoding="utf-8")

    # PDF with hex-encoded text string
    hex_pdf = tmp_path / "hex-text.pdf"
    hex_payload = "Hex encoded PDF extraction works reliably.".encode("latin-1").hex().upper().encode("ascii")
    hex_pdf.write_bytes(
        b"%PDF-1.4\n1 0 obj\n<< /Length 120 >>\nstream\nBT\n<" + hex_payload + b"> Tj\nET\nendstream\nendobj\n%%EOF\n"
    )

    r_js = convert_file(js_file, use_markitdown=False)
    r_tsv = convert_file(tsv_file, use_markitdown=False)
    r_jsonl = convert_file(jsonl_file, use_markitdown=False)
    r_hex = convert_file(hex_pdf, use_markitdown=False)

    assert r_js.source_type == "code" and r_js.confidence >= REVIEW_THRESHOLD and "function `normalizeLink`" in r_js.markdown
    assert r_tsv.source_type == "csv" and r_tsv.confidence >= REVIEW_THRESHOLD and "| recall | 0.95 |" in r_tsv.markdown
    assert r_jsonl.source_type == "json" and r_jsonl.confidence >= REVIEW_THRESHOLD and r_jsonl.metadata["record_count"] == 2
    assert r_hex.source_type == "pdf" and r_hex.confidence >= REVIEW_THRESHOLD and "Hex encoded PDF extraction" in r_hex.markdown

    # Staging two low-confidence items with the same filename stem never overwrites the first.
    img1 = _make_png(tmp_path / "scan.png", width=320, height=240)
    first = convert_file(img1, vault_root=vault, use_markitdown=False)
    second = convert_file(img1, vault_root=vault, use_markitdown=False)
    assert first.review_path == "review_tray/scan.md"
    assert second.review_path == "review_tray/scan-2.md"
    assert len(list_review_tray(vault)) == 2


def test_compile_wiki_accepts_vault_notes_paths_and_dicts(vault: Path):
    existing_path = vault / "03-resources" / "rag-chunking.md"
    vault_note = Vault(vault).read(existing_path)
    dict_note = {
        "slug": "vector-store-note",
        "title": "Vector Store Benchmarks",
        "markdown": "# Vector Store Benchmarks\n\nComparing Hybrid Search recall with `SQLite` FTS5.",
        "tags": ["rag", "sqlite"],
        "confidence": 0.92,
    }
    report = compile_wiki(vault, [vault_note, dict_note], update_sources=False)
    assert len(report.pages_created) >= 2
    assert "sqlite" in report.concepts
    assert "vector-store-note" in report.concepts["sqlite"]

