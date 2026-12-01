# Result — `SDT-SIM-001`: Decision & Mistake Ledger Service + Pre-Mortem Mistake Shield

- **Task ID:** `SDT-SIM-001` · **Milestone:** `SDT-M2` · **Date:** 2026-12-01 · **Branch:** `task/SDT-SIM-001`
- **Brief:** [SDT-SIM-001](../plans/briefs/SDT-SIM-001.md) · **Design:** [08-SELF-SIMULATION-AND-DECISION-TWIN-ENGINE.md](../plans/08-SELF-SIMULATION-AND-DECISION-TWIN-ENGINE.md) · **Contract:** `packages/world-data/schema/decision-ledger.schema.json` (`sdt.decision-ledger/1`)
- **Rules verified:** R12a (secure delete + purge), R13 (pure domain logic in `shield.py`), R16/R21 (zero private leakage, privacy scan clean), R20 (generated Pydantic v2 contract), R22 (owner-only enforcement).

## Done-when, measured

| Criterion | Result |
|---|---|
| `sdt.decision-ledger/1` contract validation & SQLite store | **Passed.** `DecisionLedgerStore` (`<JARVIS_HOME>/ledger.sqlite3`) validates every write, read, import, and export against `packages/world-data/generated/py/decision_ledger.py` (`Entry`, `DecisionLedger`, `extra="forbid"`), enforces valid calendar dates and `D-YYYYMMDD-NN` IDs, supports atomic JSON import/export round-trips, and zeroes deleted pages with `PRAGMA secure_delete = ON` (+ `VACUUM` on `purge=True`). |
| Owner-only HTTP API (`/v1/jarvis/ledger`) | **Passed.** Auto-registered by `app/core/launcher.py` via `register(app)` without modifying `launcher.py`. Enforces `401` without a valid bearer token and `403` for non-loopback callers or `?as_visitor=true` via `caller_for(request)` on `GET /entries`, `GET /entries/{decision_id}`, `POST /entries`, `POST /import`, and `POST /premortem`. Verified canary words in ledger entries never appear in public memory search or `public-memory.sqlite3`. |
| Repeat-mistake benchmark (`>= 9/10` planted scenarios) | **10/10 rank-1** on the 10-scenario repeat-mistake benchmark (with domain & tags) AND **10/10 rank-1** on a harder paraphrased repeat-mistake suite with `domain=None` and `tags=[]`, citing the exact `decision_id`, `rule_for_next_time`, and `mandatory_mitigations` on every hit. Negative control (unrelated proposal) returns `risk_level="clear"` with zero warnings. |

## What changed

| Path | Summary |
|---|---|
| `services/jarvis-core/app/ledger/__init__.py` | Public exports for the ledger store, mistake shield, and FastAPI router/registrar. |
| `services/jarvis-core/app/ledger/store.py` | SQLite-backed `DecisionLedgerStore` (`<JARVIS_HOME>/ledger.sqlite3`), dynamic contract loader for `packages/world-data/generated/py/decision_ledger.py` (`sdt.decision-ledger/1`), sequential `D-YYYYMMDD-NN` allocation, filtering, atomic import/export, and `purge=True` secure erase. |
| `services/jarvis-core/app/ledger/shield.py` | Pure-Python Pre-Mortem Mistake Shield (`check_premortem(proposal, domain, tags, k=5)` and `MistakeShield`): deterministic stemmer, multi-field weighted BM25 + stem/bigram recall, explicit/implicit tag affinity, relevance-gated domain affinity, assumption echo detection, and 10 behavioral/engineering anti-pattern archetypes surfacing cited warnings and mandatory `rule_for_next_time` checks. |
| `services/jarvis-core/app/ledger/routes.py` | Owner-only FastAPI `APIRouter(prefix="/v1/jarvis/ledger", tags=["ledger"])` (`GET /entries`, `GET /entries/{decision_id}`, `POST /entries`, `POST /import`, `POST /premortem`) using `caller_for(request)` from `app.core.api`, plus `register(app)` hook for `launcher.py`. |
| `services/jarvis-core/tests/test_ledger.py` | 12 automated tests covering `sdt.decision-ledger/1` validation & round-trip, rejection of invalid payloads, duplicate/upsert/purge behavior, HTTP `401`/`403` enforcement, public-index isolation, 10-scenario repeat-mistake benchmark, 10-scenario domainless/tagless paraphrase benchmark, and negative control. |
| `docs/results/SDT-SIM-001.md` | Verification record and benchmark metrics. |

## Pre-Mortem Mistake Shield benchmark (10 repeat-mistake scenarios)

Seeded ledger: 12 entries (10 historical mistakes across `product`, `architecture`, `time`, `study`, `people`, `career` + 2 non-mistake distractor entries).

| Scenario | Expected `decision_id` | Rank | Score | Severity | Matched Anti-Pattern(s) |
|---|---|---:|---:|---|---|
| `S01-parallel-apps` | `D-20260910-01` | 1 | 1.0000 | high | `scope_overload` |
| `S02-friday-deploy` | `D-20260918-01` | 1 | 1.0000 | high | `deadline_crunch`, `skip_validation` |
| `S03-big-bang-rewrite` | `D-20260925-01` | 1 | 0.9864 | high | `big_bang_rewrite` |
| `S04-all-nighter-demo` | `D-20261004-01` | 1 | 1.0000 | high | `deadline_crunch` |
| `S05-auth-glue-estimate` | `D-20261012-01` | 1 | 1.0000 | high | `underestimate_glue` |
| `S06-premature-finetune` | `D-20261019-01` | 1 | 1.0000 | high | `premature_optimization`, `skip_validation` |
| `S07-uncapped-paid-api` | `D-20261027-01` | 1 | 1.0000 | high | `vendor_quota_lockin` |
| `S08-verbal-stakeholder-spec` | `D-20261103-01` | 1 | 1.0000 | high | `communication_drift` |
| `S09-hardcoded-public-token` | `D-20261111-01` | 1 | 1.0000 | high | `privacy_security_shortcut` |
| `S10-untimeboxed-rabbit-hole` | `D-20261119-01` | 1 | 1.0000 | high | `unmeasured_sunk_cost` |

Hard paraphrase suite (`domain=None`, `tags=[]`): **10/10 rank-1** (scores `0.530` to `0.864`, clear separation over runner-up).

## Verification commands & outputs

```text
$ PYTHONPATH="services/jarvis-core;vendor/OpenJarvis/src" pytest services/jarvis-core/tests/test_ledger.py -v
12 passed, 20 warnings in 64.41s

$ PYTHONPATH="services/jarvis-core;vendor/OpenJarvis/src" pytest services/jarvis-core/tests -q
135 passed, 108 warnings in 89.22s

$ node scripts/privacy-scan.mjs services/jarvis-core/app/ledger/__init__.py services/jarvis-core/app/ledger/store.py services/jarvis-core/app/ledger/shield.py services/jarvis-core/app/ledger/routes.py services/jarvis-core/tests/test_ledger.py docs/results/SDT-SIM-001.md
privacy-scan: PASS, 6 file(s) scanned in services/jarvis-core/app/ledger/__init__.py, services/jarvis-core/app/ledger/store.py, services/jarvis-core/app/ledger/shield.py, services/jarvis-core/app/ledger/routes.py, services/jarvis-core/tests/test_ledger.py, docs/results/SDT-SIM-001.md, 0 findings, 0 allowlisted.
```
