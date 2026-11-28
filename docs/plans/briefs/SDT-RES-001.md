# Task Brief — `SDT-RES-001`: Map OpenJarvis 32 Modules & Windows/Ollama Setup

- **Task ID:** `SDT-RES-001`
- **Milestone:** `SDT-M0`
- **Assigned Agent:** `gemini`
- **Prerequisite:** `SDT-OPS-002` merged (`IMPLEMENTATION: ON`)
- **Allowed `touches`:** `docs/research/RES-001-openjarvis-map.md`

---

## Goal
Inspect `vendor/OpenJarvis/src/openjarvis/` (32 module packages) and document exact extension points for `jarvis-core` plus Windows Python 3.12 + Ollama setup instructions.

## Steps
1. Audit `server`, `scheduler`, `memory`, `speech`, `mcp`, `evals`, `traces`, and `learning` inside `vendor/OpenJarvis`.
2. Map every backend requirement in [04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md](../04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md) to an OpenJarvis module or an explicit extension gap.
3. Document Ollama installation and starter model pull steps for Windows.

## Verification ("Done when")
- `docs/research/RES-001-openjarvis-map.md` maps all requirements in plan 04 and includes verified Windows + Python 3.12 + Ollama setup commands.
