# SDT-SIM-003 Result — Council Mode, Seeded Runs & `machine.events.json` Exporter

- **Task:** `SDT-SIM-003` · **Branch:** `task/SDT-SIM-003`
- **Deliverables:**
  - `services/jarvis-core/app/simulation/council/__init__.py`
  - `services/jarvis-core/app/simulation/council/council.py` — multi-tier Council runner (`local-openjarvis`, `claude-cli`, `antigravity-cli`, deterministic fixture panelist) with anonymized blind peer rankings, seeded deterministic RNG, and Chairman Synthesis.
  - `services/jarvis-core/app/simulation/council/exporter.py` — deterministic `sdt.machine-events/1` (`machine.events.json`) exporter strictly validated against `packages/world-data/generated/py/machine_events.py`.
  - `services/jarvis-core/app/simulation/council/routes.py` — owner-only FastAPI endpoints (`POST /v1/jarvis/simulation/council`, `POST /v1/jarvis/simulation/council/export-events`) returning 401/403 to unauthorized or visitor callers.
  - `services/jarvis-core/tests/test_council.py` — 13 unit & HTTP integration tests covering blind peer ranking, chairman synthesis, identical seed byte-determinism, Pydantic `MachineEvents` contract validation, and owner-only 401/403 enforcement.

## Verification

- `python -m pytest services/jarvis-core/tests/test_council.py -q`: **13 passed** (`exit 0`).
- `node scripts/privacy-scan.mjs services/jarvis-core/app/simulation/council services/jarvis-core/tests/test_council.py`: **PASS, 5 files scanned, 0 findings, 0 allowlisted** (`exit 0`).
