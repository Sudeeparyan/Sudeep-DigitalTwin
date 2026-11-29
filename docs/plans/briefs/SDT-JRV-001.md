# Task Brief — `SDT-JRV-001`: `jarvis-core` on OpenJarvis + 4-Tier Router, Owner Gate, Daily Cap

- **Task ID:** `SDT-JRV-001` · **Milestone:** `SDT-M1` · **Agent:** `claude` (high tier)
- **Depends:** `SDT-RES-001` (done). `SDT-RES-003` is split (owner asked on 2026-11-29 to start the Jarvis brain now):
  the **Claude CLI half** is done inside this task, because `claude.exe` ships with the Claude Code extension on this PC;
  the **Antigravity half** stays with `SDT-RES-003` (`gemini`, after `SDT-OWN-001`), since `agy` is not installed.
- **Touches:** `services/jarvis-core/`, root `pyproject.toml` (pytest paths), `uv.lock`, `docs/results/SDT-JRV-001.md`
- **Design:** [04 §2, §9](../04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md), [ADR-006](../10-ARCHITECTURE-DECISIONS.md),
  [RES-001 §0, §2.A, §3, §5](../../research/RES-001-openjarvis-map.md); rules R16, R18, R22, R23

## Goal

The service skeleton every later Jarvis task builds on: a Python package that **extends** OpenJarvis (registers its own
engines, then calls `create_app`), and a router that sends each request to the right tier and fails over safely.

## Steps

1. `services/jarvis-core` package (Python 3.12) with an editable dependency on `vendor/OpenJarvis[server]`; state lives
   in a Jarvis home **outside the repo** (refuse a home inside it); `OPENJARVIS_HOME` points inside that home.
2. Tier engines as OpenJarvis `InferenceEngine` subclasses: Tier 1 OpenJarvis `OllamaEngine`; Tier 2 Claude CLI bridge
   (`-p --output-format stream-json --verbose`, `--restricted --tools "" --strict-mcp-config`, prompt on stdin, run in
   the Jarvis home, `ANTHROPIC_API_KEY` removed so it uses the subscription, never a paid key); Tier 3 Antigravity CLI
   bridge on the documented flags (health false while `agy` is missing); Tier 4 cloud only through the daily cap.
3. `HybridRouterEngine`: policies (`quick`, `deep`, `research`, `background`), failover on quota or outage, per-tier
   breaker with the reset time the CLI reports, pinned with `engine_instance` so OpenJarvis never substitutes a cloud
   engine on its own.
4. Owner gate: Tiers 2–3 only for an owner caller; a call without a caller (any OpenJarvis built-in route) counts as a
   visitor. Until `SDT-PRV-001` brings passkeys, the owner proves it with a random token kept in the Jarvis home, sent
   as `Authorization: Bearer`, from loopback only. Every `/v1` route needs the token.
5. Daily spend ledger (SQLite in the Jarvis home, day in `Europe/Dublin`): Tier 4 is refused before dispatch when the
   estimate would pass the owner's cap (default 0, so Tier 4 is off).
6. API under `/v1/jarvis/`: `status`, `ask`.

## Done when

- `pytest` covers failover, the breaker reset, the daily cap (including concurrent spenders and the day boundary), the
  owner gate (API and engine level), "local down + cloud key present + cap 0 → no cloud call", and the CLI bridges
  against recorded output.
- A live smoke per tier is in `docs/results/SDT-JRV-001.md` with real output: Tier 2 for real; Tiers 1, 3 and 4 show
  their real refusal on this PC (no Ollama, no `agy`, cap 0) until the owner installs or enables them.
