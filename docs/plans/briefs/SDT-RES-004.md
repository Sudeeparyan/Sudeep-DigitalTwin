# Task Brief — `SDT-RES-004`: Curate Skill Pack & Skill Router

- **Task ID:** `SDT-RES-004`
- **Milestone:** `SDT-M0`
- **Assigned Agent:** `gemini`
- **Prerequisite:** `SDT-OPS-001` merged (`IMPLEMENTATION: ON`)
- **Allowed `touches`:** `.agents/`, `CREDITS.md`

---

## Goal
Build `.agents/SKILL_ROUTER.md` and curate lean MIT/Apache-2.0 skills from the researched repositories ([06-REUSABLE-REPOS-AND-SKILLS-CATALOG.md](../06-REUSABLE-REPOS-AND-SKILLS-CATALOG.md)), keeping AGPL-3.0 `timon` strictly external.

## Steps
1. Pull selected skills into `.agents/skills/` (`secondbrain`, `blender-3d`, `gamedev-threejs`, `avatar-motion`, `engineering-core`, `security-and-qa`, `youtube-showcase`).
2. Author `.agents/SKILL_ROUTER.md` mapping every `SDT-<AREA>` to 2–3 focused skills.
3. Record every upstream repo, commit SHA, and licence in `CREDITS.md`.

## Verification ("Done when")
- Every `SDT` area resolves 2–3 targeted skills in `SKILL_ROUTER.md`, zero AGPL code is present, and `CREDITS.md` lists all licences.
