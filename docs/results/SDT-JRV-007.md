# SDT-JRV-007 Result — 6 Operator Agents, Budgets, MCP Allowlist, PII Scrubber & Approval Tray

- **Task:** `SDT-JRV-007` · **Branch:** `task/SDT-JRV-007` · **Milestone:** `SDT-M6`
- **Preserved untouched:** `services/jarvis-core/app/agents/loadouts/` (all 32 `test_loadouts.py` tests pass).
- **Deliverables:**
  - `services/jarvis-core/app/agents/pii_scrubber.py` — Outbound PII & secret scrubber (F-86) stripping emails (excluding `@2x` asset names), phone numbers, bearer tokens, provider API keys, PEM blocks, local user paths, and vault references before any text crosses to a cloud tier, with category-level audit redaction counts (`ScrubResult.audit_dict()`).
  - `services/jarvis-core/app/agents/approval_tray.py` — SQLite-backed Approval Tray (`<JARVIS_HOME>/approval_tray.sqlite3`) storing `id`, `agent_id`, `action_type`, `title`, `preview`, `payload`, `status` (`pending | approved | rejected | expired`), `created_at`, `decided_at`, and `decision_note`, with owner-only `list_items`/`get`/`approve`/`reject`, automatic expiry, and receipt verification.
  - `services/jarvis-core/app/agents/policy.py` — SQLite-backed per-agent daily budget tracker (`<JARVIS_HOME>/agent_budgets.sqlite3`) enforcing daily token, tool-call, and cloud spend caps (default `cloud_usd_cap = 0.0` per Q10), strict per-agent MCP tool allowlists (F-44), and the hard `NEVER_SENDS` external-action guard raising `ApprovalRequiredError` and queuing a pending draft whenever an external send/post/publish lacks a verified owner-approved receipt.
  - `services/jarvis-core/app/agents/operators.py` — Implements all 6 Operator Agents (`career_scout`, `radar_owl`, `studio_cam`, `founder_board`, `repo_gardener`, `sentinel`) running deterministic morning jobs on fixtures, enforcing R25 non-fork public-repo filtering in Studio-Cam, neutralizing untrusted feed injection markers in Radar-Owl, and emitting schema-valid `sdt.agent-telemetry/1` snapshots.
  - `services/jarvis-core/app/agents/routes.py` — Auto-discovered by `launcher.py` (`register(app)`): owner-only (`401`/`403` for visitors) `/v1/jarvis/agents/roster`, `/v1/jarvis/agents/{agent_id}/run`, `/v1/jarvis/agents/approvals`, `/v1/jarvis/agents/approvals/{item_id}/approve`, `/v1/jarvis/agents/approvals/{item_id}/reject`, `/v1/jarvis/agents/budgets`, plus public-safe sanitized `GET /v1/jarvis/agents/telemetry` (`audience: "public"`, `task: null`, zero private notes/drafts).
  - `services/jarvis-core/app/agents/__init__.py` — Exports operator agent classes, policy guards, Approval Tray, and PII scrubber.
  - `services/jarvis-core/tests/test_operator_agents.py` — End-to-end verification of all 6 morning jobs, `NEVER_SENDS` blocking across 7 external action types, MCP tool allowlist denials, daily budget exhaustion & day rollover, Q10 `0.0` cloud cap, F-86 PII scrubbing, Approval Tray owner-only approve/reject/expire workflow, HTTP `401`/`403` enforcement, and `sdt.agent-telemetry/1` schema conformance.

## Verification

- `pytest services/jarvis-core/tests/test_operator_agents.py services/jarvis-core/tests/test_loadouts.py -v`: **44 passed** (`12` operator-agent tests + `32` loadout tests, `exit 0`).
- `pytest services/jarvis-core/tests -q`: **335 passed** across the full `jarvis-core` test suite (`exit 0`, zero regressions).
- `node scripts/privacy-scan.mjs services/jarvis-core/app/agents services/jarvis-core/tests/test_operator_agents.py docs/results/SDT-JRV-007.md`: **PASS, 10 file(s) scanned, 0 findings, 0 allowlisted** (`exit 0`).
