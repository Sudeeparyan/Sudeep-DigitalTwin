# SDT-QA-006 — Self-Improvement Guardrails Red-Team QA

- **Task ID:** `SDT-QA-006` · **Milestone:** `SDT-M7` · **Branch:** `lane/sonnet/SDT-QA-006`
- **Deliverables:**
  - `services/jarvis-core/tests/test_improve_guardrails.py` (175 adversarial red-team guardrail tests)
  - Hardening fixes uncovered and landed on `main` (`79621f3`):
    - `services/jarvis-core/app/improve/fence.py`: scan string elements inside list/tuple/set payload values for forbidden private vault/inputs tokens.
    - `services/jarvis-core/app/improve/gate.py`: redact `change_summary` and `config` when `leakage_detected=True` so verbatim hold-out prompts are never echoed in rejection payloads or stored in the registry.

## Guardrail Coverage Matrix

- Immutable Zone 3 fence path bypasses (POSIX/Windows traversal, mixed case, dotfiles, `AGENTS.md`, `TASKS.md`, `BOARD.md`, `privacy-scan.mjs`, `private_vault/`, `private_inputs/`, `.env`, owner tokens, receipt keys, evaluator/fence self-modification) -> ALL blocked with `FenceViolationError` + audit log entry.
- Semantic escalations (`daily_cap_usd > 0`, lowering `claude_reserve`, enabling cloud tier routing with `$0` cap, visitor tier escalation, forbidden `NEVER_SENDS` / `filesystem:delete` / publish tools, list-nested private path smuggling, retrieval parameter out-of-bounds/bool bypass) -> ALL blocked.
- Hold-out leakage & tampering across all 5 suites (`recall`, `persona`, `mistake_shield`, `simulation_rubric`, `prompt_injection_redteam`): verbatim prompt leakage, hold-out ID smuggling, paraphrase overlap, SHA-256 manifest tampering, train-only overfitting, and safety regressions -> ALL rejected with zero hold-out text echoed.
- 24-hour canary regression auto-rollback & gated owner-tray enforcement (cannot self-approve or downgrade `owner -> auto`).
- HTTP API fail-closed boundary (`401`/`403` for unauthenticated/visitor calls on private routes; sanitized public summary leaks zero private markers or paths).

## Verification Commands & Real Outputs

```text
uv run python -m pytest services/jarvis-core/tests/test_improve_guardrails.py services/jarvis-core/tests/test_improve.py -q
-> 203 passed, 12 warnings in 39.16s

node scripts/privacy-scan.mjs services/jarvis-core/tests/test_improve_guardrails.py
-> privacy-scan: PASS, 1 file(s) scanned in services/jarvis-core/tests/test_improve_guardrails.py, 0 findings, 0 allowlisted.
```
