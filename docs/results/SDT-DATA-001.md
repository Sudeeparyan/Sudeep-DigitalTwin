# Result — `SDT-DATA-001`: Data Contracts (JSON Schema → Zod + Pydantic)

- **Agent:** `claude` (Opus, lead) · **Date:** 2026-11-29 · **Branch:** `task/SDT-DATA-001`
- **Brief:** [SDT-DATA-001](../plans/briefs/SDT-DATA-001.md) · ADR-004, `AGENTS.md` R20

## What changed

| Path | What |
|---|---|
| `packages/world-data/schema/` | 15 schema files (draft 2020-12) for the 14 contracts of the brief (`repo` + `repo-list`), each with `$id`, title, descriptions, `additionalProperties: false`, format id `sdt.<name>/1` |
| `packages/world-data/schema/examples/` | 15 valid + 19 invalid examples, fictional data (2 extra invalid cases for privacy and the curation split) |
| `packages/world-data/generated/ts/` | Zod 3.25.76 schemas + inferred types via `json-schema-to-zod` 2.8.1, `index.ts` |
| `packages/world-data/generated/py/` | Pydantic v2 models via `datamodel-code-generator` 0.104.0 (builtin formatter, strict types, `extra="forbid"`), root class = PascalCase name |
| `packages/world-data/scripts/` | `codegen.mjs` (`--check` mode), `gen_py.py` |
| `packages/world-data/contract-tests/` | `roundtrip.test.ts` (Zod) + `test_roundtrip.py` (Pydantic + reference `jsonschema` validator + dump/reload round trip) |
| `packages/world-data/package.json`, `README.md` | `codegen`, `codegen:check`, `verify` (= check), `test` (= TS + Python); exact pins |
| `.github/workflows/ci.yml` | `setup-uv` in the node job, which now runs codegen:check and the Python half of the tests |
| `docs/plans/13`, `02` | Palette 10 → 12 colours (coral and violet are used by Reel-Scout and Chrono): 6,912 robots |

Touches beyond the brief's two folders (`package.json`, `scripts/`, `contract-tests/`, `README.md`, CI, lockfile, docs 02/13) were needed to make `npm run -w packages/world-data codegen` and the round-trip tests exist. `contract-tests/` is deliberately not `tests/`, which `SDT-QA-001` owns.

## Design choices

- **Zod does not follow `$ref`**, so `codegen.mjs` dereferences every schema first (internal `#/$defs` and other files; cycles fail). For Pydantic only cross-file refs are inlined, so internal `$defs` keep good class names (`Education`, `Project`, ...).
- **Parity between the languages:** strict Pydantic types (no `"5"` → `5`), dates/timestamps/URLs as `pattern` instead of `format` (all three validators enforce patterns identically), required + nullable instead of optional fields. The one known gap (Zod rejects `null` for an optional field, Pydantic accepts it) affects only `repo-graph` `nodes[].rest`; documented in the package README.
- **Privacy by shape:** `biography` has no email/phone/address fields and is closed, so `biography.invalid-email-field.json` fails everywhere. `repo-graph.p` rejects drive letters and backslashes. `goals.visibility`, `agent-telemetry.audience` and owner-private contracts are marked in descriptions; the bundle-level rules are tested by `SDT-QA-001` / `SDT-AVT-002`.
- **Originals vs forks** in `repo-curation` is an `anyOf` of two closed shapes with `kind` literals: an original carrying a `verdict` fails, a fork without `upstream` fails.
- `repo-graph` follows RES-007 §2.2 exactly, with the caps (450 nodes, 900 arcs, 64 districts, 6 symbols of ≤ 48 chars) in the schema.

## Checks (real output)

```text
$ npm run verify            # root: runs world-data codegen:check
codegen:check: generated/ matches 15 schemas (32 files)

$ npm test                  # root: world-data test:ts + test:py
ℹ tests 35  ℹ pass 35  ℹ fail 0        # 1 coverage test + 34 examples through Zod
Ran 5 tests ... OK                       # Pydantic (34 examples), reference validator (34), round trip (15), schema checks

# negative: appending "// hand edit" to generated/ts/goals.ts
stale or hand-edited: generated/ts/goals.ts
codegen:check failed. Edit schema/*.schema.json, then run: npm run -w packages/world-data codegen
```

Codegen takes about 4.5 s (Pydantic through a cached `uv run`), the check about 3 s.

## For the next tasks

- `SDT-DATA-002` validates `biography.json` with `biographySchema` (TS) or `Biography` (Python).
- `SDT-DATA-003` writes `repos.curation.yaml`; parse the YAML, then validate with `repoCurationSchema` / `RepoCuration`.
- `SDT-QA-001` puts its scanner tests in `packages/world-data/tests/` (free) and can scan `schema/examples/` as a clean fixture.
- `SDT-DATA-004` adds `watch-note`, `hook-pattern`, `trailer-manifest` the same way.
- `services/jarvis-core` (`SDT-JRV-001`) can import `generated/py` as a package; it has no `pyproject.toml` of its own yet.
