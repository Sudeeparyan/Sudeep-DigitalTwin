# SDT-DATA-003 — Repo curation file from doc 11

Lane: `lane/sonnet4/SDT-DATA-003` (based on `main` 4918e87). Touches: `packages/world-data/curation/` only.

## What was built

- `packages/world-data/curation/repos.curation.yaml`: `schema: sdt.repo-curation/1`, `entries: [...]`, one entry per repo row in doc 11 §3 (originals) and §4 (forks).
- `packages/world-data/curation/test_curation.py`: validates the YAML with the generated Pydantic model `RepoCuration`, and parses the repo names, flagships and groups from doc 11 itself so the data and the doc cannot drift.
- No schema, generated file or `package.json` was touched.

## Count against the brief

The brief says 219. Doc 11's tables list **221** repos: 97 originals (matches the doc) and **124 forks** (the doc's text says 122). The difference is +2: `claude-watch` and `brag` are in the group 6 table and marked "forked 2026-11-28, after the snapshot". The doc's 122 and its "88" for groups 1–9 exclude those two. Per the brief, nothing was padded or dropped; both are included because they are listed in §4.

## Counts (from the YAML)

| Group | Originals | Forks |
|---|---:|---:|
| A / 1 | 4 | 2 |
| B / 2 | 24 | 9 |
| C / 3 | 5 | 25 |
| D / 4 | 16 | 12 |
| E / 5 | 5 | 8 |
| F / 6 | 34 | 12 |
| G / 7 | 9 | 11 |
| 8 | | 6 |
| 9 | | 5 |
| 10 | | 34 |
| **Total** | **97** | **124** |

- Total entries: **221**
- Flagships: **12** (exactly the §6 table: AI_Academy, DSA, DSW-Local-RAG, GRASP, ICARE, SecondBrain, Sudeep_final_submission, TRACE, UniFund-Cityupstart, accessibility-auditor, template-resume-automation, thesis-project)
- Anonymous: **14** = 12 originals + 2 forks (see judgment calls)
- Verdicts (forks): learn 68 · copy-skills 14 · pattern 14 · tool 10 · skip 7 · adopt 6 · external 3 · vendor 2 (= 124)

## Test output

```
$ uv run --no-project --with pyyaml==6.0.3 --with pydantic==2.14.4 python -m unittest discover -s packages/world-data/curation -v
test_anonymous_entries_have_no_personal_names_in_captions (test_curation.TestRepoCuration.test_anonymous_entries_have_no_personal_names_in_captions) ... ok
test_counts_are_reported (test_curation.TestRepoCuration.test_counts_are_reported) ... ok
test_flagships_are_the_twelve_labs (test_curation.TestRepoCuration.test_flagships_are_the_twelve_labs) ... ok
test_kinds_match_doc_sections (test_curation.TestRepoCuration.test_kinds_match_doc_sections) ... ok
test_no_duplicate_names (test_curation.TestRepoCuration.test_no_duplicate_names) ... ok
test_one_entry_per_doc_repo (test_curation.TestRepoCuration.test_one_entry_per_doc_repo) ... ok
test_original_with_verdict_fails (test_curation.TestRepoCuration.test_original_with_verdict_fails) ... ok
test_schema_valid (test_curation.TestRepoCuration.test_schema_valid) ... ok
test_unknown_verdict_fails (test_curation.TestRepoCuration.test_unknown_verdict_fails) ... ok

----------------------------------------------------------------------
Ran 9 tests in 0.226s

OK

originals=97 forks=124 total=221
```

## Judgment calls (for the lead to review)

1. **Verdict mapping.** Doc 11 uses verdict words outside the schema enum. Mapped as: `Reference`, `Reference only`, `Research`, `Research (licence per component)`, `Keep in reserve`, `Learn` → `learn` (68 entries in total). `Research → adopt` (Soup) → `adopt`. `Use library`, `Use servers`, `Use detector in CI`, `Tool, check licence`, `Tool only` → `tool`. `Copy`, `Copy per-skill licence`, `Copy skill(s)` → `copy-skills`. `Pattern + selective copy` → `pattern`. Each YAML entry keeps the original doc 11 verdict text as a trailing comment (`# doc 11: ...`). The `Keep in reserve` items (godot-mcp, opencode) are the least certain.
2. **Place for forks with an em dash.** 15 forks have "—" under "Where in the Digital Twin". Used the doc 11 §7 wording: `Outer Research Radar ring (group N sector)`.
3. **Top feature.** Doc 11 has no "top feature" column for forks, so `What it gives you` is used. For originals, 64 entries have an em dash in "Top feature to harvest"; these are stored as an empty string, not as "—".
4. **Anonymous (H6).** Set `true` for the 9 peer projects named in doc 11 (Vinay, Diwaker_ML, Masthan, Mukesh, Prabha, Prabha_Final, Pradeep, Sudeep_Chatbot, Sudeep_Markdown); also for the 3 `ai-email-classification-Sudeep-Masthan-CA-1*` originals, whose repo names carry a peer's name (H6 wording: "carry another person's name in the repo name"). The forks `Pradeep-FNSPID_Financial_News_Dataset` and `pradeep-MarketInsight` also carry a peer's first name, so they are `true` too. Doc 11 §5 H6 counts "around 10" originals, so the 12 originals are above that; reversible.
5. **`name` is still the repo name** for anonymous entries (it must match doc 11). The world should not render `name` for `anonymous: true` entries.
6. **Not anonymous:** `NCI-Thesis` ("thesis workspace grouping several peer project folders") is not marked peer in doc 11, so it stays `false`.
7. **Flagships.** `AI_Academy` is flagged because §6 lists it. §6 also says the owner decides whether to replace it with `VisionIreland_DUB14`; the YAML follows the current §6 list.
8. **Private repos.** None included; doc 11 §3–§4 lists only public repos.
