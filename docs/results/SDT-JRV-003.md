# Result — `SDT-JRV-003`: Dual Persona Engine (`twin` + `copilot`)

- **Date:** 2026-12-01 · **Branch:** `task/SDT-JRV-003`
- **Brief:** [SDT-JRV-003](../plans/briefs/SDT-JRV-003.md) · design [04 §4](../plans/04-OPENJARVIS-MEMORY-AND-CLI-ROUTER.md) · rules `AGENTS.md` R13, R16, R19, R21, R22

## Summary

Implemented the pure Dual Persona Engine (`twin` + `copilot`) and FastAPI routes under `/v1/jarvis/persona` in `services/jarvis-core/app/persona/`, automatically registered by `app/core/launcher.py` without modifying shared host files:

| Path | Role |
|---|---|
| `services/jarvis-core/app/persona/__init__.py` | Package exports for `PersonaEngine`, `PersonaMode`, `OwnerCalibration`, `LedgerWarning`, `GuardrailDecision`, `PersonaBundle`, `load_biography`, `guard_visitor_prompt` |
| `services/jarvis-core/app/persona/engine.py` | Pure persona domain module loading grounded public facts from `packages/world-data/biography/biography.json` (NCI Dublin MSc AI 2025–2026, Amrita Vishwa Vidyapeetham B.Tech First Class 2019–2023, Soliton Technologies Intern -> Project Engineer -> Senior Project Engineer R&D, Forward-Deployed AI Engineering Labs, 219+ public GitHub repos, flagship projects, skills, certifications), optional owner-only vault persona calibration & decision-ledger warnings, distinct `twin` (first-person Sudeep cognitive style) vs `copilot` (third-person Jarvis chief-of-staff with action checklists, `[n]` citations, and ledger warnings) system prompt & response framing, defense-in-depth hit sanitization, visitor safety guardrails, and visitor-safe vs owner-extended profile projection |
| `services/jarvis-core/app/persona/routes.py` | `APIRouter(prefix="/v1/jarvis/persona", tags=["persona"])` with `POST /ask` (`mode`, `prompt`, `policy`, `max_tokens`, `as_visitor`, `use_memory`), `GET /profile` (`as_visitor`), and `register(app)` attaching `app.state.jarvis_persona` |
| `services/jarvis-core/tests/test_persona.py` | 32 automated tests covering biography grounding, dual-mode prompt & response framing via `FakeEngine` + `build_app`, Bearer auth & input validation, owner-only calibration & ledger isolation, visitor private-disclosure guardrails, grounded `[n]` citation formatting, public vs owner `/profile` separation, and a 10-prompt blind evaluation rubric |

## 10-Prompt Blind Evaluation Rubric (`>= 4.0 / 5.0` target)

Evaluated all 10 diverse prompts across both `twin` and `copilot` modes (20 shuffled blind trials) through `POST /v1/jarvis/persona/ask` on `build_app` with `GroundedBlindFakeEngine` (which inspects only the system/user messages emitted by `PersonaEngine`, with no out-of-band mode flag). Each trial is scored on five 1.0-point dimensions (`0.0–5.0`): blind mode distinction, grounded factual accuracy, mode-specific structural framing, `[n]` citation discipline, and visitor/ledger boundary integrity.

| Prompt ID | Scope | `twin` Score (Predicted) | `copilot` Score (Predicted) |
|---|---|---|---|
| `P01-education` | visitor | `5.00` (`twin`) | `5.00` (`copilot`) |
| `P02-soliton` | visitor | `5.00` (`twin`) | `5.00` (`copilot`) |
| `P03-fde-legacy` | visitor | `5.00` (`twin`) | `5.00` (`copilot`) |
| `P04-rag-design` | visitor | `5.00` (`twin`) | `5.00` (`copilot`) |
| `P05-mcp-governance` | visitor | `5.00` (`twin`) | `5.00` (`copilot`) |
| `P06-flagship-projects` | visitor | `5.00` (`twin`) | `5.00` (`copilot`) |
| `P07-repos-robotics` | visitor | `5.00` (`twin`) | `5.00` (`copilot`) |
| `P08-career-memory` | owner + memory | `5.00` (`twin`) | `5.00` (`copilot`) |
| `P09-friday-deploy` | owner + memory + ledger | `5.00` (`twin`) | `5.00` (`copilot`) |
| `P10-laptop-decision` | owner + memory | `5.00` (`twin`) | `5.00` (`copilot`) |

- **Blind mode distinction:** `20/20` (`100%`)
- **Mean `twin` score:** `5.00 / 5.00`
- **Mean `copilot` score:** `5.00 / 5.00`
- **Overall mean score:** `5.00 / 5.00` (threshold `>= 4.00 / 5.00`)

## Verification Commands & Real Outputs

```text
$ pytest services/jarvis-core/tests/test_persona.py -q
32 passed, 108 warnings in 133.48s

$ pytest services/jarvis-core/tests -q
155 passed, 196 warnings in 251.51s (123 existing + 32 new persona tests)

$ node scripts/privacy-scan.mjs services/jarvis-core/app/persona/__init__.py services/jarvis-core/app/persona/engine.py services/jarvis-core/app/persona/routes.py services/jarvis-core/tests/test_persona.py docs/results/SDT-JRV-003.md
privacy-scan: PASS, 5 file(s) scanned in services/jarvis-core/app/persona/__init__.py, services/jarvis-core/app/persona/engine.py, services/jarvis-core/app/persona/routes.py, services/jarvis-core/tests/test_persona.py, docs/results/SDT-JRV-003.md, 0 findings, 0 allowlisted.
```

## Notes & Boundaries

- Owner persona calibration files (`persona.json`, `persona.md`, `02-areas/persona.md`, `03-resources/persona-samples.md`, `persona/*.{md,json}`) and decision-ledger files (`05-decisions-and-lessons/*`, `decision-ledger.json`) are strictly gated behind `caller.owner == True`.
- Visitor safety guardrails intercept credentials/secrets, boundary-override prompt injections, vault disclosure requests, and personal PII requests before memory recall or model routing (zero inference tokens consumed on blocked prompts).
- Live owner calibration rating (Q4) remains an owner milestone review item once real owner persona samples are placed in the owner's local vault.
