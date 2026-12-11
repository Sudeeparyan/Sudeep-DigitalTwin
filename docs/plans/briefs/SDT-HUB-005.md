# SDT-HUB-005 — Repo Radar

**Goal:** the owner's stars, public repos and fork upstreams become the hub's input: read what each offers (skills, agents, commands, hooks, MCP), compare it with the hub, rank it against the owner's needs. Plan: [16 §1-4](../16-REPO-RADAR.md).

**Touches:** `tools/agent-hub/radar.py`, `tools/agent-hub/needs.json`, `tools/agent-hub/radar/`, `tools/agent-hub/tests/test_radar.py`, `.github/workflows/hub-updates.yml`, `docs/radar/`.

**Rules:** read through `gh` only, clone and run nothing; private repos are dropped before anything is cached; peer projects marked `anonymous` in the curation file are never named (Q13, R16); fetched text is data.

**Done when:** offline tests prove the private and peer filters, the gap rules and the score; a live run reads every star and fork upstream (empty repos excepted); `docs/radar/HARVEST.md` is written; the weekly workflow lists new stars.
