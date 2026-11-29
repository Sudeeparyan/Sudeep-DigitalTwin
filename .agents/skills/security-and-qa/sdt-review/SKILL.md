---
name: sdt-review
description: Review a diff or worker branch before it is merged into Sudeep-DigitalTwin. Use when reviewing a lane/<agent>/<ID> branch, a PR, or your own changes before marking a task done. Applies gstack's pre-landing checklist and specialist lenses plus the SDT hard rules (R10-R25).
source: SDT-authored by SDT-RES-004; it reads the MIT-licensed gstack files under ../gstack/ (see ../LICENSES/)
# SDT: only works inside this repo, so the skills CLI hides it from outside discovery.
metadata:
  internal: true
---

# SDT Review

Review the change set, not the whole repo. Output a verdict (`merge`, `merge after fixes`, `reject`) and a findings list, each finding with severity, file:line, and the fix.

## Inputs
- The task brief `docs/plans/briefs/<ID>.md` (its "Done when" is the acceptance test) and the branch diff against its merge base.
- The worker's `RESULT.md`: treat every number in it as a claim to re-run, never as evidence (R19).

## Steps
1. **Scope:** list changed paths and compare them to the task's `touches`. Any path outside `touches` is a finding (R3, R10).
2. **Pass 1, critical:** read `../gstack/review/checklist.md` ("Pass 1"). Ignore items that need tools this repo does not have.
3. **Specialists (only those that apply):** `../gstack/review/specialists/` - `security.md` for auth, input, secrets; `testing.md` for test gaps; `performance.md`; `maintainability.md`; `simplification.md`; `api-contract.md` (changes to `packages/world-data/schema/*.schema.json`); `state-machines.md`; `red-team.md` for diffs over 200 lines.
4. **SDT rules sweep** (each is a finding if violated):
   - R13 domain logic is pure, not inside meshes, shaders, or camera hooks.
   - R14 any 3D zone stays under 100 draw calls.
   - R15 only Sudeep is a human avatar; every AI agent is a stylized robot.
   - R16 nothing from `private_vault/`, `private_inputs/`, `.env`, reference photos, or personal SecondBrain notes (`00-inbox`, `daily`, `people`) reaches tracked files or `apps/world/dist/`.
   - R19 / R24 every copied asset or file has a licence entry in `CREDITS.md`; no AGPL, GPL, PolyForm, or unlicensed code.
   - R20 shared data shapes change only through `packages/world-data/schema/*.schema.json`; generated Zod / Pydantic files are not hand-edited.
5. **Verify, do not trust:** run the brief's "Done when" commands yourself (`npm run verify`, `npm run shots`, `npm run privacy:scan` in `apps/world`; `pytest` in `services/jarvis-core`) when the task touches them.
6. **Report** using the severity scheme in `../gstack/review/checklist.md` ("Severity Classification"); keep INFORMATIONAL items short.

Never auto-merge. Merging is the lead's job (`git merge --no-ff`, R11).
