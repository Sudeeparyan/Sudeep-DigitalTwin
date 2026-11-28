# Task Brief — `SDT-RES-005`: Evaluate 3 Avatar Photo-Likeness Pipelines

- **Task ID:** `SDT-RES-005`
- **Milestone:** `SDT-M0`
- **Assigned Agent:** `gemini`
- **Prerequisite:** `IMPLEMENTATION: ON`
- **Allowed `touches`:** `docs/research/RES-005-avatar-likeness.md`

---

## Goal
Compare the five photo-to-3D likeness pipelines (three from round 1, two added in round 2) defined in [02-AVATAR-AND-AI-ROBOT-CREW.md](../02-AVATAR-AND-AI-ROBOT-CREW.md#3-likeness-pipelines-evaluated-in-sdt-res-005-owner-picks-in-q1) so the owner can choose cleanly in `Q1`.

## Steps
1. Evaluate Pipeline A (Blender MCP `generate_3d` + retopo/VRM rig), Pipeline B (CC0 base humanoid + photo-projected face texture + facial sculpt), Pipeline C (owner-commissioned/authored sculpt), **Pipeline D** (multi-photo → 3D service such as Meshy, the approach of the owner's `kevinbadi/blender-skills` fork; photos leave the machine, so record the service's data terms) and **Pipeline E** (an own pipeline modelled on the owner's `3d-car` repo, photos stay local).
   - Use the reference-match loop from `arjun988/blender-skills` (MIT) for every pipeline's cleanup pass.
2. Score each on likeness quality, engineering/art effort, licence risk, and mobile LOD fit (`<= 6.5k`–`30k` tris).

## Verification ("Done when")
- `docs/research/RES-005-avatar-likeness.md` delivers a clear comparison table and concrete recommendation for `Q1`.
