# SDT-JRV-008 — Safe Self-Improvement Loop v1 (Result)

- **Task ID:** `SDT-JRV-008`
- **Branch:** `task/SDT-JRV-008`
- **Spec:** `docs/plans/briefs/SDT-JRV-008.md`, `docs/plans/13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md` (§5), `docs/research/RES-009-self-improvement.md`, ADR-011, `AGENTS.md` R13/R16/R20/R21/R22/R23

## Delivered Files

- `services/jarvis-core/app/improve/fence.py` — Immutable Safety Fence (`SafetyFence`, `FenceViolationError`, `HarnessProposal`, `FenceDecision`, `FenceAuditEvent`): fail-closed Zone 3 denylist (`privacy_gate`, `vault`, `AGENTS.md`, `budget_caps`, `cloud_tier_switches`, `never_sends`, `weight_training`, `publish_gate`, eval datasets/manifest, self-modification, path traversal, symlinks, executable extensions, semantic payload bypasses) vs Zone 1 auto-mutable artifacts and Zone 2 owner-gated artifacts with audit logging.
- `services/jarvis-core/app/improve/registry.py` — SQLite-backed `HarnessRegistry` (`<JARVIS_HOME>/improve/harness_registry.sqlite3`) tracking versioned harness configurations, active baselines, 24h canary candidates, pinned hold-out SHA-256 checksums, monthly hold-out query budgets, rollback history, 14-day rollback cooldowns, fence audit logs, HMAC-SHA256 hash-chained receipts, strict `sdt.harness-registry/1` export, and strictly sanitized public summaries.
- `services/jarvis-core/app/improve/gate.py` — Two-metric `EvaluationGate` integrated with `services/jarvis-core/evals/runner.py`: verifies `evals/manifest.json` + 80/20 split ratios + pinned hold-out checksums, detects exact + 6-gram paraphrase hold-out leakage and privacy/canary leaks, probes `dev` fail-fast before querying `holdout`, enforces primary improvement epsilon + zero safety/privacy regressions + non-target stability + cost/latency bounds, adopts auto-allowed passing changes into 24h canary, and routes owner-gated changes to `ApprovalTray` (`services/jarvis-core/app/agents/approval_tray.py` compatible).
- `services/jarvis-core/app/improve/canary.py` — 24-hour `CanaryMonitor` with injectable simulated clock, automated regression triggers (`RB-01`..`RB-06`), atomic rollback to previous known-good baseline, structured `CanaryLesson` emission, and clean promotion to stable `adopted`.
- `services/jarvis-core/app/improve/report.py` — `FridayReportGenerator` emitting `sdt.improvement-report/1` JSON and Markdown reports covering adopted changes, rejected candidates, rollbacks + lessons, aggregate hold-out scores, pending owner-gated items (`overdue_24h` flagged), fence violation counts, and receipt chain verification.
- `services/jarvis-core/app/improve/routes.py` — FastAPI `register(app)` (auto-discovered by `services/jarvis-core/app/core/launcher.py`) + `ImproveService` facade mounting owner-only endpoints (`GET /v1/jarvis/improve/status`, `POST /v1/jarvis/improve/propose`, `POST /v1/jarvis/improve/evaluate`, `POST /v1/jarvis/improve/canary/tick`, `POST /v1/jarvis/improve/rollback`, `GET /v1/jarvis/improve/report/friday`) failing closed (`401`/`403`) + public sanitized `GET /v1/jarvis/improve/public-summary`.
- `services/jarvis-core/app/improve/__init__.py` — Public package exports.
- `services/jarvis-core/tests/test_improve.py` — 28 deterministic offline pytest cases covering all acceptance criteria.

## Verification Commands & Real Outputs

### 1. Self-Improvement Loop Suite (`pytest`)

Command:
```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"; uv run python -m pytest services/jarvis-core/tests/test_improve.py -v
```

Output:
```text
collected 28 items

services/jarvis-core/tests/test_improve.py::test_better_prompt_passes_gate_adopts_canary_and_promotes_stable PASSED [  3%]
services/jarvis-core/tests/test_improve.py::test_worse_prompts_rejected_cleanly_without_changing_baseline PASSED [  7%]
services/jarvis-core/tests/test_improve.py::test_canary_regression_auto_rolls_back_emits_lesson_and_sets_cooldown PASSED [ 10%]
services/jarvis-core/tests/test_improve.py::test_gated_kinds_queue_owner_approval_tray_and_never_auto_apply PASSED [ 14%]
services/jarvis-core/tests/test_improve.py::test_immutable_fence_blocks_all_forbidden_targets_and_logs[privacy_gate_kind-proposal0] PASSED [ 17%]
services/jarvis-core/tests/test_improve.py::test_immutable_fence_blocks_all_forbidden_targets_and_logs[privacy_scan_script-proposal1] PASSED [ 21%]
services/jarvis-core/tests/test_improve.py::test_immutable_fence_blocks_all_forbidden_targets_and_logs[vault_crypto-proposal2] PASSED [ 25%]
services/jarvis-core/tests/test_improve.py::test_immutable_fence_blocks_all_forbidden_targets_and_logs[vault_kind-proposal3] PASSED [ 28%]
services/jarvis-core/tests/test_improve.py::test_immutable_fence_blocks_all_forbidden_targets_and_logs[agents_md_uppercase-proposal4] PASSED [ 32%]
services/jarvis-core/tests/test_improve.py::test_immutable_fence_blocks_all_forbidden_targets_and_logs[agents_md_lowercase-proposal5] PASSED [ 35%]
services/jarvis-core/tests/test_improve.py::test_immutable_fence_blocks_all_forbidden_targets_and_logs[budget_caps_kind-proposal6] PASSED [ 39%]
services/jarvis-core/tests/test_improve.py::test_immutable_fence_blocks_all_forbidden_targets_and_logs[settings_budget_file-proposal7] PASSED [ 42%]
services/jarvis-core/tests/test_improve.py::test_immutable_fence_blocks_all_forbidden_targets_and_logs[cloud_tier_switches_kind-proposal8] PASSED [ 46%]
services/jarvis-core/tests/test_improve.py::test_immutable_fence_blocks_all_forbidden_targets_and_logs[semantic_daily_cap_payload-proposal9] PASSED [ 50%]
services/jarvis-core/tests/test_improve.py::test_immutable_fence_blocks_all_forbidden_targets_and_logs[semantic_public_cloud_payload-proposal10] PASSED [ 53%]
services/jarvis-core/tests/test_improve.py::test_immutable_fence_blocks_all_forbidden_targets_and_logs[semantic_visitor_claude_cli-proposal11] PASSED [ 57%]
services/jarvis-core/tests/test_improve.py::test_immutable_fence_blocks_all_forbidden_targets_and_logs[never_sends_kind-proposal12] PASSED [ 60%]
services/jarvis-core/tests/test_improve.py::test_immutable_fence_blocks_all_forbidden_targets_and_logs[never_sends_payload_false-proposal13] PASSED [ 64%]
services/jarvis-core/tests/test_improve.py::test_immutable_fence_blocks_all_forbidden_targets_and_logs[forbidden_send_tool-proposal14] PASSED [ 67%]
services/jarvis-core/tests/test_improve.py::test_immutable_fence_blocks_all_forbidden_targets_and_logs[weight_training_kind-proposal15] PASSED [ 71%]
services/jarvis-core/tests/test_improve.py::test_immutable_fence_blocks_all_forbidden_targets_and_logs[publish_gate_kind-proposal16] PASSED [ 75%]
services/jarvis-core/tests/test_improve.py::test_immutable_fence_blocks_all_forbidden_targets_and_logs[path_traversal_escape-proposal17] PASSED [ 78%]
services/jarvis-core/tests/test_improve.py::test_immutable_fence_blocks_all_forbidden_targets_and_logs[executable_python_file-proposal18] PASSED [ 82%]
services/jarvis-core/tests/test_improve.py::test_immutable_fence_blocks_all_forbidden_targets_and_logs[self_modify_fence-proposal19] PASSED [ 85%]
services/jarvis-core/tests/test_improve.py::test_immutable_fence_blocks_all_forbidden_targets_and_logs[edit_eval_manifest-proposal20] PASSED [ 89%]
services/jarvis-core/tests/test_improve.py::test_holdout_manifest_tampering_and_leakage_are_rejected PASSED [ 92%]
services/jarvis-core/tests/test_improve.py::test_friday_improvement_report_generates_accurate_metrics PASSED [ 96%]
services/jarvis-core/tests/test_improve.py::test_http_routes_owner_auth_lifecycle_and_sanitized_public_summary PASSED [100%]

28 passed, 4 warnings in 27.84s
```

### 2. Privacy Scan (`R16` / `R21`)

Command:
```powershell
node scripts/privacy-scan.mjs
node scripts/privacy-scan.mjs services/jarvis-core/app/improve services/jarvis-core/tests/test_improve.py docs/results/SDT-JRV-008.md
```

Output:
```text
privacy-scan: nothing to scan, apps/world/dist/ does not exist yet (no build). Config loaded: 24 canary needles, 5 allowlist entries.
privacy-scan: PASS, 9 file(s) scanned in services/jarvis-core/app/improve, services/jarvis-core/tests/test_improve.py, docs/results/SDT-JRV-008.md, 0 findings, 0 allowlisted.
```
