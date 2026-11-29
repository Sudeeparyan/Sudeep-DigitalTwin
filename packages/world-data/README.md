# `@sdt/world-data` — data contracts

One hand-written source of truth for every data shape shared by `apps/world` (TypeScript) and `services/jarvis-core` (Python) ([ADR-004](../../docs/plans/10-ARCHITECTURE-DECISIONS.md), `AGENTS.md` R20).

| Folder | What | Edited by hand? |
|---|---|---|
| `schema/*.schema.json` | JSON Schema draft 2020-12, one file per contract | **Yes, only here** |
| `schema/examples/` | `<name>.valid.json` and `<name>.invalid-<why>.json` per schema (fictional data) | Yes |
| `generated/ts/` | Zod schemas + types (`json-schema-to-zod` 2.8.1, `zod` 3.25.76) | **Never** |
| `generated/py/` | Pydantic v2 models (`datamodel-code-generator` 0.104.0, builtin formatter, strict types) | **Never** |
| `contract-tests/` | Round-trip tests: every example passes or fails as its name says, in Zod, Pydantic and a reference validator | Yes |
| `scripts/` | `codegen.mjs` (both generators), `gen_py.py` (Python half) | Yes |

## Commands

```bash
npm run -w packages/world-data codegen        # after editing a schema: regenerate both languages
npm run -w packages/world-data codegen:check  # fails if generated/ is stale or hand-edited (CI runs it via `npm run verify`)
npm run -w packages/world-data test           # round-trip tests: test:ts (node --test) + test:py (uv run)
```

Needs Node 24 and `uv` (the Python generator and tests run through `uv run --no-project --with ...`; nothing is installed globally).

## Contracts

| Schema | Format id | Used by |
|---|---|---|
| `biography` | `sdt.biography/1` | Career Odyssey, `/portfolio` (`SDT-DATA-002`) — no email/phone/address fields exist |
| `repo`, `repo-list` | `sdt.repo-list/1` | Repo islands (`SDT-REPO-001`) |
| `repo-curation` | `sdt.repo-curation/1` | Doc 11 columns as data (`SDT-DATA-003`); originals vs forks via `anyOf` |
| `repo-graph` | `sdt.repo-graph/1` | Lite Labs (`SDT-REPO-002`, format from RES-007) |
| `skills` | `sdt.skills/1` | Skill Forge |
| `goals` | `sdt.goals/1` | Future Horizon; `visibility: owner` goals never go public |
| `decision-ledger` | `sdt.decision-ledger/1` | Mistake Shield (owner-private) |
| `prediction-receipt` | `sdt.prediction-receipt/1` | Simulations + Brier review (owner-private) |
| `world-state` | `sdt.world-state/1` | Public snapshot at world load |
| `agent-telemetry` | `sdt.agent-telemetry/1` | Robot crew; `audience: public` must carry no task titles |
| `vault-door` | `sdt.vault-door/1` | Doors, vaults and secrets (placement and rules only) |
| `machine-events` | `sdt.machine-events/1` | Machine rooms, Chrono-Mirror, devlogs (ADR-012) |
| `agent-recipe` | `sdt.agent-recipe/1` | Robot Factory (ADR-013) |
| `harness-registry` | `sdt.harness-registry/1` | Improvement loop (ADR-011) |
| `watch-note` | (frontmatter, no format id) | `/watch` notes in the private vault; `contract-tests/test_watch_note_contract.py` runs the real skill against it |
| `hook-pattern` | (item, no format id) | Hook Library entries: patterns and numbers only (owner-private) |
| `trailer-manifest` | `sdt.trailer-manifest/1` | `trailers.json`; every listed trailer has all 5 gates `true` and a release-asset URL of this repo |

## Rules for schema authors

- Every object has `additionalProperties: false`; every top-level document has `schema: "sdt.<name>/1"` (item and frontmatter schemas such as `repo`, `watch-note`, `hook-pattern` do not).
- Prefer **required + nullable** (`"type": ["string", "null"]`) over optional fields: Zod rejects `null` for an optional field while Pydantic accepts it, so optional fields are the one place the two languages can disagree.
- Dates, timestamps and URLs use `pattern`, not `format`, so all three validators enforce them the same way.
- No `$ref` cycles. A schema referenced from another file must not have its own `$defs` (codegen fails loudly).
- Changing a field is a contract change: bump the format id (`/2`) when existing data would stop validating.
- Add a valid and an invalid example for anything new, then `codegen` and `test`.
