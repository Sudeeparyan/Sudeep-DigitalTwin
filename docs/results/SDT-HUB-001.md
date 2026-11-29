# Result — `SDT-HUB-001`: Agent Hub v1

- **Agent:** `claude` (lead, running on Sonnet 5.5 after the owner's `/model` switch) · **Date:** 2026-11-29 · **Branch:** `task/SDT-HUB-001`
- **Design:** [15](../plans/15-AGENT-HUB.md) · ADR-016 · `AGENTS.md` R26 · browse: [AGENT_HUB.md](../AGENT_HUB.md)

## What changed

| Path | What |
|---|---|
| `.agents/skills/…/blender-director`, `…/sdt-ship` | Fixed the two skills that no tool could load (upstream duplicate `role` key; our unquoted colon) |
| 88 `LICENSE`/`NOTICE` files | A byte-identical copy of the pack licence inside every upstream skill folder (CREDITS.md updated) |
| `watch`, `brag-slim`, 4 `sdt-*` | `metadata.internal: true`: hidden from outside discovery by the CLI |
| `tools/agent-hub/` | `hub.py` (`audit`, `build [--check]`, `search`, `show`, `robot`, `cli-check`; PEP 723, so `uv run` works alone), `packs.json` (provenance), `agents.json` (13 robot loadouts), 19 tests |
| `packages/world-data/schema/agent-hub.schema.json` + examples + generated | Contract `sdt.agent-hub/1`; the committed catalog is validated by the Zod and Pydantic contract tests |
| `packages/world-data/agent-hub/catalog.json`, `docs/AGENT_HUB.md` | Generated from git-tracked files only |
| `.github/workflows/ci.yml` | The `skills` job now also runs the hub tests, audit, catalog freshness and the live CLI conformance check (telemetry off) |
| `.agents/SKILL_ROUTER.md` | `HUB` area; pointer to the catalog |

## Checks (real output)

```text
$ uv run tools/agent-hub/hub.py audit
ok: 93 skills, 13 robots; frontmatter, names, licences, router, loadouts, no hooks/binaries

$ uv run tools/agent-hub/hub.py cli-check          # skills@1.9.1, DISABLE_TELEMETRY=1
cli-check with internal skills: skills@1.9.1 lists exactly the 93 catalog skills
cli-check as outsiders see it: skills@1.9.1 lists exactly the 87 catalog skills

$ python -m unittest discover -s tools/agent-hub/tests     -> Ran 19 tests OK
$ npm test          -> contract 52/52 TS, 8 + 9 Python, scan 58/58, biography 16/16
$ npm run verify    -> codegen:check: generated/ matches 19 schemas (40 files)
```

Before the fixes, the same CLI listed 91 of 93 and printed `SKILLS_SKILL_SKIPPED` for `blender-director` and `sdt-ship`; the new tests reproduce both failures.

**Catalog numbers:** 93 skills in 9 packs; 48 carried by at least one robot; 21 not portable (sibling-file references); 13 with helper scripts; 1 whose docs mention global installs (`last30days` setup text); 6 internal.

**`skills use`** (hand a skill to an agent without installing) was tried with `tdd`: it prints the skill as a prompt and writes nothing into the repo.

## Not in v1 (next tasks)

- Intake gate for outside skills and weekly update checks: `SDT-HUB-002`.
- Agent definition files (including the missing `.claude/agents/sonnet-worker.md` that `CLAUDE.md` names) and Jarvis loadout dispatch: `SDT-HUB-003`.
- 2D `/hub` page and the in-world skill wall: `SDT-HUB-004`.
- The repo has no licence file, so skills written for it are public to read but not licensed for reuse (relevant to `Q20`).
