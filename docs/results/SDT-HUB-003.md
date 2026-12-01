# Result — `SDT-HUB-003`: Builder Agent Definitions + Jarvis Loadout Dispatch

- **Task ID:** `SDT-HUB-003` · **Branch:** `task/SDT-HUB-003` · **Date:** 2026-12-01
- **Design:** [15-AGENT-HUB.md](../plans/15-AGENT-HUB.md) (§7) · ADR-006, ADR-016 · `AGENTS.md` R13, R16, R20, R21, R22, R26

## What changed

| Path | Summary |
|---|---|
| `.claude/agents/sonnet-worker.md` | Mid-tier parallel builder definition (`model: sonnet`, `Sonnet-Unit`) with clean YAML frontmatter, catalog loadout (`tdd`, `implement`, `sdt-qa`, `sdt-ship`, `modern-web-guidance`), routine, and guardrails; zero hooks, binaries, or global-install instructions. |
| `.claude/agents/haiku-worker.md` | Low-tier mechanical builder definition (`model: haiku`, `Haiku-Unit`, `tier:low`) with strict recipe-only execution scope, escalation rules, and zero hooks/binaries. |
| `services/jarvis-core/app/agents/__init__.py` | Package marker for `app.agents`. |
| `services/jarvis-core/app/agents/loadouts/loader.py` | Pure domain loadout loader reading `packages/world-data/agent-hub/catalog.json` (`sdt.agent-hub/1`): resolves all 13 robots' exact skill loadouts, builds and validates R26-compliant `npx skills@1.9.1 use . --skill <name>` commands (`DISABLE_TELEMETRY=1`, `DO_NOT_TRACK=1`, project-scope `.` only, rejecting `-g`/`--global`/`--all`/`-y`/`--yes` and non-`use` subcommands), renders offline prompts directly from each resolved `SKILL.md` on disk (rejecting unknown robots, uncatalogued skills, missing files, and path traversal), and enforces the R22 owner-only gate (`DispatchRefusedError` / `TierRefused`) when dispatching subscription-backed builders (`claude`, `sonnet`, `gemini`) or subscription CLI tiers (`claude_cli`, `antigravity_cli`). |
| `services/jarvis-core/app/agents/loadouts/__init__.py` | Public exports for the loadout resolution and dispatch module. |
| `services/jarvis-core/tests/test_loadouts.py` | 32 offline pytest cases covering exact catalog skill resolution across all 13 robots, offline `render_loadout_prompt`, R26 command/env enforcement, R22 owner-only dispatch refusal vs owner approval, offline `run_skill_use` telemetry enforcement, error handling for unknown robots/skills/missing files/traversal, and frontmatter validation of both builder agent definitions. |

## Verification (real outputs)

```text
$ pytest services/jarvis-core/tests/test_loadouts.py -v
32 passed in 0.62s

$ pytest services/jarvis-core/tests -q
155 passed, 88 warnings in 61.22s

$ python tools/agent-hub/hub.py audit
ok: 94 skills, 13 robots; frontmatter, names, licences, router, loadouts, no hooks/binaries

$ python tools/agent-hub/hub.py build --check
up to date: 94 skills, 13 robots

$ python -m unittest discover -s tools/agent-hub/tests
Ran 43 tests in 7.211s
OK

$ node scripts/privacy-scan.mjs .claude/agents/sonnet-worker.md .claude/agents/haiku-worker.md services/jarvis-core/app/agents/__init__.py services/jarvis-core/app/agents/loadouts/__init__.py services/jarvis-core/app/agents/loadouts/loader.py services/jarvis-core/tests/test_loadouts.py docs/results/SDT-HUB-003.md
privacy-scan: PASS, 7 file(s) scanned in .claude/agents/sonnet-worker.md, .claude/agents/haiku-worker.md, services/jarvis-core/app/agents/__init__.py, services/jarvis-core/app/agents/loadouts/__init__.py, services/jarvis-core/app/agents/loadouts/loader.py, services/jarvis-core/tests/test_loadouts.py, docs/results/SDT-HUB-003.md, 0 findings, 0 allowlisted.
```

## Notes

- Shared catalog metadata files (`tools/agent-hub/agents.json`, `packages/world-data/agent-hub/catalog.json`, `docs/AGENT_HUB.md`) were intentionally left untouched per task scope; once merged, the Coordinator may optionally link `sonnet`'s `definition` field to `.claude/agents/sonnet-worker.md` and rebuild the catalog.
