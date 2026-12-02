import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { analyzeFiles } from "../src/hud/theme/antiSlop";
import {
  DEFAULT_13_ROBOT_ROSTER,
  DEFAULT_APPROVAL_TRAY,
  DEFAULT_FRIDAY_REPORT_ENTRIES,
  WORKFORCE_TABS,
  WorkforcePanel,
  canAccessOwnerWorkforce,
  computeFuelGauge,
  computeRingArc,
  containsPrivateLeak,
  countPendingApprovals,
  createDefaultWorkforceSnapshot,
  createInitialWorkforceState,
  createWorkforceClient,
  getWorkforcePrivacyBadge,
  rankLeaderboard,
  redactSensitiveText,
  resolveNextWorkforceTab,
  sanitizeWorkforceSnapshotForPublic,
  summarizeImprovementEntries,
  workforceReducer,
  type WorkforceSnapshot,
} from "../src/hud/Workforce";

const TEST_DIR = path.dirname(fileURLToPath(import.meta.url));
const WORKFORCE_DIR = path.resolve(TEST_DIR, "../src/hud/Workforce");

function jsonFetch(body: unknown, status = 200): typeof fetch {
  return vi.fn(async () => ({
    ok: status >= 200 && status < 300,
    status,
    headers: new Headers({ "content-type": "application/json" }),
    json: async () => body,
  })) as unknown as typeof fetch;
}

describe("SDT-UI-005 13-robot org chart, fuel-ring budgets, leaderboard & Friday report", () => {
  it("models all 13 non-human robots across Core Crew (4), Builder Deck (3), and Operator Floor (6)", () => {
    expect(DEFAULT_13_ROBOT_ROSTER).toHaveLength(13);
    expect(DEFAULT_13_ROBOT_ROSTER.every((r) => r.isHuman === false)).toBe(true);

    const core = DEFAULT_13_ROBOT_ROSTER.filter((r) => r.orgGroup === "core");
    const builders = DEFAULT_13_ROBOT_ROSTER.filter((r) => r.orgGroup === "builders");
    const operators = DEFAULT_13_ROBOT_ROSTER.filter((r) => r.orgGroup === "operators");

    expect(core).toHaveLength(4);
    expect(builders).toHaveLength(3);
    expect(operators).toHaveLength(6);

    const ids = new Set(DEFAULT_13_ROBOT_ROSTER.map((r) => r.id));
    expect(ids.size).toBe(13);
    for (const expectedId of [
      "jarvis-prime",
      "librarian-l5",
      "reel-scout",
      "chrono",
      "opus-01",
      "gemini-scout",
      "sonnet-unit",
      "career-scout",
      "radar-owl",
      "studio-cam",
      "founder-board",
      "repo-gardener",
      "sentinel",
    ]) {
      expect(ids.has(expectedId)).toBe(true);
    }

    // Default Q10 cloud_usd_cap = 0.0 across every robot
    for (const bot of DEFAULT_13_ROBOT_ROSTER) {
      expect(bot.budget.cloudUsdCap).toBe(0.0);
      expect(bot.budget.cloudUsdUsed).toBe(0.0);
      const gauge = computeFuelGauge(bot.budget);
      expect(gauge.cloudCapLocked).toBe(true);
      expect(gauge.tokenPct).toBeGreaterThanOrEqual(0);
      expect(gauge.tokenPct).toBeLessThanOrEqual(100);
      const arc = computeRingArc(gauge.tokenPct, 22);
      expect(arc.circumference).toBeGreaterThan(100);
    }
  });

  it("renders all 4 Workforce HUD tabs cleanly in owner mode", () => {
    // Tab 1: Org Chart
    const orgHtml = renderToStaticMarkup(
      createElement(WorkforcePanel, {
        open: true,
        callerScope: "owner",
        ownerAuthenticated: true,
        initialTab: "org-chart",
      }),
    );
    expect(orgHtml).toContain('role="dialog"');
    expect(orgHtml).toContain('role="tablist"');
    expect(orgHtml).toContain("Agent Workforce Command");
    expect(orgHtml).toContain("Owner Command · Unlocked");
    expect(orgHtml).toContain("13 Robots");
    expect(orgHtml).toContain("Core Crew (4)");
    expect(orgHtml).toContain("Builder Deck (3)");
    expect(orgHtml).toContain("Operator Floor (6)");
    for (const bot of DEFAULT_13_ROBOT_ROSTER) {
      expect(orgHtml).toContain(bot.robot);
    }

    // Tab 2: Budgets & Leaderboard
    const budgetHtml = renderToStaticMarkup(
      createElement(WorkforcePanel, {
        open: true,
        callerScope: "owner",
        ownerAuthenticated: true,
        initialTab: "budgets-leaderboard",
      }),
    );
    expect(budgetHtml).toContain("Fuel-Ring Daily Budgets (13)");
    expect(budgetHtml).toContain("Cloud cap $0.00 (locked)");
    expect(budgetHtml).toContain("Workforce Leaderboard");
    expect(budgetHtml).toContain("Tasks Merged");
    expect(budgetHtml).toContain("Eval Pass Rate");
    expect(budgetHtml).toContain("Zero-Incident Streak");
    expect(budgetHtml).toContain("<svg");

    // Tab 3: Approval Tray
    const trayHtml = renderToStaticMarkup(
      createElement(WorkforcePanel, {
        open: true,
        callerScope: "owner",
        ownerAuthenticated: true,
        initialTab: "approval-tray",
      }),
    );
    expect(trayHtml).toContain("NEVER_SENDS Gate");
    expect(trayHtml).toContain("Brag Studio 20s Launch Video Draft: ai-solution-builder");
    expect(trayHtml).toContain("Role Fit Brief &amp; Outreach Draft: Forward-Deployed AI Engineer");
    expect(trayHtml).toContain("4 Pending Approvals");

    // Tab 4: Friday Report
    const reportHtml = renderToStaticMarkup(
      createElement(WorkforcePanel, {
        open: true,
        callerScope: "owner",
        ownerAuthenticated: true,
        initialTab: "friday-report",
      }),
    );
    expect(reportHtml).toContain("Friday Improvement Report — 2026-W49");
    expect(reportHtml).toContain("R23 Safety Fence Active");
    expect(reportHtml).toContain("adopted");
    expect(reportHtml).toContain("rejected");
    expect(reportHtml).toContain("rolled-back");
    expect(reportHtml).toContain("Librarian-L5");
    expect(reportHtml).toContain("Chrono");
  });

  it("ranks the leaderboard accurately across tasksMerged, evalPassRatePct, and zeroIncidentStreakDays", () => {
    const byMerged = rankLeaderboard(DEFAULT_13_ROBOT_ROSTER, "tasksMerged");
    expect(byMerged).toHaveLength(13);
    expect(byMerged[0].id).toBe("opus-01");
    expect(byMerged[0].rank).toBe(1);

    const byEval = rankLeaderboard(DEFAULT_13_ROBOT_ROSTER, "evalPassRatePct");
    expect(byEval[0].id).toBe("sentinel");
    expect(byEval[0].evalPassRatePct).toBe(99.6);

    const byStreak = rankLeaderboard(DEFAULT_13_ROBOT_ROSTER, "zeroIncidentStreakDays");
    expect(byStreak[0].id).toBe("sentinel");
    expect(byStreak[0].zeroIncidentStreakDays).toBe(45);

    const buildersOnly = rankLeaderboard(DEFAULT_13_ROBOT_ROSTER, "tasksMerged", "builders");
    expect(buildersOnly).toHaveLength(3);
    expect(buildersOnly.every((r) => r.workforce === "builders")).toBe(true);
  });

  it("summarizes Friday Improvement Report entries consistently", () => {
    const summary = summarizeImprovementEntries(DEFAULT_FRIDAY_REPORT_ENTRIES);
    expect(summary).toEqual({
      adopted: 2,
      rejected: 1,
      rolledBack: 1,
      proposed: 1,
    });
  });
});

describe("SDT-UI-005 Approval Tray immediate mutations (approve / reject / defer)", () => {
  it("approving, rejecting, and deferring fixture items immediately updates badge count, status, and rendered tray", () => {
    let state = createInitialWorkforceState({
      open: true,
      activeTab: "approval-tray",
      callerScope: "owner",
      ownerAuthenticated: true,
    });

    const initialPending = countPendingApprovals(state.approvalTray);
    expect(initialPending).toBe(DEFAULT_APPROVAL_TRAY.length);
    expect(initialPending).toBe(4);

    // 1. Approve first item with audit note
    state = workforceReducer(state, {
      type: "SET_DECISION_NOTE",
      itemId: "apr-studio-001",
      note: "Verified poster and privacy scan.",
    });
    state = workforceReducer(state, {
      type: "APPROVE_TRAY_ITEM",
      itemId: "apr-studio-001",
      decidedAt: "2026-12-02T08:00:00Z",
    });

    expect(countPendingApprovals(state.approvalTray)).toBe(3);
    const approved = state.approvalTray.find((i) => i.id === "apr-studio-001")!;
    expect(approved.status).toBe("approved");
    expect(approved.decision_note).toBe("Verified poster and privacy scan.");
    expect(state.statusAnnouncement).toContain("Approved Studio-Cam item");
    expect(state.statusAnnouncement).toContain("3 pending");

    // 2. Reject second item
    state = workforceReducer(state, {
      type: "REJECT_TRAY_ITEM",
      itemId: "apr-career-002",
      note: "Skip hybrid role this week.",
      decidedAt: "2026-12-02T08:01:00Z",
    });

    expect(countPendingApprovals(state.approvalTray)).toBe(2);
    const rejected = state.approvalTray.find((i) => i.id === "apr-career-002")!;
    expect(rejected.status).toBe("rejected");
    expect(rejected.decision_note).toBe("Skip hybrid role this week.");
    expect(state.statusAnnouncement).toContain("2 pending");

    // 3. Defer third item
    state = workforceReducer(state, {
      type: "DEFER_TRAY_ITEM",
      itemId: "apr-garden-003",
      decidedAt: "2026-12-02T08:02:00Z",
    });

    expect(countPendingApprovals(state.approvalTray)).toBe(1);
    expect(state.approvalTray.find((i) => i.id === "apr-garden-003")?.status).toBe("deferred");

    // 4. Attempting to re-approve an already-approved item is refused cleanly
    const reAttempt = workforceReducer(state, {
      type: "APPROVE_TRAY_ITEM",
      itemId: "apr-studio-001",
    });
    expect(reAttempt.errorMessage).toContain("already approved");

    // 5. Updated snapshot reflects the new badge count & statuses immediately in rendered DOM
    const updatedSnapshot: WorkforceSnapshot = {
      updatedAt: state.updatedAt,
      audience: "owner",
      robots: state.robots,
      approvalTray: state.approvalTray,
      fridayReport: state.fridayReport,
    };
    const html = renderToStaticMarkup(
      createElement(WorkforcePanel, {
        open: true,
        callerScope: "owner",
        ownerAuthenticated: true,
        initialTab: "approval-tray",
        initialSnapshot: updatedSnapshot,
      }),
    );
    expect(html).toContain("1 Pending Approvals");
    expect(html).toContain('data-tray-item-id="apr-studio-001" data-tray-status="approved"');
    expect(html).toContain('data-tray-item-id="apr-career-002" data-tray-status="rejected"');
    expect(html).toContain('data-tray-item-id="apr-garden-003" data-tray-status="deferred"');
  });

  it("posts owner approve/reject calls with Bearer token and locks on 403", async () => {
    const fetchSpy = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const headers = (init?.headers ?? {}) as Record<string, string>;
      expect(headers.Authorization).toBe("Bearer owner-session-token");

      if (url.endsWith("/approvals/apr-studio-001/approve")) {
        return {
          ok: true,
          status: 200,
          headers: new Headers({ "content-type": "application/json" }),
          json: async () => ({
            ...DEFAULT_APPROVAL_TRAY[0],
            status: "approved",
            decided_at: "2026-12-02T08:10:00Z",
            decision_note: "Ship it",
          }),
        };
      }
      return {
        ok: false,
        status: 403,
        headers: new Headers({ "content-type": "application/json" }),
        json: async () => ({ detail: "owner only" }),
      };
    }) as unknown as typeof fetch;

    const ownerClient = createWorkforceClient({
      baseUrl: "http://127.0.0.1:8140",
      scope: "owner",
      ownerAuthenticated: true,
      token: "owner-session-token",
      fetchImpl: fetchSpy,
    });

    const approved = await ownerClient.approveItem("apr-studio-001", "Ship it");
    expect(approved.ok).toBe(true);
    expect(approved.locked).toBe(false);
    expect(approved.item?.status).toBe("approved");

    const denied = await ownerClient.rejectItem("apr-career-002", "Nope");
    expect(denied.ok).toBe(false);
    expect(denied.locked).toBe(true);
  });
});

describe("SDT-UI-005 public/visitor privacy boundary & fail-closed redaction (R16/R21)", () => {
  it("redacts private task titles, draft previews, and disables approve/reject/defer in visitor mode", () => {
    const secretVault = ["private", "vault"].join("_") + "/SecondBrain/secret.md";
    const secretEmail = ["owner.private", "example.invalid"].join("@");
    const secretCanary = ["SDT", "CANARY", "0123456789abcdef"].join("-");

    const contaminatedSnapshot: WorkforceSnapshot = {
      ...createDefaultWorkforceSnapshot("owner"),
      robots: DEFAULT_13_ROBOT_ROSTER.map((bot, i) =>
        i === 0
          ? {
              ...bot,
              task: `PRIVATE-TASK-SECRET from ${secretVault}`,
              intention: `Emailing ${secretEmail} with ${secretCanary}`,
            }
          : bot,
      ),
      approvalTray: [
        {
          ...DEFAULT_APPROVAL_TRAY[0],
          title: "CONFIDENTIAL-OUTREACH-TITLE",
          preview: `Draft referencing ${secretVault} and ${secretEmail}`,
        },
      ],
    };

    // Org chart in visitor mode MUST redact private tasks & intentions
    const visitorOrgHtml = renderToStaticMarkup(
      createElement(WorkforcePanel, {
        open: true,
        callerScope: "visitor",
        ownerAuthenticated: false,
        initialTab: "org-chart",
        initialSnapshot: contaminatedSnapshot,
      }),
    );
    expect(visitorOrgHtml).toContain("Public Mode · Read-Only");
    expect(visitorOrgHtml).not.toContain("PRIVATE-TASK-SECRET");
    expect(visitorOrgHtml).not.toContain(secretVault);
    expect(visitorOrgHtml).not.toContain(secretEmail);
    expect(visitorOrgHtml).not.toContain(secretCanary);

    // Approval Tray in visitor mode MUST redact draft details and disable owner-only buttons
    const visitorTrayHtml = renderToStaticMarkup(
      createElement(WorkforcePanel, {
        open: true,
        callerScope: "visitor",
        ownerAuthenticated: false,
        initialTab: "approval-tray",
        initialSnapshot: contaminatedSnapshot,
      }),
    );
    expect(visitorTrayHtml).toContain("Public Read-Only Boundary");
    expect(visitorTrayHtml).toContain("Owner review item (redacted in public mode)");
    expect(visitorTrayHtml).not.toContain("CONFIDENTIAL-OUTREACH-TITLE");
    expect(visitorTrayHtml).not.toContain(secretVault);
    expect(visitorTrayHtml).not.toContain(secretEmail);
    // Every Approve / Reject / Defer button in visitor mode MUST carry `disabled=""`
    expect(visitorTrayHtml).toMatch(/<button[^>]*disabled=""[^>]*>Approve<\/button>/);
    expect(visitorTrayHtml).toMatch(/<button[^>]*disabled=""[^>]*>Reject<\/button>/);
    expect(visitorTrayHtml).toMatch(/<button[^>]*disabled=""[^>]*>Defer<\/button>/);

    // Pure sanitizer & leak detector checks
    expect(containsPrivateLeak(`Path: ${secretVault}`)).toBe(true);
    expect(containsPrivateLeak(`Contact: ${secretEmail}`)).toBe(true);
    expect(containsPrivateLeak(`Token: ${secretCanary}`)).toBe(true);
    expect(redactSensitiveText(`Leak ${secretVault} ${secretEmail}`)).not.toContain(secretVault);
    expect(redactSensitiveText(`Leak ${secretVault} ${secretEmail}`)).not.toContain(secretEmail);

    const sanitized = sanitizeWorkforceSnapshotForPublic(contaminatedSnapshot);
    expect(sanitized.audience).toBe("public");
    expect(sanitized.robots.every((r) => r.task === null && r.intention === null)).toBe(true);
    expect(sanitized.approvalTray[0].payload).toEqual({});
  });

  it("blocks owner mutations in reducer and client when caller is visitor or unauthenticated", async () => {
    const visitorState = createInitialWorkforceState({
      open: true,
      activeTab: "approval-tray",
      callerScope: "visitor",
      ownerAuthenticated: false,
    });
    expect(canAccessOwnerWorkforce(visitorState.callerScope, visitorState.ownerAuthenticated)).toBe(false);
    expect(getWorkforcePrivacyBadge("visitor", false).label).toBe("Public Mode · Read-Only");

    const blockedApprove = workforceReducer(visitorState, {
      type: "APPROVE_TRAY_ITEM",
      itemId: "apr-studio-001",
    });
    expect(blockedApprove.errorMessage).toContain("Owner authentication required");
    expect(blockedApprove.approvalTray.find((i) => i.id === "apr-studio-001")?.status).toBe("pending");

    const blockedReject = workforceReducer(visitorState, {
      type: "REJECT_TRAY_ITEM",
      itemId: "apr-studio-001",
    });
    expect(blockedReject.errorMessage).toContain("Owner authentication required");
    expect(blockedReject.approvalTray.find((i) => i.id === "apr-studio-001")?.status).toBe("pending");

    // Client never touches network for visitor mutations
    const spyFetch = jsonFetch({ ok: true });
    const visitorClient = createWorkforceClient({
      scope: "visitor",
      ownerAuthenticated: false,
      fetchImpl: spyFetch,
    });
    const resApprove = await visitorClient.approveItem("apr-studio-001");
    const resReject = await visitorClient.rejectItem("apr-studio-001");
    expect(resApprove.ok).toBe(false);
    expect(resApprove.locked).toBe(true);
    expect(resReject.ok).toBe(false);
    expect(resReject.locked).toBe(true);
    expect(spyFetch).not.toHaveBeenCalled();

    // Downgrading owner -> visitor purges private task details immediately
    let ownerState = createInitialWorkforceState({
      open: true,
      callerScope: "owner",
      ownerAuthenticated: true,
    });
    expect(ownerState.robots.some((r) => r.task !== null)).toBe(true);
    ownerState = workforceReducer(ownerState, {
      type: "SET_SCOPE",
      scope: "visitor",
      ownerAuthenticated: false,
    });
    expect(ownerState.ownerAuthenticated).toBe(false);
    expect(ownerState.robots.every((r) => r.task === null && r.intention === null)).toBe(true);
  });
});

describe("SDT-UI-005 tab switching, keyboard Escape close & anti-slop quality gate", () => {
  it("switches cleanly across all 4 tabs and supports Arrow/Home/End navigation plus Escape close", () => {
    expect(WORKFORCE_TABS.map((t) => t.id)).toEqual([
      "org-chart",
      "budgets-leaderboard",
      "approval-tray",
      "friday-report",
    ]);

    let state = createInitialWorkforceState({ open: true, activeTab: "org-chart" });
    expect(state.open).toBe(true);

    // ArrowRight wraps cleanly through all 4 tabs
    let tab = state.activeTab;
    tab = resolveNextWorkforceTab(tab, "ArrowRight");
    expect(tab).toBe("budgets-leaderboard");
    state = workforceReducer(state, { type: "SET_TAB", tab });
    expect(state.activeTab).toBe("budgets-leaderboard");

    tab = resolveNextWorkforceTab(tab, "ArrowRight");
    expect(tab).toBe("approval-tray");
    state = workforceReducer(state, { type: "SET_TAB", tab });
    expect(state.activeTab).toBe("approval-tray");

    tab = resolveNextWorkforceTab(tab, "ArrowRight");
    expect(tab).toBe("friday-report");
    state = workforceReducer(state, { type: "SET_TAB", tab });
    expect(state.activeTab).toBe("friday-report");

    tab = resolveNextWorkforceTab(tab, "ArrowRight");
    expect(tab).toBe("org-chart");

    expect(resolveNextWorkforceTab("org-chart", "ArrowLeft")).toBe("friday-report");
    expect(resolveNextWorkforceTab("approval-tray", "Home")).toBe("org-chart");
    expect(resolveNextWorkforceTab("org-chart", "End")).toBe("friday-report");

    // Keyboard Escape closes the drawer panel
    const closed = workforceReducer(state, { type: "CLOSE" });
    expect(closed.open).toBe(false);

    // Closed drawer renders launcher button (with pending badge) and hides dialog
    const closedHtml = renderToStaticMarkup(
      createElement(WorkforcePanel, {
        open: false,
        callerScope: "owner",
        ownerAuthenticated: true,
      }),
    );
    expect(closedHtml).not.toContain('role="dialog"');
    expect(closedHtml).toContain("Workforce");
    expect(closedHtml).toContain("wf-launcher");
  });

  it("passes the SDT-UI-006 static anti-slop gate with 0 errors across all Workforce HUD files", () => {
    const filenames = ["model.ts", "WorkforcePanel.tsx", "workforce.css", "index.ts"];
    const inputs = filenames.map((name) => ({
      file: `apps/world/src/hud/Workforce/${name}`,
      content: fs.readFileSync(path.join(WORKFORCE_DIR, name), "utf8"),
    }));
    const report = analyzeFiles(inputs);
    expect(report.findings).toEqual([]);
    expect(report.passed).toBe(true);
    expect(report.errorCount).toBe(0);
  });
});
