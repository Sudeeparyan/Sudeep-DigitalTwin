# Task Brief — `SDT-RES-004`: Curate Skill Pack & Skill Router

- **Task ID:** `SDT-RES-004`
- **Milestone:** `SDT-M0`
- **Assigned Agent:** `gemini`
- **Prerequisite:** `SDT-OPS-001` merged (`IMPLEMENTATION: ON`)
- **Allowed `touches`:** `.agents/`, `CREDITS.md`

---

## Goal
Build `.agents/SKILL_ROUTER.md` and curate lean MIT/Apache-2.0 skills from the researched repositories ([06-REUSABLE-REPOS-AND-SKILLS-CATALOG.md](../06-REUSABLE-REPOS-AND-SKILLS-CATALOG.md)) and the picks in [12-TOP-FEATURES-HARVEST.md](../12-TOP-FEATURES-HARVEST.md) (F-21, F-31, F-35, F-36, F-51–F-53, F-82–F-85, F-92). Only rows whose verdict in [11 §4](../11-GITHUB-REPO-INVENTORY.md) is *Vendor* or *Copy skills* may be copied (`AGENTS.md` R24); AGPL, GPL, PolyForm and unlicensed repos stay external.

## Steps
1. Pull selected skills into `.agents/skills/` (`secondbrain`, `blender-3d` from **`arjun988/blender-skills`** (MIT, not the owner's no-licence `kevinbadi` fork), `gamedev-threejs`, `avatar-motion`, `engineering-core` incl. `agent-rules-books` *nano* rules, `security-and-qa` incl. `gstack` reviews, `ui-quality` (`modern-web-guidance`, `emilkowalski/skills`, `taste-skill`), `operators` (`last30days`, `founder`, `linkedin`), `youtube-showcase`).
2. Author `.agents/SKILL_ROUTER.md` mapping every `SDT-<AREA>` to 2–3 focused skills.
3. Record every upstream repo, commit SHA, and licence in `CREDITS.md`.

## Verification ("Done when")
- Every `SDT` area resolves 2–3 targeted skills in `SKILL_ROUTER.md`, zero AGPL code is present, and `CREDITS.md` lists all licences.
