# Result — `SDT-DATA-004`: Video Contracts (`WatchNote`, `HookPattern`, `TrailerManifest`)

- **Agent:** `claude` (Opus, lead) · **Date:** 2026-11-29 · **Branch:** `task/SDT-DATA-004`
- **Design:** [14 §4.3, §5.4–5.5, §7](../plans/14-VIDEO-MEMORY-AND-BRAG-STUDIO.md) · ADR-004, ADR-015, R20, R25

## What changed

| Path | What |
|---|---|
| `packages/world-data/schema/watch-note.schema.json` | Frontmatter of a staged `/watch` note: SecondBrain's 6 fields + 11 watch fields, `hero_frames` ≤ 6 named `hero-NN.webp/jpg`, `video_id` in the forms `download.video_id_for` produces |
| `packages/world-data/schema/hook-pattern.schema.json` | One Hook Library entry: pattern enum + numbers (first cut, words in 3 s, cuts/min, shot length, text on screen), a ≤ 300-char note in the owner's words, and the vault path of the source note. No quote or transcript field |
| `packages/world-data/schema/trailer-manifest.schema.json` | `trailers.json`: each trailer must have all five §5.4 gates `const: true`, a poster ≤ 120 KB under `trailers/`, a video URL that is a release asset of this repo (tag `trailers-YYYY.MM`), and credits under the gate-4 licences only |
| `schema/examples/` | 3 valid + 9 invalid examples (7 hero frames, bad video id, unknown depth, long note, unknown pattern, unapproved, foreign URL, poster too big, GPL credit) |
| `generated/ts`, `generated/py` | Regenerated: 18 schemas |
| `contract-tests/test_watch_note_contract.py` | Runs the **real** `report.py` + `vault.py` of the watch skill (YouTube skim note; local note with 8 frames → ≤ 6 heroes), parses the frontmatter as YAML and validates it with Pydantic and `jsonschema` |
| `.claude/skills/watch/scripts/report.py` (+ test) | **Bug fix found by that test** (below) |
| `packages/world-data/package.json` | `test:py` also loads `pyyaml==6.0.3` |
| `TASKS.md` | Row path: `schema/` (flat; codegen reads only that folder), not `schema/video/` |

## Bug found and fixed

`report.py` wrote `duration: 12:34` unquoted. YAML 1.1 readers (PyYAML, which `services/jarvis-core` will use) read that as the base-60 integer **754**, not a string. Durations starting with `0` (such as `00:19` in the live test of `SDT-OPS-008`) escape the base-60 rule, which is why the earlier live check did not show it. `_yaml_scalar` now quotes any number- or time-shaped value, and `duration` goes through it; three new assertions cover `12:34`, `1:02:03` and `42`.

## Checks (real output)

```text
$ npm run -w packages/world-data codegen
codegen: 18 schemas -> generated/ts (Zod) + generated/py (Pydantic v2)

$ npm run -w packages/world-data test
ℹ tests 47  ℹ pass 47  ℹ fail 0      # Zod: coverage + 46 examples
Ran 7 tests ... OK                     # Pydantic + jsonschema on 46 examples, round trip, schema checks, 2 live watch-note checks

$ python -m unittest discover -s .claude/skills/watch/scripts/tests   -> OK
$ python tools/skills/check.py                                         -> ok (report.py is an adapted file; no hash to update)
```

Before the fix, the watch-note contract test failed with `duration: Input should be a valid string [input_value=754, input_type=int]`.
