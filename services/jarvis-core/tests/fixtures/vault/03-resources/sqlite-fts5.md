---
title: SQLite FTS5 notes
type: resource
status: active
tags: [sqlite, search]
created: 2026-06-18
updated: 2026-06-18
visibility: public
---
# SQLite FTS5 notes

- `tokenize='porter unicode61'` stems English words, so "running" matches "run".
- `bm25(table)` returns negative numbers: smaller is better, so sort ascending or take abs().
- An external-content table needs triggers to stay in step with the main table.
- Quote user input before MATCH: a hyphen or colon is query syntax.
