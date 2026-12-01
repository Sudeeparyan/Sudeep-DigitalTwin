# Result — `SDT-JRV-006`: Local Multi-Format Converters, Review Tray & Ingest-Time Wiki Compiler

- **Task ID:** `SDT-JRV-006` · **Date:** 2026-12-01 · **Branch:** `task/SDT-JRV-006`
- **Brief:** [SDT-JRV-006](../plans/briefs/SDT-JRV-006.md) · **Design:** [04 §8](../plans/04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md), [12 §2–§3](../plans/12-TOP-FEATURES-HARVEST.md) (`F-02`, `F-03`, `F-40`, `F-41`) · **Rules:** `AGENTS.md` R13, R16, R19, R21
- **Dependencies:** Zero new third-party dependencies added (pure Python 3.12 stdlib + optional `markitdown` hook when installed).

## Done-When Summary

| Criterion | Result |
|---|---|
| Convert 8+ formats locally with confidence scores (`F-03`, `F-40`) | **10 format families** implemented locally via stdlib (`.md`, `.txt`, `.html`/`.htm`, `.json`/`.jsonl`, `.csv`/`.tsv`, `.py`/`.ts`/`.tsx`/`.js`/`.jsx`, `.ipynb`, `.docx`, `.pdf`, plus image/media sidecar stub) with optional `markitdown` pass and deterministic scoring in `score_conversion()`. |
| Low-confidence items (`< 0.65`) route to `review_tray/` (`F-03`, `F-41`) | Scanned/image-only `.pdf` (`0.2800`, `no_text_layer`) and `.png` image stub (`0.1300`, `image_ocr_required`, `sidecar_ocr_stub`) score `<= 0.35`, set `needs_review = True`, and stage atomically to `review_tray/<slug>.md` + `review_tray/<slug>.review.json` using relative/basename paths only. Optional `ocr_hook` and `caption_hook` allow sidecar recovery; `approve_review_item()` promotes reviewed items into `03-resources/ingested/`. |
| Ingest-time Wiki compiler (`F-02`) with bidirectional `[[wiki-links]]` | `compile_wiki()` extracts concepts, entities, headings, and tags into SecondBrain-compatible pages under `03-resources/wiki/<slug>.md` (owner visibility by default), links every wiki page back to its source notes (`[[source-slug|Title]]`), updates source notes with a managed `## Wiki Links` block, and is 100% idempotent on repeat runs (`0` created / `0` updated / `0` duplicate blocks while preserving manual prose). |
| 10 fixture files across >= 8 types verified automatically | `services/jarvis-core/tests/test_converters_wiki.py` tests **10 fixture files across 10 format types** (plus text-layer FlateDecode/plain/hex PDFs, `.ts`/`.js`, `.tsv`, `.jsonl`, `markitdown` mock + fallback, OCR hooks, corrupt/empty files, and wiki idempotency): **10/10 new tests passed**. |

## Measured Conversion & Wiki Metrics

Sample run across 11 fixture files covering all 10 format families (including both text-layer and scanned PDFs):

| Fixture | `source_type` | Confidence | `needs_review` | Converter | Warnings |
|---|---|---:|---|---|---|
| `01-rag-architecture.md` | `markdown` | `1.0000` | `False` | `stdlib:markdown` | `[]` |
| `02-field-notes.txt` | `text` | `0.9600` | `False` | `stdlib:text` | `[]` |
| `03-design-spec.html` | `html` | `0.9200` | `False` | `stdlib:html` | `[]` |
| `04-router-policy.json` | `json` | `0.9700` | `False` | `stdlib:json` | `[]` |
| `05-benchmark-metrics.csv` | `csv` | `0.9600` | `False` | `stdlib:csv` | `[]` |
| `06-memory-engine.py` | `code` | `0.9600` | `False` | `stdlib:code:python` | `[]` |
| `07-retrieval-lab.ipynb` | `notebook` | `0.9500` | `False` | `stdlib:ipynb` | `[]` |
| `08-project-brief.docx` | `docx` | `0.9300` | `False` | `stdlib:docx` | `[]` |
| `09-retrieval-paper.pdf` | `pdf` | `0.8800` | `False` | `stdlib:pdf` | `[]` |
| `10-scanned-whiteboard.pdf` | `pdf` | `0.2800` | `True` | `stdlib:pdf` | `['no_text_layer']` |
| `11-architecture-diagram.png` | `image` | `0.1300` | `True` | `stub:image_media` | `['image_ocr_required', 'sidecar_ocr_stub']` |

Wiki compilation on the same batch:
- **Pass 1:** `24` wiki pages created under `03-resources/wiki/`, `9` ingested source notes updated with bidirectional `## Wiki Links`, `2` unreviewed items skipped (staged in `review_tray/`).
- **Pass 2 (idempotency check):** `0` created, `0` updated, `0` source notes modified.

## Files Added

| Path | Role |
|---|---|
| `services/jarvis-core/app/ingest/converters/models.py` | `ConversionResult` dataclass (`markdown`, `confidence`, `source_type`, `warnings`, `needs_review`), `REVIEW_THRESHOLD = 0.65`, `IMAGE_MAX_DEFAULT_CONFIDENCE = 0.35`, OCR/caption hook types |
| `services/jarvis-core/app/ingest/converters/scoring.py` | Pure deterministic confidence scorer `score_conversion()` (`R13`) evaluating printable ratio, garbled chars, word yield, warnings, structure, and hard caps for un-OCRed images/scans |
| `services/jarvis-core/app/ingest/converters/formats.py` | Local stdlib converters for `.md`, `.txt`, `.html`/`.htm` (`HTMLParser`), `.json`/`.jsonl`, `.csv`/`.tsv`, `.py`/`.ts`/`.js` (`ast` + regex symbol extraction), `.ipynb`, `.docx` (`zipfile` + `ElementTree` on `word/document.xml`), `.pdf` (stream/FlateDecode + `BT..ET` `Tj`/`TJ`/hex extractor + scanned fallback + OCR hook), and image/media stub with header dimension probing + sidecar OCR/caption hooks |
| `services/jarvis-core/app/ingest/converters/review_tray.py` | Atomic non-overwriting `stage_to_review_tray()`, `list_review_tray()`, and `approve_review_item()` using basename/vault-relative paths only (`R16`) |
| `services/jarvis-core/app/ingest/converters/pipeline.py` | `convert_file()`, `convert_batch()`, `SUPPORTED_EXTENSIONS`, optional `markitdown` (`F-40`) pass with clean stdlib fallback |
| `services/jarvis-core/app/ingest/converters/__init__.py` | Public converter package exports |
| `services/jarvis-core/app/ingest/wiki/models.py` | `ConvertedNote`, `WikiSourceRef`, `WikiCompileResult` dataclasses |
| `services/jarvis-core/app/ingest/wiki/extractor.py` | Pure deterministic concept/entity/tag/wikilink/heading extraction and excerpt selection (`R13`) |
| `services/jarvis-core/app/ingest/wiki/compiler.py` | `compile_wiki()`, `note_from_conversion()`, `write_converted_note()` with managed HTML comment blocks for idempotent bidirectional `[[wiki-links]]` |
| `services/jarvis-core/app/ingest/wiki/__init__.py` | Public wiki compiler exports |
| `services/jarvis-core/tests/test_converters_wiki.py` | 10 automated tests covering 10 fixture formats, confidence scoring, review-tray routing/approval, OCR/caption hooks, optional `markitdown` fallback, SecondBrain note parsing, bidirectional backlinks, and repeat-run idempotency |
| `docs/results/SDT-JRV-006.md` | Task result report |

## Verification

- Focused test suite:
  ```text
  pytest services/jarvis-core/tests/test_converters_wiki.py -v
  -> 10 passed in 9.66s
  ```
- Full `services/jarvis-core` test suite:
  ```text
  pytest services/jarvis-core/tests -q
  -> 133 passed, 88 warnings in 157.65s (123 existing + 10 new, 0 new warnings)
  ```
- Privacy scan (`R16`/`R21`):
  ```text
  node scripts/privacy-scan.mjs services/jarvis-core/app/ingest/converters services/jarvis-core/app/ingest/wiki services/jarvis-core/tests/test_converters_wiki.py docs/results/SDT-JRV-006.md
  -> privacy-scan: PASS, 12 file(s) scanned in services/jarvis-core/app/ingest/converters, services/jarvis-core/app/ingest/wiki, services/jarvis-core/tests/test_converters_wiki.py, docs/results/SDT-JRV-006.md, 0 findings, 0 allowlisted.
  ```
