# SDT-HUB-007 — First star harvest

**Goal:** choose the best of the owner's stars and repos by reading them, queue the copyable skills for the owner, write our own skills for the ideas that cannot be copied, and prepare AI_Video_Generator to take its inputs from the hub. Plan: [16 §7-8](../16-REPO-RADAR.md).

**Touches:** `docs/plans/16-REPO-RADAR.md`, `tools/agent-hub/radar/picks.json`, `.agents/skills/video-studio/`, `.agents/skills/harness/`, `.agents/skills/agent-hub/repo-radar/`, `.agents/SKILL_ROUTER.md`, `tools/agent-hub/packs.json`, `tools/agent-hub/agents.json`, `CREDITS.md`.

**Done when:** every adopt pick reaches "needs owner approval" with each accepted hit read and explained; `hub.py audit` and `build --check` are green. Owner steps: approve the batch with one code; decide whether AI_Video_Generator restarts, after which the lead installs the video kit there and makes a first video with `video-studio`.
