# Task Brief — `SDT-DATA-001`: Data Contracts (JSON Schema → Zod + Pydantic)

- **Task ID:** `SDT-DATA-001` · **Milestone:** `SDT-M1` · **Agent:** `claude` (high tier: contracts are never down-tiered)
- **Prerequisite:** `SDT-OPS-003` merged
- **Allowed `touches`:** `packages/world-data/schema/`, `packages/world-data/generated/`

---

## Goal
One hand-written source of truth for every shared data shape ([ADR-004](../10-ARCHITECTURE-DECISIONS.md), `AGENTS.md` R20). Everything else is generated, so `apps/world` (TypeScript) and `services/jarvis-core` (Python) can never drift apart.

## Schemas (JSON Schema draft 2020-12, one file each)
`biography`, `repo` (+ `repo-list`), `skills`, `goals`, `decision-ledger`, `prediction-receipt`, `world-state`, `agent-telemetry`, `vault-door`, `repo-curation`, `repo-graph`, `machine-events` (ADR-012 fields), `agent-recipe` (ADR-013), `harness-registry` (ADR-011).

## Steps
1. Write the schemas with `$id`, `title`, descriptions, `additionalProperties: false`, and one valid + one invalid example each under `schema/examples/`.
2. Codegen: Zod via `json-schema-to-zod`, Pydantic v2 via `datamodel-code-generator`, written to `generated/ts/` and `generated/py/` with a "do not edit" header.
3. `npm run -w packages/world-data codegen` regenerates; `codegen:check` fails if generated files are stale.
4. Round-trip tests: every example validates (or fails) the same way in Zod and Pydantic.

## Done when
Codegen check passes in CI; round-trip tests pass in both languages; no hand edits in `generated/`.
