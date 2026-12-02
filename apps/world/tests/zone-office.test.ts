import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import type { AgentTelemetry } from "../../../packages/world-data/generated/ts/agent-telemetry";
import { catalog as defaultHubCatalog, wallTiles, type Skill } from "../src/hub/data";
import { MAX_TRIANGLES_PER_ROBOT } from "../src/world/agents/factory";
import {
  AgentOffice,
  auditOfficePublicPrivacy,
  buildAgentOfficeModel,
  BUILDER_DECK_ELEVATION,
  BUILDER_DESK_IDS,
  buildOfficeSkillWall,
  estimateOfficeDrawCalls,
  evaluateWorkPacketPosition,
  mapToOfficePublicState,
  OFFICE_ANCHOR,
  OFFICE_MAX_DRAW_CALLS,
  OFFICE_PUBLIC_STATES,
  OFFICE_WORLD_DRAW_CALL_CEILING,
  OFFICE_ZONE_ID,
  OPERATOR_DESK_IDS,
  OPERATOR_FLOOR_ELEVATION,
  resolveOfficeDeskId,
  validateOfficeLayout,
  type ApprovalItemFixture,
  type BoardTaskFixture,
} from "../src/world/zones/office";
import { AgentOffice as ReexportedAgentOffice } from "../src/world/zones/AgentOffice";

const APP_ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");

describe("Zone 7 Agent Office anchor, re-export & R13 pure logic isolation", () => {
  it("anchors SE at (36, 0, 32), keeps model.ts free of Three.js/React, and exposes thin re-export", () => {
    expect(OFFICE_ZONE_ID).toBe("Z7");
    expect(OFFICE_ANCHOR).toEqual([36, 0, 32]);
    expect(ReexportedAgentOffice).toBe(AgentOffice);

    const modelSource = readFileSync(
      join(APP_ROOT, "src/world/zones/office/model.ts"),
      "utf8",
    );
    expect(modelSource).not.toMatch(/from\s+["']three/);
    expect(modelSource).not.toMatch(/from\s+["']react/);
    expect(modelSource).not.toMatch(/from\s+["']@react-three/);
    // Guard against esbuild constant-folded forbidden literals (AGENTS.md R16).
    expect(modelSource).not.toContain(["\"private\"", "\"_vault\""].join(" + "));
  });

  it("constructs two-tier Builder Deck (4) + Operator Floor (6) desks with R15 non-human Robot Factory recipes", () => {
    const model = buildAgentOfficeModel();
    expect(model.anchor).toEqual([36, 0, 32]);
    expect(model.builderDesks.map((d) => d.id)).toEqual([...BUILDER_DESK_IDS]);
    expect(model.operatorDesks.map((d) => d.id)).toEqual([...OPERATOR_DESK_IDS]);
    expect(model.desks).toHaveLength(10);

    for (const desk of model.builderDesks) {
      expect(desk.tier).toBe("builder-deck");
      expect(desk.positionLocal[1]).toBe(BUILDER_DECK_ELEVATION);
      expect(desk.positionWorld[0]).toBeCloseTo(OFFICE_ANCHOR[0] + desk.positionLocal[0], 3);
      expect(desk.positionWorld[1]).toBeCloseTo(OFFICE_ANCHOR[1] + desk.positionLocal[1], 3);
      expect(desk.positionWorld[2]).toBeCloseTo(OFFICE_ANCHOR[2] + desk.positionLocal[2], 3);
    }

    for (const desk of model.operatorDesks) {
      expect(desk.tier).toBe("operator-floor");
      expect(desk.positionLocal[1]).toBe(OPERATOR_FLOOR_ELEVATION);
    }

    // AGENTS.md R15: every agent desk hosts a strictly non-human Robot Factory entity.
    for (const desk of model.desks) {
      expect(desk.r15RoboticOnly).toBe(true);
      expect(desk.isHuman).toBe(false);
      expect(desk.robotRecipe.isHuman).toBe(false);
      expect(desk.robotRecipe.assembledTriangles).toBeLessThanOrEqual(MAX_TRIANGLES_PER_ROBOT);
    }

    const layoutCheck = validateOfficeLayout(model);
    expect(layoutCheck.ok, layoutCheck.violations.join("; ")).toBe(true);
    expect(layoutCheck.violations).toEqual([]);
  });
});

describe("Board + telemetry fixtures drive all desks and Approval Desk", () => {
  it("maps board tasks, telemetry events, aliases & approval tray items across all 10 desks", () => {
    const boardTasks: BoardTaskFixture[] = [
      { id: "SDT-WLD-007", agent: "claude", status: "in_progress", title: "Build Agent Office floor", intention: "Wire Builder Deck & Skill Wall", targetAgent: "sonnet" },
      { id: "SDT-IMG-002", agent: "gemini", status: "review", title: "Bake office trim textures", targetAgent: "claude" },
      { id: "SDT-QA-008", agent: "sonnet", status: "done", title: "Verify office draw calls" },
      { id: "SDT-JRV-010", agent: "librarian", status: "queued", title: "Index knowledge graph delta" },
      { id: "SDT-OP-01", agent: "sentinel", status: "healthy", title: "Privacy gate clean" },
      { id: "SDT-OP-02", agent: "pulse", status: "active", title: "Refresh repo pulse", targetAgent: "curator" },
      { id: "SDT-OP-03", agent: "scout", status: "queued", title: "Scan daily research radar" },
      { id: "SDT-OP-04", agent: "curator", status: "review", title: "Curate skill packs", awaitingApproval: true },
      { id: "SDT-OP-05", agent: "scribe", status: "active", title: "Draft weekly milestone devlog", awaitingApproval: true },
      { id: "SDT-OP-06", agent: "steward", status: "idle", title: "Watch daily quota envelope" },
    ];

    const telemetry: AgentTelemetry = {
      schema: "sdt.agent-telemetry/1",
      audience: "owner",
      updated_at: "2026-12-02T08:00:00Z",
      agents: [
        { id: "claude", robot: "Opus-01", workforce: "builders", state: "working", task: "SDT-WLD-007", parent: null, fuel: { used: 420, budget: 1000 }, harness_version: 3 },
        { id: "gemini", robot: "Gemini-Scout", workforce: "builders", state: "reviewing", task: "SDT-IMG-002", parent: null, fuel: { used: 250, budget: 1000 }, harness_version: 2 },
        { id: "sonnet", robot: "Sonnet-Unit", workforce: "builders", state: "done", task: "SDT-QA-008", parent: null, fuel: { used: 180, budget: 1000 }, harness_version: 2 },
        { id: "librarian", robot: "Librarian-L5", workforce: "operators", state: "paused", task: "SDT-JRV-010", parent: null, fuel: { used: 600, budget: 1000 }, harness_version: 5 },
        { id: "sentinel", robot: "Sentinel", workforce: "operators", state: "done", task: "SDT-OP-01", parent: null, fuel: { used: 90, budget: 1000 }, harness_version: 3 },
        { id: "repo-gardener", robot: "Repo-Gardener", workforce: "operators", state: "working", task: "SDT-OP-02", parent: null, fuel: { used: 310, budget: 1000 }, harness_version: 2 },
        { id: "career-scout", robot: "Career-Scout", workforce: "operators", state: "paused", task: "SDT-OP-03", parent: null, fuel: { used: 150, budget: 1000 }, harness_version: 1 },
        { id: "founder-board", robot: "Founder Board", workforce: "operators", state: "reviewing", task: "SDT-OP-04", parent: null, fuel: { used: 220, budget: 1000 }, harness_version: 2 },
        { id: "studio-cam", robot: "Studio-Cam", workforce: "operators", state: "working", task: "SDT-OP-05", parent: null, fuel: { used: 500, budget: 1000 }, harness_version: 1 },
        { id: "jarvis-prime", robot: "Jarvis Prime", workforce: "operators", state: "idle", task: null, parent: null, fuel: { used: 120, budget: 1000 }, harness_version: 4 },
      ],
    };

    const approvalItems: ApprovalItemFixture[] = [
      {
        id: "APR-01",
        agent: "studio-cam",
        kind: "publish",
        title: "Publish launch trailer clip",
        summary: "20s showcase reel awaiting owner approval",
        priority: "urgent",
      },
    ];

    // Check alias resolution directly.
    expect(resolveOfficeDeskId("opus-01")).toBe("claude");
    expect(resolveOfficeDeskId("repo-gardener")).toBe("pulse");
    expect(resolveOfficeDeskId("career-scout")).toBe("scout");
    expect(resolveOfficeDeskId("studio-cam")).toBe("scribe");
    expect(resolveOfficeDeskId("jarvis-prime")).toBe("steward");

    const ownerModel = buildAgentOfficeModel({
      visibilityMode: "owner",
      boardTasks,
      telemetry,
      approvalItems,
    });

    const stateByDesk = Object.fromEntries(ownerModel.desks.map((d) => [d.id, d.state]));
    expect(stateByDesk).toEqual({
      claude: "active",
      gemini: "review",
      sonnet: "healthy",
      librarian: "queued",
      sentinel: "healthy",
      pulse: "active",
      scout: "queued",
      curator: "review",
      scribe: "active",
      steward: "idle",
    });

    const claudeDesk = ownerModel.desks.find((d) => d.id === "claude")!;
    expect(claudeDesk.harnessVersion).toBe(3);
    expect(claudeDesk.fuelRatio).toBe(0.42);
    expect(claudeDesk.intentionCard.taskId).toBe("SDT-WLD-007");
    expect(claudeDesk.intentionCard.headline).toBe("Wire Builder Deck & Skill Wall");
    expect(claudeDesk.intentionCard.redacted).toBe(false);

    // 1 explicit approvalItem + 2 boardTasks with awaitingApproval === true => 3 pending items.
    expect(ownerModel.approvalDesk.pendingCount).toBe(3);
    expect(ownerModel.approvalDesk.hasPending).toBe(true);
    expect(ownerModel.approvalDesk.status).toBe("urgent");
    expect(ownerModel.approvalDesk.ownerApprovalRequired).toBe(true);
    expect(ownerModel.approvalDesk.items[0].title).toBe("Publish launch trailer clip");

    // Empty approval queue reports clear status.
    const clearModel = buildAgentOfficeModel({ visibilityMode: "public", boardTasks: [], approvalItems: [] });
    expect(clearModel.approvalDesk.pendingCount).toBe(0);
    expect(clearModel.approvalDesk.hasPending).toBe(false);
    expect(clearModel.approvalDesk.status).toBe("clear");
    expect(clearModel.approvalDesk.ownerApprovalRequired).toBe(false);
  });
});

describe("Public mode fail-closed telemetry sanitization (AGENTS.md R16/R21)", () => {
  it("strips all raw private titles, emails, file paths, and secret identifiers in public/visitor mode", () => {
    const fakeVaultPath = [
      ["private", "vault"].join("_"),
      "SecondBrain",
      ["00", "inbox"].join("-"),
      "salary-negotiation.md",
    ].join("/");
    const fakeLocalPath = ["C:", "Users", "alice", "Documents", "tax-return.pdf"].join("\\");
    const fakeEmail = ["confidential.contact", "private-corp.org"].join("@");
    const fakeKey = ["sk", "LiveSecretToken9876543210ABC"].join("-");
    const secretTitle = `Prepare NDA reply for ${fakeEmail} using ${fakeVaultPath}`;

    const sensitiveBoardTasks: BoardTaskFixture[] = [
      {
        id: "PRIV-991",
        agent: "claude",
        status: "in_progress",
        title: secretTitle,
        intention: `Read ${fakeLocalPath} with ${fakeKey}`,
        targetAgent: "sentinel",
        awaitingApproval: true,
        notes: `Personal note referencing ${fakeVaultPath}`,
        filePath: fakeLocalPath,
        email: fakeEmail,
      },
      {
        id: "PRIV-992",
        agent: "scribe",
        status: "reviewing",
        title: `Email draft to ${fakeEmail}`,
        intention: "Confidential outreach draft",
      },
    ];

    const sensitiveApprovals: ApprovalItemFixture[] = [
      {
        id: "APR-SECRET-77",
        agent: "scribe",
        kind: "send",
        title: `Send confidential email to ${fakeEmail}`,
        summary: `Attachment from ${fakeLocalPath} (${fakeKey})`,
        priority: "urgent",
        filePath: fakeLocalPath,
        email: fakeEmail,
      },
    ];

    const sensitiveTelemetry = [
      {
        id: "claude",
        state: "working",
        task: secretTitle,
        notes: fakeVaultPath,
        filePath: fakeLocalPath,
        promptSnippet: fakeKey,
      },
      {
        id: "sentinel",
        state: "error",
        task: `Alert on ${fakeVaultPath}`,
      },
    ];

    // Default (omitted), "public", and "visitor" MUST all fail closed to public mode.
    for (const mode of [undefined, "public", "visitor"] as const) {
      const pub = buildAgentOfficeModel({
        visibilityMode: mode,
        boardTasks: sensitiveBoardTasks,
        approvalItems: sensitiveApprovals,
        telemetry: sensitiveTelemetry,
      });

      expect(pub.visibilityMode).toBe("public");

      // Only the 5 safe generic states may appear.
      const allowed = new Set<string>(OFFICE_PUBLIC_STATES);
      for (const desk of pub.desks) {
        expect(allowed.has(desk.state)).toBe(true);
        expect(desk.intentionCard.taskId).toBeNull();
        expect(desk.intentionCard.taskTitle).toBeNull();
        expect(desk.intentionCard.redacted).toBe(true);
      }

      // Approval Desk exposes safe pending count & category only — never raw titles or summaries.
      expect(pub.approvalDesk.pendingCount).toBe(2);
      for (const item of pub.approvalDesk.items) {
        expect(item.title).toBeNull();
        expect(item.summary).toBeNull();
        expect(item.redacted).toBe(true);
      }

      // Gliding work packets carry no raw taskId or secret text.
      for (const packet of pub.packets) {
        expect(packet.taskId).toBeNull();
      }

      const serialized = JSON.stringify(pub);
      expect(serialized).not.toContain(fakeEmail);
      expect(serialized).not.toContain(fakeVaultPath);
      expect(serialized).not.toContain(fakeLocalPath);
      expect(serialized).not.toContain(fakeKey);
      expect(serialized).not.toContain("PRIV-991");
      expect(serialized).not.toContain("APR-SECRET-77");
      expect(serialized).not.toContain("salary-negotiation");
      expect(serialized).not.toContain("Confidential outreach");

      const audit = auditOfficePublicPrivacy(pub);
      expect(audit.clean, audit.violations.join("; ")).toBe(true);
      expect(audit.violations).toEqual([]);
    }

    // Verify all generic state mappings stay inside the 5 allowed public states.
    for (const raw of ["idle", "working", "in_progress", "review", "reviewing", "queued", "blocked", "paused", "error", "done", "healthy", "unknown"]) {
      expect(OFFICE_PUBLIC_STATES).toContain(mapToOfficePublicState(raw));
    }
  });
});

describe("3D Skill Wall driven by wallTiles() from apps/world/src/hub/data.ts", () => {
  it("projects every tile from default Agent Hub catalog 1:1 with wallTiles()", () => {
    const expectedRawTiles = wallTiles(defaultHubCatalog.skills, 6);
    const model = buildAgentOfficeModel();

    expect(model.skillWall.tiles.length).toBe(expectedRawTiles.length);
    expect(model.skillWall.tiles.length).toBeGreaterThan(0);

    model.skillWall.tiles.forEach((tile, i) => {
      const raw = expectedRawTiles[i];
      expect(tile.skill).toBe(raw.skill);
      expect(tile.pack).toBe(raw.pack);
      expect(tile.col).toBe(raw.col);
      expect(tile.row).toBe(raw.row);
      expect(tile.robots).toEqual(raw.robots);
      expect(tile.size[0]).toBeGreaterThan(0);
      expect(tile.size[1]).toBeGreaterThan(0);
    });

    // At least Claude, Gemini, and Librarian desks receive mapped skills from the real catalog.
    const claude = model.desks.find((d) => d.id === "claude")!;
    const gemini = model.desks.find((d) => d.id === "gemini")!;
    const librarian = model.desks.find((d) => d.id === "librarian")!;
    expect(claude.skillCount + gemini.skillCount + librarian.skillCount).toBeGreaterThan(0);
  });

  it("accepts a custom skills catalog input and keeps tile layout deterministic", () => {
    const customSkills: Skill[] = [
      {
        name: "alpha-skill",
        description: "Test skill alpha",
        path: ".agents/skills/pack-a/alpha-skill/SKILL.md",
        pack: "pack-a",
        origin: "sdt",
        upstream: null,
        commit: null,
        licence: "MIT",
        internal: false,
        portable: true,
        scripts: 0,
        flags: [],
        areas: ["WLD"],
        robots: ["claude", "sentinel"],
      },
      {
        name: "beta-skill",
        description: "Test skill beta",
        path: ".agents/skills/pack-b/beta-skill/SKILL.md",
        pack: "pack-b",
        origin: "sdt",
        upstream: null,
        commit: null,
        licence: "MIT",
        internal: false,
        portable: true,
        scripts: 0,
        flags: [],
        areas: ["QA"],
        robots: ["sonnet", "studio-cam"],
      },
    ];

    const wallA = buildOfficeSkillWall(customSkills, OFFICE_ANCHOR, 4);
    const wallB = buildOfficeSkillWall([...customSkills].reverse(), OFFICE_ANCHOR, 4);

    expect(wallA.tiles).toHaveLength(2);
    expect(wallA).toEqual(wallB);
    expect(wallA.tiles[0].skill).toBe("alpha-skill");
    expect(wallA.tiles[0].deskIds).toEqual(["claude", "sentinel"]);
    expect(wallA.tiles[1].skill).toBe("beta-skill");
    expect(wallA.tiles[1].deskIds).toEqual(["sonnet", "scribe"]);
    // One-column gap between pack-a (col 0) and pack-b (col 2).
    expect(wallA.tiles[0].col).toBe(0);
    expect(wallA.tiles[1].col).toBe(2);
  });
});

describe("Draw-call budget verification (AGENTS.md R14 — strictly <= 6 draw calls, < 90 world budget)", () => {
  it("budgets strictly <= 6 draw calls in model estimator and AgentOffice.tsx primitives", () => {
    const model = buildAgentOfficeModel();
    const report = model.drawCallBudget;

    expect(report.maxDrawCalls).toBe(OFFICE_MAX_DRAW_CALLS);
    expect(report.maxDrawCalls).toBe(6);
    expect(report.worldBudgetCeiling).toBe(OFFICE_WORLD_DRAW_CALL_CEILING);
    expect(report.worldBudgetCeiling).toBe(90);
    expect(report.totalDrawCalls).toBeLessThanOrEqual(6);
    expect(report.totalDrawCalls).toBe(6);
    expect(report.staticMergedDrawCalls).toBe(1);
    expect(report.instancedDrawCalls).toBe(5);
    expect(report.ok).toBe(true);
    expect(report.withinWorldBudget).toBe(true);
    expect(report.violations).toEqual([]);

    const standalone = estimateOfficeDrawCalls({
      deskCount: 10,
      robotCount: 10,
      skillTileCount: 94,
      packetCount: 12,
    });
    expect(standalone.totalDrawCalls).toBe(6);
    expect(standalone.ok).toBe(true);

    // Statically verify AgentOffice.tsx emits at most 1 <mesh> + 5 <instancedMesh> = 6 draw calls.
    const tsxSource = readFileSync(
      join(APP_ROOT, "src/world/zones/office/AgentOffice.tsx"),
      "utf8",
    );
    const meshCount = (tsxSource.match(/<mesh\b/g) ?? []).length;
    const instancedCount = (tsxSource.match(/<instancedMesh\b/g) ?? []).length;
    expect(meshCount).toBe(1);
    expect(instancedCount).toBe(5);
    expect(meshCount + instancedCount).toBeLessThanOrEqual(6);
  });
});

describe("Gliding work packets are deterministic and bounded along splines", () => {
  it("connects desks, Approval Desk, and Command Nexus with deterministic bounded spline evaluation", () => {
    const model = buildAgentOfficeModel({
      visibilityMode: "public",
      boardTasks: [
        { id: "SDT-WLD-007", agent: "claude", status: "in_progress", targetAgent: "gemini", awaitingApproval: true },
      ],
    });

    expect(model.packets.length).toBeGreaterThanOrEqual(7);
    expect(model.packets.some((p) => p.targetId === "approval-desk")).toBe(true);
    expect(model.packets.some((p) => p.sourceId === "command-nexus" || p.targetId === "command-nexus")).toBe(true);
    expect(model.packets.some((p) => p.kind === "handoff")).toBe(true);

    const sampleTimes = [0, 0.25, 1.37, 4.2, 12.8, -2.5, Number.NaN, Number.POSITIVE_INFINITY];
    for (const packet of model.packets) {
      for (const t of sampleTimes) {
        const poseA = evaluateWorkPacketPosition(packet, t, model.anchor);
        const poseB = evaluateWorkPacketPosition(packet, t, model.anchor);

        // Strict determinism.
        expect(poseA).toEqual(poseB);

        // Progress strictly in [0, 1).
        expect(poseA.progress).toBeGreaterThanOrEqual(0);
        expect(poseA.progress).toBeLessThan(1);

        // All local/world coordinates and tangent components finite.
        for (const v of [...poseA.positionLocal, ...poseA.positionWorld, ...poseA.tangent, poseA.scale]) {
          expect(Number.isFinite(v)).toBe(true);
        }

        // Convex hull bound guarantee: positionLocal lies within [boundsLocal.min, boundsLocal.max].
        for (let axis = 0; axis < 3; axis += 1) {
          expect(poseA.positionLocal[axis]).toBeGreaterThanOrEqual(packet.boundsLocal.min[axis] - 0.002);
          expect(poseA.positionLocal[axis]).toBeLessThanOrEqual(packet.boundsLocal.max[axis] + 0.002);
        }

        // World position equals anchor + local position.
        expect(poseA.positionWorld[0]).toBeCloseTo(model.anchor[0] + poseA.positionLocal[0], 2);
        expect(poseA.positionWorld[1]).toBeCloseTo(model.anchor[1] + poseA.positionLocal[1], 2);
        expect(poseA.positionWorld[2]).toBeCloseTo(model.anchor[2] + poseA.positionLocal[2], 2);
      }
    }
  });
});
