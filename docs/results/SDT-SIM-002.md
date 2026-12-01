# Result — `SDT-SIM-002`: Self-Simulation Engine, Prediction Receipts & Weekly Brier Calibration

- **Task ID:** `SDT-SIM-002` · **Milestone:** `SDT-M2` · **Date:** 2026-12-01 · **Branch:** `task/SDT-SIM-002-w2`
- **Brief:** [SDT-SIM-002](../plans/briefs/SDT-SIM-002.md) · **Design:** [08-SELF-SIMULATION-AND-DECISION-TWIN-ENGINE.md](../plans/08-SELF-SIMULATION-AND-DECISION-TWIN-ENGINE.md) · **Contract:** `packages/world-data/schema/prediction-receipt.schema.json` (`sdt.prediction-receipt/1`)
- **Rules verified:** R12a (secure delete + `VACUUM` purge), R13 (pure domain simulation & Brier calibration math), R16/R21 (zero private leakage, privacy scan clean), R20 (strict validation against generated `packages/world-data/generated/py/prediction_receipt.py`), R22 (owner-only HTTP enforcement).

## Done-when, measured

| Criterion | Result |
|---|---|
| 5-mode, 3-branch Self-Simulation Engine (`engine.py`) | **Passed.** Supports all 5 modes (`decision_tree`, `career_pivot`, `project_bet`, `habit_drift`, `pre_mortem`, plus canonical schema mode aliases) with deterministic seeded execution (`random.Random(seed)`), 3 strictly conserved branches (`optimistic`, `realistic`, `failure_mode`; basis-point allocation guaranteeing `sum(probability) == 1.0`), dated milestones, effort/burnout cost, intentions, assumptions, Week-1 validation experiment, and ADR-008 epistemic honesty disclaimer. |
| Pre-Mortem Mistake Shield integration (`app.ledger.shield`) | **Passed.** Every simulation run automatically invokes `app.ledger.shield.check_premortem(...)` and `detect_antipatterns(...)`, attaches the `PreMortemReport`, cites historical `decision_id` + `rule_for_next_time` inside `failure_mode.risks`, `optimistic.guardrails`, and `receipt.predicted_risks`, and shifts branch probability mass toward `failure_mode` when historical repeat-mistake risks fire. |
| `sdt.prediction-receipt/1` SQLite persistence (`<JARVIS_HOME>/simulation.sqlite3`) | **Passed.** `SimulationStore` dynamically loads `packages/world-data/generated/py/prediction_receipt.py` (`PredictionReceipt`, `extra="forbid"`, `StrictFloat`/`StrictInt`/`StrictStr`/`StrictBool`), allocates sequential `R-YYYYMMDD-NN` IDs, validates every write/read/resolution strictly, uses per-operation SQLite connections with `PRAGMA secure_delete = ON`, and supports `delete_receipt(..., purge=True)` with `VACUUM`. |
| Outcome resolver & weekly Brier calibration (`calibration.py`) | **Passed.** Exact Brier score (`mean((p - y)^2)`) verified on known analytical vectors (`0.0`, `1.0`, `0.25`, `0.145`), ISO-week Brier time series (`weekly`), reliability buckets (`buckets`), Expected Calibration Error (`expected_calibration_error`), per-mode Brier breakdown (`by_mode`), and downward-trend classification (`improving` / `worsening` / `flat` / `insufficient_data`). |
| Owner-only HTTP API (`/v1/jarvis/simulation`) | **Passed.** Auto-registered by `app/core/launcher.py` via `register(app)` without editing `launcher.py`. Enforces `401` without a valid bearer token and `403` for remote callers or `as_visitor=true` across `POST /run`, `GET /receipts`, `GET /receipts/{receipt_id}`, `POST /receipts/{receipt_id}/resolve`, and `GET /calibration`. Verified canary strings in simulations never appear in public memory search or `public-memory.sqlite3`. |

## What changed

| Path | Summary |
|---|---|
| `services/jarvis-core/app/simulation/__init__.py` | Public exports for the simulation engine, SQLite receipt store, calibration analytics, and FastAPI router/registrar. |
| `services/jarvis-core/app/simulation/engine.py` | 5-mode, 3-branch `SelfSimulationEngine`, strict `sdt.prediction-receipt/1` validator/serializer, automatic `app.ledger.shield` cross-check, basis-point probability conservation, and `<JARVIS_HOME>/simulation.sqlite3` `SimulationStore`. |
| `services/jarvis-core/app/simulation/calibration.py` | Pure Brier score computation (`compute_brier_score`, `brier_for_receipt`), receipt outcome resolver (`resolve_receipt`), and weekly ISO-week + bucket reliability report (`build_calibration_report`, `calibration_report_for_store`). |
| `services/jarvis-core/app/simulation/routes.py` | Owner-only FastAPI `APIRouter(prefix="/v1/jarvis/simulation", tags=["simulation"])` (`POST /run`, `GET /receipts`, `GET /receipts/{receipt_id}`, `POST /receipts/{receipt_id}/resolve`, `GET /calibration`) plus `register(app)` hook for `launcher.py`. |
| `services/jarvis-core/tests/test_simulation.py` | 17 automated tests covering all 5 modes, 3-branch probability conservation, seeded replay, strict `PredictionReceipt` validation & secure purge, Pre-Mortem Shield integration, exact Brier score & weekly calibration buckets, HTTP `401`/`403` owner guards, end-to-end API flow, and public-index isolation. |
| `docs/results/SDT-SIM-002.md` | Verification record and exact test metrics. |

## Verification commands & outputs

```text
$ PYTHONPATH="services/jarvis-core;vendor/OpenJarvis/src" pytest services/jarvis-core/tests/test_simulation.py -v
17 passed, 20 warnings in 9.21s

$ PYTHONPATH="services/jarvis-core;vendor/OpenJarvis/src" pytest services/jarvis-core/tests -q
254 passed, 248 warnings in 145.44s (0:02:25)

$ node scripts/privacy-scan.mjs services/jarvis-core/app/simulation/__init__.py services/jarvis-core/app/simulation/engine.py services/jarvis-core/app/simulation/calibration.py services/jarvis-core/app/simulation/routes.py services/jarvis-core/tests/test_simulation.py docs/results/SDT-SIM-002.md
privacy-scan: PASS, 6 file(s) scanned in services/jarvis-core/app/simulation/__init__.py, services/jarvis-core/app/simulation/engine.py, services/jarvis-core/app/simulation/calibration.py, services/jarvis-core/app/simulation/routes.py, services/jarvis-core/tests/test_simulation.py, docs/results/SDT-SIM-002.md, 0 findings, 0 allowlisted.
```
