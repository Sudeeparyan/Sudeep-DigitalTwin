# `_board/lessons/` — Cross-Agent Lessons Store (`SDT-OPS-007`)

Shared, factual lessons learned across `claude`, `gemini`, and `sonnet` builder runs (see `docs/plans/13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md` §5.3 and `AGENTS.md` R7, R16, R17, R22).

## Files in This Folder

| File | Purpose |
|---|---|
| `README.md` | Schema definition, deduplication rules, and retention policy (this file). |
| `entries.jsonl` | Canonical structured lesson log (`sdt.lesson/1`, one JSON object per line), managed by `_board/runner/lessons.py`. |
| `claude.md` | High-priority operational traps read by `claude` (Opus lead) when claiming a task. |
| `gemini.md` | High-priority operational traps read by `gemini` (Antigravity worker) when claiming a task. |
| `sonnet.md` | High-priority operational traps read by `sonnet` (Sonnet/Haiku worker) when claiming a task. |

---

## Schema (`sdt.lesson/1`)

Each line in `entries.jsonl` is a compact, sorted-key JSON object:

```json
{
  "agent": "all",
  "event": "seed",
  "occurrences": 1,
  "recorded_at": "2026-12-01T00:00:00Z",
  "rule": "Always invoke Vite and Playwright from uppercase C:\\... and use npm.cmd / npx.cmd on Windows PowerShell.",
  "schema": "sdt.lesson/1",
  "slug": "windows-capital-drive-and-npm-cmd",
  "summary": "Lowercase c:\\ breaks Vite HTML proxy paths on Windows; bare npm/npx can fail under PowerShell execution policy.",
  "tags": ["powershell", "vite", "windows"],
  "task_id": "SEED-WIN-001",
  "updated_at": "2026-12-01T00:00:00Z"
}
```

### Field Reference

| Field | Type | Constraints |
|---|---|---|
| `schema` | string | Fixed `"sdt.lesson/1"`. |
| `task_id` | string | Uppercase board task ID (e.g. `SDT-OPS-007`) or `SEED-*` for permanent baselines. |
| `slug` | string | Lowercase ASCII kebab-case (`<= 80` chars), normalized by `normalize_slug()`. |
| `agent` | string | `"claude"`, `"gemini"`, `"sonnet"`, or `"all"`. |
| `event` | string | One of `"failure"`, `"retry"`, `"merge"`, `"review_fix"`, `"seed"`. |
| `summary` | string | Short, single-line factual observation (`<= 240` chars). |
| `rule` | string | Actionable prevention rule for future runs (`<= 240` chars). |
| `tags` | string[] | Sorted normalized lowercase tags. |
| `recorded_at` | string | UTC ISO-8601 timestamp (`YYYY-MM-DDTHH:MM:SSZ`) of initial recording. |
| `updated_at` | string | UTC ISO-8601 timestamp of most recent occurrence. |
| `occurrences` | integer | Number of times `(task_id, slug)` occurred (`>= 1`). |

---

## Deduplication Rule

Entries are uniquely keyed by **`(task_id, slug)`** (case-insensitive on `task_id`, normalized kebab-case on `slug`):

- Re-recording the same `(task_id, slug)` **never creates a duplicate line** in `entries.jsonl`.
- Instead, `LessonStore.record()` increments `occurrences`, refreshes `updated_at`, merges `tags`, and updates `summary` / `rule` in place via an atomic file swap.

---

## Retention & Privacy Policy

1. **Seed exemption:** Entries with `event == "seed"` are never expired automatically.
2. **Age window:** Regular entries (`failure`, `retry`, `merge`, `review_fix`) are retained for **180 days** from `updated_at`.
3. **Capacity cap:** `entries.jsonl` is capped at **200 entries** via `LessonStore.prune()` (oldest non-seed entries pruned first during Friday `/retro`).
4. **R16 Privacy Hygiene (Hard Gate):** `LessonStore.record()` rejects any lesson containing local absolute user paths, emails, API-key shapes, or private folder names before touching disk. Use repo-relative POSIX paths only and run `node scripts/privacy-scan.mjs _board/lessons`.
