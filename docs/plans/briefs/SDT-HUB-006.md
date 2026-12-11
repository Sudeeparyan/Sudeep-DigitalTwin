# SDT-HUB-006 — Intake batches and project installs

**Goal:** many picked skills reach the owner as one batch with one code, and any project can take hub skills at project scope with a record of where each came from. Plan: [16 §5-6](../16-REPO-RADAR.md). High tier: supply chain (R26).

**Touches:** `tools/agent-hub/intake.py`, `tools/agent-hub/install.py`, `tools/agent-hub/hub.py`, `tools/agent-hub/tests/test_intake.py`, `tools/agent-hub/tests/test_install.py`, `tools/agent-hub/tests/test_hub.py`.

**Done when:** tests prove: a wrong code, an agent run and one changed item each adopt nothing; mirrored skills need a path; nested skills are kept apart; NOTICE travels; accepted hits show their full line and cannot cover secrets, hidden text or a second match; a disguised executable is refused while real media passes; installs refuse non-projects, the hub, the home folder and `~/.claude`, never overwrite a project's own or hand-edited skill, and write `hub-lock.json` and `HUB_INPUTS.md`. A real install into a scratch project succeeds and `--check` reports it in step.
