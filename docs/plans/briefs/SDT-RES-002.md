# Task Brief — `SDT-RES-002`: Verify `billion-context` CLI & Sidecar Integration

- **Task ID:** `SDT-RES-002`
- **Milestone:** `SDT-M0`
- **Assigned Agent:** `gemini`
- **Prerequisite:** `SDT-OPS-002` merged (`IMPLEMENTATION: ON`)
- **Allowed `touches`:** `docs/research/RES-002-billion-context.md`

---

## Goal
Verify `vendor/billion-context` (`bili`, `bili-proxy`, and exports `./client`, `./server`, `./dsh`) in a scratch directory outside the repo to define exact wiring for (a) CLI developer desks and (b) the `jarvis-core` sidecar.

## Steps
1. Inspect `vendor/billion-context/package.json` and docs; test `bili` / `bili-proxy` startup in an isolated scratch folder outside the repo.
2. Document exact CLI hook setup for `claude` and `gemini` desks and the local HTTP/stdio sidecar contract for Python `jarvis-core`.

## Verification ("Done when")
- `docs/research/RES-002-billion-context.md` contains tested command lines and the recommended sidecar integration pattern.
