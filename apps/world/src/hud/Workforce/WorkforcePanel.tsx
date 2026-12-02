/**
 * Workforce HUD Panel (SDT-UI-005; doc 13, AGENTS.md R13/R15/R16/R23).
 *
 * Accessible modal drawer (`variant="drawer"`) and embedded view (`variant="embedded"`)
 * with 4 tabs:
 *   1. Org Chart — 13 non-human robot agents (Core Crew, Builder Deck, Operator Floor)
 *   2. Budgets & Leaderboard — per-agent SVG fuel-ring gauges ($0.00 cloud cap) + rankings
 *   3. Approval Tray — owner-gated approve / reject / defer queue with live pending count
 *   4. Friday Report — weekly harness improvement summary (adopted / rejected / rolled-back)
 */

import { useEffect, useId, useMemo, useReducer, useRef, type KeyboardEvent } from "react";
import {
  canAccessOwnerWorkforce,
  computeFuelGauge,
  computeRingArc,
  countPendingApprovals,
  createInitialWorkforceState,
  createWorkforceClient,
  getWorkforcePrivacyBadge,
  ORG_GROUP_META,
  rankLeaderboard,
  resolveNextWorkforceTab,
  ROBOT_STATE_LABELS,
  sanitizeApprovalItemForPublic,
  sanitizeRobotForPublic,
  summarizeImprovementEntries,
  WORKFORCE_TABS,
  workforceReducer,
  type ApprovalItemStatus,
  type HarnessChangeStatus,
  type LeaderboardSortKey,
  type WorkforceApiClient,
  type WorkforceCallerScope,
  type WorkforceClientOptions,
  type WorkforceGroup,
  type WorkforceKind,
  type WorkforceSnapshot,
  type WorkforceTab,
} from "./model";
import "./workforce.css";

export interface WorkforcePanelProps {
  open?: boolean;
  defaultOpen?: boolean;
  onOpenChange?: (open: boolean) => void;
  initialTab?: WorkforceTab;
  callerScope?: WorkforceCallerScope;
  ownerAuthenticated?: boolean;
  initialSnapshot?: WorkforceSnapshot;
  client?: WorkforceApiClient;
  clientOptions?: WorkforceClientOptions;
  variant?: "drawer" | "embedded";
  showLauncher?: boolean;
  onRequestOwnerUnlock?: () => void;
}

const ORG_GROUPS: readonly WorkforceGroup[] = ["core", "builders", "operators"];

const TRAY_FILTERS: readonly { value: "all" | ApprovalItemStatus; label: string }[] = [
  { value: "all", label: "All" },
  { value: "pending", label: "Pending" },
  { value: "approved", label: "Approved" },
  { value: "rejected", label: "Rejected" },
  { value: "deferred", label: "Deferred" },
];

const REPORT_FILTERS: readonly { value: "all" | HarnessChangeStatus; label: string }[] = [
  { value: "all", label: "All" },
  { value: "adopted", label: "Adopted" },
  { value: "rejected", label: "Rejected" },
  { value: "rolled-back", label: "Rolled Back" },
  { value: "proposed", label: "Owner Review" },
];

const LEADERBOARD_SORTS: readonly { value: LeaderboardSortKey; label: string }[] = [
  { value: "tasksMerged", label: "Tasks Merged" },
  { value: "evalPassRatePct", label: "Eval Pass Rate" },
  { value: "zeroIncidentStreakDays", label: "Zero-Incident Streak" },
];

function badgeToneForTrayStatus(status: ApprovalItemStatus): string {
  if (status === "approved") return "tone-ok";
  if (status === "rejected") return "tone-danger";
  if (status === "pending" || status === "deferred") return "tone-warn";
  return "";
}

function badgeToneForHarnessStatus(status: HarnessChangeStatus): string {
  if (status === "adopted") return "tone-ok";
  if (status === "rejected" || status === "rolled-back") return "tone-danger";
  return "tone-warn";
}

export function WorkforcePanel({
  open: controlledOpen,
  defaultOpen = false,
  onOpenChange,
  initialTab = "org-chart",
  callerScope = "visitor",
  ownerAuthenticated = false,
  initialSnapshot,
  client: providedClient,
  clientOptions,
  variant = "drawer",
  showLauncher = true,
  onRequestOwnerUnlock,
}: WorkforcePanelProps) {
  const uid = useId();
  const launcherRef = useRef<HTMLButtonElement | null>(null);
  const tabRefs = useRef<Partial<Record<WorkforceTab, HTMLButtonElement | null>>>({});

  const effectiveOwnerUnlocked = canAccessOwnerWorkforce(callerScope, ownerAuthenticated);

  const client = useMemo(
    () =>
      providedClient ??
      createWorkforceClient({
        ...clientOptions,
        scope: callerScope,
        ownerAuthenticated: effectiveOwnerUnlocked,
        forceFixture: clientOptions?.forceFixture ?? true,
      }),
    [providedClient, clientOptions, callerScope, effectiveOwnerUnlocked],
  );

  const [state, dispatch] = useReducer(workforceReducer, undefined, () =>
    createInitialWorkforceState({
      open: variant === "embedded" ? true : (controlledOpen ?? defaultOpen),
      activeTab: initialTab,
      callerScope,
      ownerAuthenticated: effectiveOwnerUnlocked,
      snapshot: initialSnapshot,
    }),
  );

  // Sync prop-driven caller scope changes and purge private state immediately on downgrade.
  useEffect(() => {
    if (state.callerScope !== callerScope || state.ownerAuthenticated !== effectiveOwnerUnlocked) {
      dispatch({
        type: "SET_SCOPE",
        scope: callerScope,
        ownerAuthenticated: effectiveOwnerUnlocked,
      });
    }
  }, [callerScope, effectiveOwnerUnlocked, state.callerScope, state.ownerAuthenticated]);

  const isOpen = variant === "embedded" ? true : (controlledOpen ?? state.open);

  const setOpen = (next: boolean) => {
    if (controlledOpen === undefined) {
      dispatch({ type: next ? "OPEN" : "CLOSE" });
    }
    onOpenChange?.(next);
  };

  useEffect(() => {
    if (variant !== "drawer" || !isOpen) return;
    const onWindowKeyDown = (e: globalThis.KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        setOpen(false);
        launcherRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onWindowKeyDown);
    return () => window.removeEventListener("keydown", onWindowKeyDown);
  }, [variant, isOpen]);

  const ownerUnlocked = canAccessOwnerWorkforce(state.callerScope, state.ownerAuthenticated);
  const privacyBadge = getWorkforcePrivacyBadge(state.callerScope, state.ownerAuthenticated);

  // Defense-in-depth: public/visitor mode always renders sanitized projections only.
  const visibleRobots = useMemo(
    () => (ownerUnlocked ? state.robots : state.robots.map(sanitizeRobotForPublic)),
    [ownerUnlocked, state.robots],
  );

  const visibleTray = useMemo(
    () => (ownerUnlocked ? state.approvalTray : state.approvalTray.map(sanitizeApprovalItemForPublic)),
    [ownerUnlocked, state.approvalTray],
  );

  const pendingCount = useMemo(() => countPendingApprovals(visibleTray), [visibleTray]);

  const filteredTray = useMemo(
    () =>
      state.trayStatusFilter === "all"
        ? visibleTray
        : visibleTray.filter((item) => item.status === state.trayStatusFilter),
    [visibleTray, state.trayStatusFilter],
  );

  const leaderboardRows = useMemo(
    () => rankLeaderboard(visibleRobots, state.leaderboardSort, state.leaderboardWorkforce),
    [visibleRobots, state.leaderboardSort, state.leaderboardWorkforce],
  );

  const reportCounts = useMemo(
    () => summarizeImprovementEntries(state.fridayReport.entries),
    [state.fridayReport.entries],
  );

  const filteredReportEntries = useMemo(
    () =>
      state.reportStatusFilter === "all"
        ? state.fridayReport.entries
        : state.fridayReport.entries.filter((entry) => entry.status === state.reportStatusFilter),
    [state.fridayReport.entries, state.reportStatusFilter],
  );

  const handleSyncLive = async () => {
    const res = await client.fetchSnapshot();
    dispatch({
      type: "SYNC_SNAPSHOT",
      snapshot: res.snapshot,
      connection: res.locked ? "locked" : res.offline ? "offline" : "online",
    });
  };

  const handleTrayDecision = async (
    itemId: string,
    action: "approve" | "reject" | "defer",
  ) => {
    if (!ownerUnlocked) {
      dispatch({
        type: "TRAY_MUTATION_ERROR",
        message: "Owner authentication required to decide Approval Tray items.",
      });
      return;
    }

    const note = state.decisionNotes[itemId] ?? "";
    if (action === "defer") {
      dispatch({ type: "DEFER_TRAY_ITEM", itemId, note });
      return;
    }

    dispatch({ type: "TRAY_MUTATION_START", itemId });
    const res =
      action === "approve"
        ? await client.approveItem(itemId, note)
        : await client.rejectItem(itemId, note);

    if (res.locked) {
      dispatch({ type: "SET_SCOPE", scope: "visitor", ownerAuthenticated: false });
      return;
    }
    if (!res.ok) {
      dispatch({
        type: "TRAY_MUTATION_ERROR",
        message: res.error ?? "Unable to update Approval Tray item.",
      });
      return;
    }

    dispatch({
      type: action === "approve" ? "APPROVE_TRAY_ITEM" : "REJECT_TRAY_ITEM",
      itemId,
      note,
      decidedAt: res.item?.decided_at ?? undefined,
    });
  };

  const handleTabKeyDown = (e: KeyboardEvent<HTMLButtonElement>, currentTab: WorkforceTab) => {
    if (
      e.key === "ArrowRight" ||
      e.key === "ArrowLeft" ||
      e.key === "Home" ||
      e.key === "End"
    ) {
      e.preventDefault();
      const nextTab = resolveNextWorkforceTab(currentTab, e.key);
      dispatch({ type: "SET_TAB", tab: nextTab });
      tabRefs.current[nextTab]?.focus();
    }
  };

  const handlePanelKeyDown = (e: KeyboardEvent<HTMLElement>) => {
    if (e.key === "Escape") {
      if (variant === "drawer") {
        e.preventDefault();
        setOpen(false);
        launcherRef.current?.focus();
      }
      return;
    }
    // Keep keyboard input inside the HUD instead of leaking to 3D WASD controls.
    e.stopPropagation();
  };

  const visibleGroups: readonly WorkforceGroup[] =
    state.orgGroupFilter === "all" ? ORG_GROUPS : [state.orgGroupFilter];

  const titleId = `${uid}-workforce-title`;
  const panelBody = (
    <section
      className={`wf-panel ${variant === "embedded" ? "wf-embedded" : ""}`}
      role={variant === "drawer" ? "dialog" : "region"}
      aria-modal={variant === "drawer" ? true : undefined}
      aria-labelledby={titleId}
      onKeyDown={handlePanelKeyDown}
      data-testid="workforce-panel"
    >
      <header className="wf-header">
        <div className="wf-header-row">
          <div className="wf-title-group">
            <h2 id={titleId} className="wf-title">
              Agent Workforce Command
            </h2>
            <p className="wf-subtitle">{privacyBadge.summary}</p>
          </div>
          <div className="wf-header-actions">
            <button type="button" className="wf-btn" onClick={() => void handleSyncLive()}>
              Sync
            </button>
            {variant === "drawer" && (
              <button
                type="button"
                className="wf-close"
                onClick={() => {
                  setOpen(false);
                  launcherRef.current?.focus();
                }}
                aria-label="Close Workforce HUD"
              >
                ✕
              </button>
            )}
          </div>
        </div>

        <div className="wf-badges" aria-label="Workforce status summary">
          <span
            className={`wf-badge tone-${privacyBadge.tone}`}
            title={privacyBadge.title}
            data-testid="workforce-privacy-badge"
          >
            {privacyBadge.label}
          </span>
          <span className="wf-badge">{visibleRobots.length} Robots</span>
          <span
            className={`wf-badge ${pendingCount > 0 ? "tone-warn" : "tone-ok"}`}
            data-testid="approval-pending-badge"
          >
            {pendingCount} Pending Approvals
          </span>
          <span className="wf-badge tone-info">Cloud Cap $0.00</span>
        </div>
      </header>

      <div className="wf-tablist" role="tablist" aria-label="Workforce HUD sections">
        {WORKFORCE_TABS.map((tab) => {
          const selected = state.activeTab === tab.id;
          return (
            <button
              key={tab.id}
              ref={(el) => {
                tabRefs.current[tab.id] = el;
              }}
              id={`${uid}-tab-${tab.id}`}
              type="button"
              role="tab"
              className="wf-tab"
              aria-selected={selected}
              aria-controls={`${uid}-panel-${tab.id}`}
              tabIndex={selected ? 0 : -1}
              onClick={() => dispatch({ type: "SET_TAB", tab: tab.id })}
              onKeyDown={(e) => handleTabKeyDown(e, tab.id)}
            >
              <span>{tab.label}</span>
              {tab.id === "approval-tray" && (
                <span className="wf-tab-badge" data-testid="tray-tab-count">
                  {pendingCount}
                </span>
              )}
            </button>
          );
        })}
      </div>

      <div className="wf-body">
        {state.statusAnnouncement && (
          <p className="wf-notice tone-ok" role="status" aria-live="polite" data-testid="workforce-status">
            {state.statusAnnouncement}
          </p>
        )}

        {state.errorMessage && (
          <p className="wf-notice tone-danger" role="alert">
            {state.errorMessage}
          </p>
        )}

        {/* TAB 1: 13-ROBOT ORG CHART */}
        {state.activeTab === "org-chart" && (
          <div
            id={`${uid}-panel-org-chart`}
            role="tabpanel"
            aria-labelledby={`${uid}-tab-org-chart`}
            className="wf-section"
          >
            <p className="wf-notice tone-info" role="note">
              <strong>R15 Robot Roster:</strong> Sudeep is the sole human avatar. All {visibleRobots.length} workforce
              agents below are stylized non-human robots across the Core Crew, Builder Deck, and Operator Floor.
            </p>

            <div className="wf-chips" role="group" aria-label="Filter org chart by workforce group">
              {(
                [
                  { value: "all", label: `All (${visibleRobots.length})` },
                  {
                    value: "core",
                    label: `Core Crew (${visibleRobots.filter((r) => r.orgGroup === "core").length})`,
                  },
                  {
                    value: "builders",
                    label: `Builder Deck (${visibleRobots.filter((r) => r.orgGroup === "builders").length})`,
                  },
                  {
                    value: "operators",
                    label: `Operator Floor (${visibleRobots.filter((r) => r.orgGroup === "operators").length})`,
                  },
                ] as const
              ).map((chip) => (
                <button
                  key={chip.value}
                  type="button"
                  className="wf-chip"
                  aria-pressed={state.orgGroupFilter === chip.value}
                  onClick={() => dispatch({ type: "SET_ORG_GROUP", group: chip.value })}
                >
                  {chip.label}
                </button>
              ))}
            </div>

            {visibleGroups.map((group) => {
              const members = visibleRobots.filter((r) => r.orgGroup === group);
              const meta = ORG_GROUP_META[group];
              return (
                <section key={group} className="wf-group-block" aria-label={meta.title}>
                  <div className="wf-group-header">
                    <h3 className="wf-group-title">
                      {meta.title} ({members.length})
                    </h3>
                    <p className="wf-group-subtitle">{meta.subtitle}</p>
                  </div>
                  <div className="wf-org-grid" role="list" aria-label={`${meta.title} robots`}>
                    {members.map((bot) => {
                      const gauge = computeFuelGauge(bot.budget);
                      const selected = state.selectedRobotId === bot.id;
                      return (
                        <article
                          key={bot.id}
                          className={`wf-robot-card ${selected ? "is-selected" : ""}`}
                          role="listitem"
                          data-robot-id={bot.id}
                        >
                          <div className="wf-robot-head">
                            <button
                              type="button"
                              className="wf-robot-toggle"
                              aria-expanded={selected}
                              onClick={() =>
                                dispatch({
                                  type: "SELECT_ROBOT",
                                  robotId: selected ? null : bot.id,
                                })
                              }
                            >
                              <span className="wf-robot-name">{bot.robot}</span>
                              <span className="wf-robot-meta">
                                {bot.chassis} / {bot.head} · {bot.location}
                              </span>
                            </button>
                            <span className={`wf-status-pill state-${bot.state}`}>
                              {ROBOT_STATE_LABELS[bot.state]}
                            </span>
                          </div>

                          <p className="wf-robot-role">{bot.role}</p>

                          {ownerUnlocked && bot.task ? (
                            <p className="wf-robot-task">
                              <strong>Task:</strong> {bot.task}
                            </p>
                          ) : (
                            <p className="wf-robot-task">
                              <strong>State:</strong> {ROBOT_STATE_LABELS[bot.state]} (public telemetry)
                            </p>
                          )}

                          {selected && ownerUnlocked && bot.intention && (
                            <p className="wf-robot-task">
                              <strong>Intention:</strong> {bot.intention}
                            </p>
                          )}

                          <div className="wf-robot-footer">
                            <span className="wf-mono">Harness v{bot.harnessVersion}</span>
                            <span>{bot.schedule}</span>
                            <span className="wf-mono">Fuel {gauge.remainingPct}% left</span>
                          </div>
                        </article>
                      );
                    })}
                  </div>
                </section>
              );
            })}
          </div>
        )}

        {/* TAB 2: PER-AGENT FUEL-RING BUDGETS & LEADERBOARD */}
        {state.activeTab === "budgets-leaderboard" && (
          <div
            id={`${uid}-panel-budgets-leaderboard`}
            role="tabpanel"
            aria-labelledby={`${uid}-tab-budgets-leaderboard`}
            className="wf-section"
          >
            <p className="wf-notice tone-info" role="note">
              <strong>Token Economy (Q10 / R18):</strong> All 13 robots run local-first or subscription CLI tiers with
              per-agent daily token caps and <strong>cloud_usd_cap = $0.00</strong> locked by default.
            </p>

            <section className="wf-group-block" aria-label="Per-agent fuel-ring budgets">
              <div className="wf-group-header">
                <h3 className="wf-group-title">Fuel-Ring Daily Budgets ({visibleRobots.length})</h3>
                <p className="wf-group-subtitle">Local/CLI token budget usage and $0.00 cloud cap</p>
              </div>
              <div className="wf-fuel-grid" role="list" aria-label="Agent budget gauges">
                {visibleRobots.map((bot) => {
                  const gauge = computeFuelGauge(bot.budget);
                  const arc = computeRingArc(gauge.tokenPct, 22);
                  return (
                    <article
                      key={bot.id}
                      className="wf-fuel-card"
                      role="listitem"
                      data-fuel-robot={bot.id}
                    >
                      <div
                        className="wf-ring-wrap"
                        role="img"
                        aria-label={`${bot.robot} token budget ${gauge.tokenPct}% used`}
                      >
                        <svg className="wf-ring-svg" viewBox="0 0 56 56" aria-hidden="true">
                          <circle className="wf-ring-track" cx="28" cy="28" r="22" />
                          <circle
                            className={`wf-ring-arc tone-${gauge.statusTone}`}
                            cx="28"
                            cy="28"
                            r="22"
                            strokeDasharray={arc.dashArray}
                            strokeDashoffset={arc.dashOffset}
                          />
                        </svg>
                        <span className="wf-ring-pct">{gauge.tokenPct}%</span>
                      </div>
                      <div className="wf-fuel-info">
                        <h4 className="wf-fuel-title">{bot.robot}</h4>
                        <p className="wf-fuel-line">{gauge.tokenLabel}</p>
                        <p className="wf-fuel-line">
                          {gauge.toolLabel} · {bot.budget.tierLabel}
                        </p>
                        <span className="wf-cloud-cap">{gauge.cloudCapLabel}</span>
                      </div>
                    </article>
                  );
                })}
              </div>
            </section>

            <section className="wf-group-block" aria-label="Workforce leaderboard">
              <div className="wf-group-header">
                <h3 className="wf-group-title">Workforce Leaderboard</h3>
                <p className="wf-group-subtitle">Tasks merged, eval pass rate, and zero-incident streak</p>
              </div>

              <div className="wf-toolbar">
                <div className="wf-chips" role="group" aria-label="Sort leaderboard by metric">
                  {LEADERBOARD_SORTS.map((opt) => (
                    <button
                      key={opt.value}
                      type="button"
                      className="wf-chip"
                      aria-pressed={state.leaderboardSort === opt.value}
                      onClick={() => dispatch({ type: "SET_LEADERBOARD_SORT", sortBy: opt.value })}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
                <select
                  className="wf-select"
                  aria-label="Filter leaderboard workforce"
                  value={state.leaderboardWorkforce}
                  onChange={(e) =>
                    dispatch({
                      type: "SET_LEADERBOARD_WORKFORCE",
                      workforce: e.target.value as "all" | WorkforceKind,
                    })
                  }
                >
                  <option value="all">All Workforces</option>
                  <option value="builders">Builders Only</option>
                  <option value="operators">Operators Only</option>
                </select>
              </div>

              <div
                className="wf-table-wrap"
                role="region"
                aria-label="Scrollable robot performance leaderboard"
                tabIndex={0}
              >
                <table className="wf-table" aria-label="Robot performance leaderboard">
                  <thead>
                    <tr>
                      <th scope="col">#</th>
                      <th scope="col">Robot</th>
                      <th scope="col">Merged</th>
                      <th scope="col">Eval Pass</th>
                      <th scope="col">Zero-Inc Streak</th>
                      <th scope="col">Harness</th>
                    </tr>
                  </thead>
                  <tbody>
                    {leaderboardRows.map((row) => (
                      <tr key={row.id}>
                        <td className="wf-mono">{row.rank}</td>
                        <td>
                          <strong>{row.robot}</strong>
                        </td>
                        <td className="wf-mono">{row.tasksMerged}</td>
                        <td className="wf-mono">{row.evalPassRatePct.toFixed(1)}%</td>
                        <td className="wf-mono">{row.zeroIncidentStreakDays}d</td>
                        <td className="wf-mono">v{row.harnessVersion}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </div>
        )}

        {/* TAB 3: APPROVAL TRAY */}
        {state.activeTab === "approval-tray" && (
          <div
            id={`${uid}-panel-approval-tray`}
            role="tabpanel"
            aria-labelledby={`${uid}-tab-approval-tray`}
            className="wf-section"
          >
            {!ownerUnlocked ? (
              <div className="wf-notice tone-warn" role="note" data-testid="approval-tray-locked-notice">
                <strong>Public Read-Only Boundary:</strong> Draft contents, external action payloads, and
                Approve / Reject / Defer mutations require an authenticated owner session. NEVER_SENDS guard remains
                enforced.
                {onRequestOwnerUnlock && (
                  <div className="wf-tray-actions">
                    <button type="button" className="wf-btn primary" onClick={onRequestOwnerUnlock}>
                      Sign in as Owner
                    </button>
                  </div>
                )}
              </div>
            ) : (
              <p className="wf-notice tone-info" role="note">
                <strong>NEVER_SENDS Gate (SDT-JRV-007):</strong> Operator robots only queue pending drafts. Nothing
                sends, posts, applies, or expands a tool allowlist until you explicitly approve it here.
              </p>
            )}

            <div className="wf-chips" role="group" aria-label="Filter Approval Tray by status">
              {TRAY_FILTERS.map((opt) => (
                <button
                  key={opt.value}
                  type="button"
                  className="wf-chip"
                  aria-pressed={state.trayStatusFilter === opt.value}
                  onClick={() => dispatch({ type: "SET_TRAY_FILTER", status: opt.value })}
                >
                  {opt.label}
                </button>
              ))}
            </div>

            {filteredTray.length === 0 ? (
              <p className="wf-empty">No Approval Tray items match the selected filter.</p>
            ) : (
              <div className="wf-tray-list" role="list" aria-label="Approval Tray items">
                {filteredTray.map((item) => {
                  const canDecide =
                    ownerUnlocked &&
                    (item.status === "pending" || item.status === "deferred") &&
                    state.pendingItemId !== item.id;
                  const noteValue = state.decisionNotes[item.id] ?? "";
                  return (
                    <article
                      key={item.id}
                      className={`wf-tray-card status-${item.status}`}
                      role="listitem"
                      data-tray-item-id={item.id}
                      data-tray-status={item.status}
                    >
                      <div className="wf-tray-head">
                        <h3 className="wf-tray-title">{item.title}</h3>
                        <span className={`wf-badge ${badgeToneForTrayStatus(item.status)}`}>
                          {item.status}
                        </span>
                      </div>

                      <div className="wf-tray-meta">
                        <span>{item.robot_name}</span>
                        <span aria-hidden="true">·</span>
                        <span className="wf-mono">{item.action_type}</span>
                        <span aria-hidden="true">·</span>
                        <span className="wf-mono">{item.id}</span>
                      </div>

                      <p className="wf-tray-preview">{item.preview}</p>

                      {ownerUnlocked && item.decision_note && (
                        <p className="wf-tray-meta">
                          <strong>Decision note:</strong> {item.decision_note}
                        </p>
                      )}

                      {ownerUnlocked && (item.status === "pending" || item.status === "deferred") && (
                        <input
                          type="text"
                          className="wf-input"
                          value={noteValue}
                          onChange={(e) =>
                            dispatch({
                              type: "SET_DECISION_NOTE",
                              itemId: item.id,
                              note: e.target.value,
                            })
                          }
                          placeholder="Optional decision note (audit log)..."
                          aria-label={`Decision note for ${item.id}`}
                        />
                      )}

                      <div className="wf-tray-actions">
                        <button
                          type="button"
                          className="wf-btn primary"
                          disabled={!canDecide}
                          onClick={() => void handleTrayDecision(item.id, "approve")}
                        >
                          Approve
                        </button>
                        <button
                          type="button"
                          className="wf-btn danger"
                          disabled={!canDecide}
                          onClick={() => void handleTrayDecision(item.id, "reject")}
                        >
                          Reject
                        </button>
                        <button
                          type="button"
                          className="wf-btn defer"
                          disabled={!canDecide || item.status === "deferred"}
                          onClick={() => void handleTrayDecision(item.id, "defer")}
                        >
                          Defer
                        </button>
                      </div>
                    </article>
                  );
                })}
              </div>
            )}
          </div>
        )}

        {/* TAB 4: FRIDAY IMPROVEMENT REPORT */}
        {state.activeTab === "friday-report" && (
          <div
            id={`${uid}-panel-friday-report`}
            role="tabpanel"
            aria-labelledby={`${uid}-tab-friday-report`}
            className="wf-section"
          >
            <p className="wf-notice tone-info" role="note">
              {state.fridayReport.fenceNotice}
            </p>

            <div className="wf-group-header">
              <h3 className="wf-group-title">
                Friday Improvement Report — {state.fridayReport.weekLabel}
              </h3>
              <p className="wf-group-subtitle">
                Brier {state.fridayReport.summary.brierScoreCurrent.toFixed(2)} (prev{" "}
                {state.fridayReport.summary.brierScorePrev.toFixed(2)})
              </p>
            </div>

            <div className="wf-kpi-grid" aria-label="Weekly improvement metrics">
              <div className="wf-kpi-card">
                <span className="wf-kpi-label">Adopted</span>
                <span className="wf-kpi-value tone-ok">{reportCounts.adopted}</span>
              </div>
              <div className="wf-kpi-card">
                <span className="wf-kpi-label">Rejected</span>
                <span className="wf-kpi-value tone-danger">{reportCounts.rejected}</span>
              </div>
              <div className="wf-kpi-card">
                <span className="wf-kpi-label">Rolled Back</span>
                <span className="wf-kpi-value tone-warn">{reportCounts.rolledBack}</span>
              </div>
              <div className="wf-kpi-card">
                <span className="wf-kpi-label">Builder Tasks</span>
                <span className="wf-kpi-value">{state.fridayReport.summary.builderTasksDone}</span>
              </div>
              <div className="wf-kpi-card">
                <span className="wf-kpi-label">Rework Rate</span>
                <span className="wf-kpi-value">{state.fridayReport.summary.reworkRatePct.toFixed(1)}%</span>
              </div>
              <div className="wf-kpi-card">
                <span className="wf-kpi-label">Eval Gate Pass</span>
                <span className="wf-kpi-value tone-ok">
                  {state.fridayReport.summary.evalGatePassRatePct.toFixed(1)}%
                </span>
              </div>
            </div>

            <div className="wf-chips" role="group" aria-label="Filter Friday report entries by status">
              {REPORT_FILTERS.map((opt) => (
                <button
                  key={opt.value}
                  type="button"
                  className="wf-chip"
                  aria-pressed={state.reportStatusFilter === opt.value}
                  onClick={() => dispatch({ type: "SET_REPORT_FILTER", status: opt.value })}
                >
                  {opt.label}
                </button>
              ))}
            </div>

            {filteredReportEntries.length === 0 ? (
              <p className="wf-empty">No harness improvement entries match the selected filter.</p>
            ) : (
              <div className="wf-report-list" role="list" aria-label="Harness improvement entries">
                {filteredReportEntries.map((entry) => (
                  <article
                    key={entry.id}
                    className="wf-report-card"
                    role="listitem"
                    data-harness-status={entry.status}
                  >
                    <div className="wf-tray-head">
                      <h4 className="wf-tray-title">
                        {entry.robot} · {entry.kind} v{entry.version}
                      </h4>
                      <span className={`wf-badge ${badgeToneForHarnessStatus(entry.status)}`}>
                        {entry.status}
                      </span>
                    </div>

                    <p className="wf-tray-preview">{entry.change_summary}</p>

                    <div className="wf-eval-strip">
                      <span>
                        {entry.eval.target_metric}: {entry.eval.before} -&gt; {entry.eval.after}
                      </span>
                      <span>suites_worse={entry.eval.suites_worse}</span>
                      <span>privacy={entry.eval.privacy_pass ? "PASS" : "FAIL"}</span>
                      <span>
                        cost_delta={entry.eval.cost_delta_pct >= 0 ? "+" : ""}
                        {entry.eval.cost_delta_pct}%
                      </span>
                      <span>approval={entry.approval}</span>
                    </div>

                    {entry.reason && <p className="wf-tray-meta">{entry.reason}</p>}
                  </article>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </section>
  );

  if (variant === "embedded") {
    return <div className="wf-root">{panelBody}</div>;
  }

  return (
    <div className="wf-root">
      {showLauncher && !isOpen && (
        <button
          ref={launcherRef}
          type="button"
          className="wf-launcher"
          onClick={() => setOpen(true)}
          aria-expanded={false}
          aria-controls={titleId}
        >
          <span className="wf-launcher-dot" aria-hidden="true" />
          <span>Workforce</span>
          {pendingCount > 0 && <span className="wf-launcher-badge">{pendingCount}</span>}
        </button>
      )}

      {isOpen && (
        <div
          className="wf-backdrop"
          onClick={(e) => {
            if (e.target === e.currentTarget) {
              setOpen(false);
              launcherRef.current?.focus();
            }
          }}
        >
          {panelBody}
        </div>
      )}
    </div>
  );
}
