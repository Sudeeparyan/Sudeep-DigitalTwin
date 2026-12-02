import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { CORE, DESK_PADS, PLAZA_RADIUS, PORTALS, SPAWN } from "../src/domain/layout";
import { HERO_CREW } from "../src/world/agents/heroCrew";
import {
  buildCommandNexusModel,
  buildNexusKpiPillars,
  buildNexusPortalBeacons,
  computeKpiScreenPulse,
  computeOrbitalRingTransform,
  computePortalBeaconPulse,
  defaultNexusBiography,
  defaultNexusRepoList,
  estimateNexusDrawCalls,
  KPI_METRIC_IDS,
  NEXUS_MAX_DRAW_CALLS,
  NEXUS_PORTAL_IDS,
  SPAWN_CLEARANCE_RADIUS,
  validateNexusLayout,
  verifyNexusPublicOnly,
} from "../src/world/zones/nexus/model";

const APP_DIR = join(dirname(fileURLToPath(import.meta.url)), "..");
const HEX_COLOR_RE = /^#[0-9a-f]{6}$/i;

function readSource(relPath: string): string {
  return readFileSync(join(APP_DIR, relPath), "utf8").replace(/\r\n/g, "\n");
}

describe("Command Nexus Z1 pure domain isolation (AGENTS.md R13)", () => {
  it("keeps zones/nexus/model.ts completely free of Three.js and React imports", () => {
    const src = readSource("src/world/zones/nexus/model.ts");
    expect(src).not.toMatch(/from\s+["']three(?:\/[^"']*)?["']/);
    expect(src).not.toMatch(/from\s+["']@react-three\//);
    expect(src).not.toMatch(/from\s+["']react["']/);
  });
});

describe("Command Nexus Z1 holographic KPI dashboard pillars", () => {
  it("computes deterministic, public-only KPI stats from biography.json and repos.json", () => {
    const modelA = buildCommandNexusModel();
    const modelB = buildCommandNexusModel({
      biography: defaultNexusBiography,
      repoList: {
        ...defaultNexusRepoList,
        repos: [...defaultNexusRepoList.repos].reverse(),
      },
    });

    expect(modelA).toEqual(modelB);
    expect(modelA.kpiPillars).toHaveLength(4);
    expect(modelA.kpiPillars.map((k) => k.id)).toEqual([...KPI_METRIC_IDS]);

    const publicRepos = defaultNexusRepoList.repos.filter((r) => r.visibility === "public");
    const flagshipLabs = publicRepos.filter(
      (r) => r.flagship && !/^peer-collab-\d+$/.test(r.name),
    );

    const byId = new Map(modelA.kpiPillars.map((k) => [k.id, k]));

    const reposKpi = byId.get("public-repos")!;
    expect(reposKpi.numericValue).toBe(publicRepos.length);
    expect(reposKpi.value).toBe(String(publicRepos.length));
    expect(reposKpi.numericValue).toBeGreaterThanOrEqual(200);

    const flagshipKpi = byId.get("flagship-labs")!;
    expect(flagshipKpi.numericValue).toBe(flagshipLabs.length);
    expect(flagshipKpi.numericValue).toBe(12);
    expect(flagshipKpi.value).toBe("12");

    const crewKpi = byId.get("active-agent-crew")!;
    expect(crewKpi.numericValue).toBe(HERO_CREW.length);
    expect(crewKpi.value).toBe("5");
    expect(crewKpi.detail).toContain("Jarvis Prime");
    expect(crewKpi.detail).toContain("Opus-01");

    const focusKpi = byId.get("current-role-focus")!;
    expect(focusKpi.numericValue).toBeNull();
    expect(focusKpi.subtitle).toContain(defaultNexusBiography.person.headline);
    expect(focusKpi.subtitle).toContain("Dublin, Ireland");
    expect(focusKpi.detail).toContain("Soliton Technologies");
    expect(focusKpi.detail).toContain("National College of Ireland");

    for (const pillar of modelA.kpiPillars) {
      expect(HEX_COLOR_RE.test(pillar.accentColor)).toBe(true);
      expect(Number.isFinite(pillar.position[0])).toBe(true);
      expect(Number.isFinite(pillar.position[2])).toBe(true);
      expect(pillar.screenPosition[1]).toBeGreaterThan(1.5);
    }
  });

  it("excludes private-shell repos and anonymised peer-collab repos from public KPI counts", () => {
    const sampleBase = defaultNexusRepoList.repos[0];
    const syntheticRepoList = {
      ...defaultNexusRepoList,
      repos: [
        { ...sampleBase, name: "PublicFlagship", visibility: "public" as const, flagship: true, kind: "original" as const },
        { ...sampleBase, name: "PublicFork", visibility: "public" as const, flagship: false, kind: "fork" as const },
        { ...sampleBase, name: "peer-collab-1", visibility: "public" as const, flagship: true, kind: "original" as const },
        { ...sampleBase, name: "HiddenShell", visibility: "private-shell" as const, flagship: true, kind: "original" as const },
      ],
    };

    const kpis = buildNexusKpiPillars(defaultNexusBiography, syntheticRepoList, 5);
    const byId = new Map(kpis.map((k) => [k.id, k]));
    expect(byId.get("public-repos")?.numericValue).toBe(3);
    expect(byId.get("flagship-labs")?.numericValue).toBe(1);
  });
});

describe("Command Nexus Z1 six Zone Portal beacons", () => {
  it("provides all 6 named Zone Portals with deterministic coordinates, colors, and fast-travel targets", () => {
    const portals = buildNexusPortalBeacons();
    expect(portals).toHaveLength(6);
    expect(portals.map((p) => p.id)).toEqual([...NEXUS_PORTAL_IDS]);

    const expectedLabels = [
      "Career Odyssey",
      "GitHub Archipelago",
      "Skill Forge",
      "Future Horizon",
      "Chrono Mirror",
      "Agent Office",
    ];
    expect(portals.map((p) => p.label)).toEqual(expectedLabels);

    // The 4 base portals from domain/layout.ts retain their exact coordinates.
    for (const basePortal of PORTALS) {
      const upgraded = portals.find((p) => p.id === basePortal.id);
      expect(upgraded, `missing base portal ${basePortal.id}`).toBeDefined();
      expect(upgraded!.position[0]).toBe(basePortal.x);
      expect(upgraded!.position[2]).toBe(basePortal.z);
    }

    // Distinct accent colors, distinct positions, and valid external fast-travel vectors.
    const uniqueCoords = new Set<string>();
    const uniqueColors = new Set<string>();
    for (const portal of portals) {
      expect(HEX_COLOR_RE.test(portal.accentColor)).toBe(true);
      uniqueColors.add(portal.accentColor.toLowerCase());
      uniqueCoords.add(`${portal.position[0]},${portal.position[2]}`);

      expect(portal.fastTravelReady).toBe(true);
      expect(portal.targetPosition.every((v) => Number.isFinite(v))).toBe(true);
      const targetRadius = Math.hypot(portal.targetPosition[0], portal.targetPosition[2]);
      expect(targetRadius).toBeGreaterThan(PLAZA_RADIUS);
    }
    expect(uniqueCoords.size).toBe(6);
    expect(uniqueColors.size).toBe(6);
  });
});

describe("Command Nexus Z1 core, hero robot desk pad anchors & spatial non-overlap", () => {
  it("anchors Jarvis Prime core and 5 hero robot desk pads 1:1 with layout.ts with zero overlaps", () => {
    const model = buildCommandNexusModel();

    expect(model.jarvisCore.position).toEqual([CORE.x, 0, CORE.z]);
    expect(model.jarvisCore.radius).toBe(CORE.r);
    expect(model.jarvisCore.topY).toBe(CORE.top);
    expect(model.jarvisCore.orbitalRings).toHaveLength(3);

    expect(model.deskAnchors).toHaveLength(DESK_PADS.length);
    for (let i = 0; i < DESK_PADS.length; i++) {
      const anchor = model.deskAnchors[i];
      const pad = DESK_PADS[i];
      expect(anchor.padIndex).toBe(i);
      expect(anchor.position).toEqual([pad.x, 0, pad.z]);
      expect(anchor.consolePosition).toEqual([pad.x, pad.top, pad.z]);
      expect(anchor.r15RoboticOnly).toBe(true);
      expect(anchor.isHuman).toBe(false);
    }

    const layoutCheck = validateNexusLayout(model);
    expect(layoutCheck.ok, layoutCheck.violations.join("; ")).toBe(true);
    expect(layoutCheck.violations).toEqual([]);

    // Explicit direct checks against SPAWN and DESK_PADS for KPI pillars and portals.
    for (const feature of [...model.kpiPillars, ...model.portals]) {
      const radial = Math.hypot(feature.position[0], feature.position[2]);
      expect(radial + feature.footprintRadius).toBeLessThanOrEqual(PLAZA_RADIUS);

      const distSpawn = Math.hypot(feature.position[0] - SPAWN.x, feature.position[2] - SPAWN.z);
      expect(distSpawn).toBeGreaterThan(SPAWN_CLEARANCE_RADIUS + feature.footprintRadius);

      for (const pad of DESK_PADS) {
        const distPad = Math.hypot(feature.position[0] - pad.x, feature.position[2] - pad.z);
        expect(distPad).toBeGreaterThan(pad.r + feature.footprintRadius + 0.5);
      }
    }
  });
});

describe("Command Nexus Z1 draw-call budget (AGENTS.md R14) & pure animations", () => {
  it("asserts strictly <= 5 instanced draw calls in both model estimator and CommandNexus.tsx", () => {
    const budget = estimateNexusDrawCalls();
    expect(budget.ok, budget.violations.join("; ")).toBe(true);
    expect(budget.maxDrawCalls).toBe(NEXUS_MAX_DRAW_CALLS);
    expect(budget.totalDrawCalls).toBeLessThanOrEqual(5);
    expect(budget.totalDrawCalls).toBe(5);
    expect(budget.allInstanced).toBe(true);
    expect(budget.items).toHaveLength(5);
    expect(budget.totalInstances).toBe(4 + 4 + 6 + 5 + 3);

    // Static verification that CommandNexus.tsx renders strictly <= 5 InstancedMesh draw calls and 0 plain <mesh>.
    const tsx = readSource("src/world/zones/nexus/CommandNexus.tsx");
    const instancedMatches = tsx.match(/<instancedMesh\b/g) ?? [];
    const plainMeshMatches = tsx.match(/<mesh\b/g) ?? [];
    expect(instancedMatches.length).toBeLessThanOrEqual(5);
    expect(instancedMatches.length).toBe(budget.totalDrawCalls);
    expect(plainMeshMatches.length).toBe(0);
  });

  it("produces deterministic, finite orbital ring, KPI screen, and portal pulses", () => {
    const model = buildCommandNexusModel();
    for (const t of [0, 0.5, 2.25, 10]) {
      for (const ring of model.jarvisCore.orbitalRings) {
        const tf = computeOrbitalRingTransform(ring, t);
        expect(Number.isFinite(tf.y)).toBe(true);
        expect(Number.isFinite(tf.rotX)).toBe(true);
        expect(Number.isFinite(tf.rotY)).toBe(true);
        expect(Number.isFinite(tf.rotZ)).toBe(true);
        expect(tf.scale).toBeGreaterThan(0.9);
        expect(tf.scale).toBeLessThan(1.1);
      }
      const kpiPulse = computeKpiScreenPulse(0, t);
      expect(Math.abs(kpiPulse.offsetY)).toBeLessThanOrEqual(0.081);

      const idlePortal = computePortalBeaconPulse(0, t, false);
      const hotPortal = computePortalBeaconPulse(0, t, true);
      expect(hotPortal.scale).toBeGreaterThan(idlePortal.scale);
      expect(hotPortal.hoverLiftY).toBeGreaterThan(idlePortal.hoverLiftY);
    }
  });
});

describe("Command Nexus Z1 zero private fields boundary (AGENTS.md R16/R21)", () => {
  it("verifies the built CommandNexusModel exposes zero private fields or leak patterns", () => {
    const model = buildCommandNexusModel();
    const check = verifyNexusPublicOnly(model);
    expect(check.ok, check.violations.join("; ")).toBe(true);
    expect(check.violations).toEqual([]);
  });

  it("rejects synthetic private keys, emails, local paths, and private vault paths", () => {
    const fakeEmail = ["visitor", ["example", "org"].join(".")].join("@");
    const fakeLocal = ["C:", "Users", "demo", "Desktop", "secret.txt"].join("\\");
    const fakeVault = [["private", "vault"].join("_"), "daily", "note.md"].join("/");

    const poisoned = {
      kpi: {
        email: fakeEmail,
        detail: fakeLocal,
        source: fakeVault,
      },
    };
    const check = verifyNexusPublicOnly(poisoned);
    expect(check.ok).toBe(false);
    expect(check.violations.length).toBeGreaterThanOrEqual(4);
  });
});
