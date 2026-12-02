import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { biographySchema, type Biography } from "../../../packages/world-data/generated/ts/biography";
import { PLAZA_RADIUS, WORLD_BOUND } from "../src/domain/layout";
import {
  buildCareerOdysseyModel,
  defaultCareerOdysseyModel,
  defaultOdysseyBiography,
  estimateOdysseyDrawCalls,
  findNearestMilestone,
  handleOdysseyKey,
  MAX_ODYSSEY_DRAW_CALLS,
  ODYSSEY_ANCHOR,
  parseChronoDate,
  verifySkywayGeometry,
} from "../src/world/zones/odyssey";

const TESTS_DIR = dirname(fileURLToPath(import.meta.url));
const ODYSSEY_DIR = join(TESTS_DIR, "..", "src", "world", "zones", "odyssey");

describe("Career Odyssey Zone 2 pure domain model (SDT-WLD-003)", () => {
  it("keeps model.ts strictly pure TypeScript with zero Three.js imports (AGENTS.md R13)", () => {
    const modelSource = readFileSync(join(ODYSSEY_DIR, "model.ts"), "utf8");
    expect(modelSource).not.toMatch(/from\s+["']three(?:\/[^"']*)?["']/);
    expect(modelSource).not.toMatch(/from\s+["']@react-three\//);
    expect(modelSource).not.toMatch(/from\s+["']react["']/);
  });

  it("validates biography.json strictly against sdt.biography/1 schema (R20)", () => {
    const parsed = biographySchema.safeParse(defaultOdysseyBiography);
    expect(parsed.success).toBe(true);
  });

  it("derives all 5 chronological eras in exact order from biography.json", () => {
    const model = defaultCareerOdysseyModel;
    expect(model.eras).toHaveLength(5);
    expect(model.eras.map((e) => e.order)).toEqual([1, 2, 3, 4, 5]);
    expect(model.eras.map((e) => e.slug)).toEqual([
      "sri-chaitanya",
      "amrita",
      "soliton",
      "nci-dublin",
      "fde-labs",
    ]);

    expect(model.eras[0].title).toContain("Sri Chaitanya");
    expect(model.eras[0].subtitle).toBe("Foundations");
    expect(model.eras[1].title).toContain("Amrita Vishwa Vidyapeetham");
    expect(model.eras[2].title).toContain("Soliton Technologies");
    expect(model.eras[2].subtitle).toContain("Senior Project Engineer");
    expect(model.eras[3].title).toContain("National College of Ireland");
    expect(model.eras[3].subtitle).toContain("Artificial Intelligence");
    expect(model.eras[4].title).toContain("Forward-Deployed AI Systems");
    expect(model.eras[4].subtitle).toBe(defaultOdysseyBiography.person.headline);

    // Era centers climb monotonically in elevation.
    for (let i = 1; i < model.eras.length; i++) {
      expect(model.eras[i].centerPosition.y).toBeGreaterThan(model.eras[i - 1].centerPosition.y);
    }
  });

  it("maps every biography education and experience milestone in strict chronological order", () => {
    const model = defaultCareerOdysseyModel;

    const expectedEduIds = defaultOdysseyBiography.education.map((e) => e.id);
    const expectedExpIds = defaultOdysseyBiography.experience.map((e) => e.id);
    const milestoneIds = model.milestones.map((m) => m.id);

    for (const id of [...expectedEduIds, ...expectedExpIds]) {
      expect(milestoneIds).toContain(id);
    }

    // 4 education + 3 experience + 1 Era 5 FDE capstone = 8 milestones.
    expect(model.milestones).toHaveLength(
      defaultOdysseyBiography.education.length + defaultOdysseyBiography.experience.length + 1,
    );

    // Chronological order: start dates non-decreasing; arcDistance & elevation strictly increasing.
    for (let i = 1; i < model.milestones.length; i++) {
      const prev = model.milestones[i - 1];
      const curr = model.milestones[i];
      expect(curr.order).toBe(prev.order + 1);
      expect(curr.chronoValue).toBeGreaterThanOrEqual(prev.chronoValue);
      expect(curr.eraOrder).toBeGreaterThanOrEqual(prev.eraOrder);
      expect(curr.arcDistance).toBeGreaterThan(prev.arcDistance);
      expect(curr.position.y).toBeGreaterThan(prev.position.y);
    }

    // Deterministic output across repeated invocations.
    expect(buildCareerOdysseyModel(defaultOdysseyBiography)).toEqual(model);
  });

  it("anchors the skyway in the NW sector near (-24, 0, 24) with zero overlapping transforms", () => {
    const model = defaultCareerOdysseyModel;
    expect(model.anchor).toEqual(ODYSSEY_ANCHOR);
    expect(model.milestones[0].position.x).toBe(-24);
    expect(model.milestones[0].position.z).toBe(24);
    expect(model.milestones[0].position.y).toBeGreaterThan(0);

    // All milestones stay in the NW (-x, +z) sector, clear of Command Nexus and inside WORLD_BOUND.
    for (const m of model.milestones) {
      expect(m.position.x).toBeLessThan(0);
      expect(m.position.z).toBeGreaterThan(0);
      const radial = Math.hypot(m.position.x, m.position.z);
      expect(radial).toBeGreaterThan(PLAZA_RADIUS);
      expect(radial).toBeLessThan(WORLD_BOUND);
      expect(Number.isFinite(m.yaw)).toBe(true);
    }

    // Non-overlapping skyway geometry verification.
    const overlap = verifySkywayGeometry(model);
    expect(overlap.ok, `Overlap violations: ${overlap.violations.join("; ")}`).toBe(true);
    expect(overlap.violations).toEqual([]);
    expect(overlap.minMilestoneDistance).toBeGreaterThan(8);
    expect(overlap.minDeckGap).toBeGreaterThan(0.5);

    // Structural 1:1 correspondence across instanced layers.
    const plazaDecks = model.decks.filter((d) => d.kind === "plaza");
    const stepDecks = model.decks.filter((d) => d.kind === "step");
    expect(plazaDecks).toHaveLength(model.milestones.length);
    expect(stepDecks.length).toBeGreaterThanOrEqual((model.milestones.length - 1) * 2);
    expect(model.arches).toHaveLength(model.milestones.length);
    expect(model.beacons).toHaveLength(model.milestones.length);
    expect(model.kiosks).toHaveLength(model.milestones.length);
    expect(model.progressionSegments).toHaveLength(model.decks.length - 1);

    // Progression segments chain every consecutive deck cleanly.
    for (let i = 0; i < model.progressionSegments.length; i++) {
      const seg = model.progressionSegments[i];
      expect(seg.fromDeckId).toBe(model.decks[i].id);
      expect(seg.toDeckId).toBe(model.decks[i + 1].id);
      expect(seg.length).toBeGreaterThan(0);
    }
  });

  it("enforces strictly <= 5 instanced draw calls across default and stress scenes (AGENTS.md R14)", () => {
    const budget = defaultCareerOdysseyModel.drawCallBudget;
    expect(budget.maxDrawCalls).toBe(MAX_ODYSSEY_DRAW_CALLS);
    expect(budget.maxDrawCalls).toBeLessThanOrEqual(5);
    expect(budget.totalDrawCalls).toBe(5);
    expect(budget.withinBudget).toBe(true);
    expect(budget.totalInstances).toBe(
      defaultCareerOdysseyModel.decks.length +
        defaultCareerOdysseyModel.arches.length +
        defaultCareerOdysseyModel.beacons.length +
        defaultCareerOdysseyModel.progressionSegments.length +
        defaultCareerOdysseyModel.kiosks.length,
    );

    // Stress test: 500 decks + 100 milestones still renders in exactly 5 instanced draw calls.
    const stress = estimateOdysseyDrawCalls({
      deckCount: 500,
      archCount: 100,
      beaconCount: 100,
      segmentCount: 499,
      kioskCount: 100,
    });
    expect(stress.totalDrawCalls).toBe(5);
    expect(stress.withinBudget).toBe(true);

    // Verify CareerOdyssey.tsx emits <= 5 <instancedMesh> nodes and 0 standalone <mesh> nodes.
    const componentSource = readFileSync(join(ODYSSEY_DIR, "CareerOdyssey.tsx"), "utf8");
    const instancedCount = (componentSource.match(/<instancedMesh\b/g) ?? []).length;
    const standaloneMeshCount = (componentSource.match(/<mesh\b/g) ?? []).length;
    expect(instancedCount).toBeLessThanOrEqual(5);
    expect(instancedCount).toBeGreaterThanOrEqual(4);
    expect(standaloneMeshCount).toBe(0);
  });

  it("preserves strictly factual biography.json content with zero fabricated facts (AGENTS.md R19)", () => {
    const model = defaultCareerOdysseyModel;
    const eduById = new Map(defaultOdysseyBiography.education.map((e) => [e.id, e]));
    const expById = new Map(defaultOdysseyBiography.experience.map((e) => [e.id, e]));
    const projectIds = new Set(defaultOdysseyBiography.projects.map((p) => p.id));

    for (const m of model.milestones) {
      if (m.kind === "education") {
        const src = eduById.get(m.id);
        expect(src, `Unexpected education milestone ${m.id}`).toBeDefined();
        expect(m.organisation).toBe(src!.institution);
        expect(m.start).toBe(src!.start);
        expect(m.end).toBe(src!.end);
        expect(m.highlights).toEqual(src!.highlights);
        const expectedTitle = src!.field ? `${src!.degree} in ${src!.field}` : src!.degree;
        expect(m.title).toBe(expectedTitle);
      } else if (m.kind === "experience") {
        const src = expById.get(m.id);
        expect(src, `Unexpected experience milestone ${m.id}`).toBeDefined();
        expect(m.organisation).toBe(src!.organisation);
        expect(m.title).toBe(src!.role);
        expect(m.start).toBe(src!.start);
        expect(m.end).toBe(src!.end);
        expect(m.highlights).toEqual(src!.highlights);
        expect(m.skills).toEqual(src!.skills);
      } else {
        // Era 5 capstone strictly derived from person profile.
        expect(m.organisation).toBe(defaultOdysseyBiography.person.name);
        expect(m.title).toBe(defaultOdysseyBiography.person.headline);
        expect(m.location).toBe(defaultOdysseyBiography.person.location);
        expect(m.highlights[0]).toBe(defaultOdysseyBiography.person.summary);
      }
    }

    // Every era project must exist in biography.json.
    for (const era of model.eras) {
      for (const proj of era.projects) {
        expect(projectIds.has(proj.id)).toBe(true);
      }
    }

    expect(model.skillGroups).toEqual(defaultOdysseyBiography.skill_groups);
    expect(model.certifications.map((c) => c.id)).toEqual(
      defaultOdysseyBiography.certifications.map((c) => c.id),
    );

    // Dynamic derivation check: custom biography drives output without leaking hardcoded entries.
    const syntheticBio: Biography = {
      schema: "sdt.biography/1",
      person: {
        name: "Test Engineer",
        headline: "Applied Systems Builder",
        summary: "Builds deterministic systems.",
        location: "Cork, Ireland",
        links: [],
      },
      education: [
        {
          id: "test-school",
          institution: "Test High School",
          degree: "Secondary",
          field: null,
          start: "2015",
          end: "2017",
          location: "Test City",
          era: "school",
          highlights: ["Honours"],
        },
        {
          id: "test-btech",
          institution: "Test Tech University",
          degree: "B.Tech",
          field: "Computer Science",
          start: "2017",
          end: "2021",
          location: "Test Town",
          era: "btech",
          highlights: [],
        },
        {
          id: "test-msc",
          institution: "Test Graduate College",
          degree: "MSc",
          field: "AI",
          start: "2024",
          end: "2025",
          location: "Ireland",
          era: "msc",
          highlights: [],
        },
      ],
      experience: [
        {
          id: "test-corp",
          organisation: "Test Corp",
          role: "Systems Engineer",
          start: "2021-06",
          end: "2024-05",
          location: null,
          highlights: ["Shipped service"],
          skills: ["TypeScript"],
        },
      ],
      projects: [],
      skill_groups: [{ group: "Core", items: ["TypeScript"] }],
      certifications: [],
    };
    const syntheticModel = buildCareerOdysseyModel(syntheticBio);
    expect(syntheticModel.eras[1].title).toBe("Test Tech University");
    expect(syntheticModel.eras[2].title).toBe("Test Corp");
    expect(syntheticModel.eras[3].title).toBe("Test Graduate College");
    expect(syntheticModel.eras[4].summary).toBe("Builds deterministic systems.");
    expect(verifySkywayGeometry(syntheticModel).ok).toBe(true);
    expect(syntheticModel.drawCallBudget.totalDrawCalls).toBe(5);
  });

  it("computes deterministic XP badges and supports keyboard & proximity kiosk navigation", () => {
    const model = defaultCareerOdysseyModel;

    // XP progression invariants.
    let runningXp = 0;
    for (const m of model.milestones) {
      expect(m.xpBadge.xp).toBeGreaterThan(0);
      runningXp += m.xpBadge.xp;
      expect(m.xpBadge.cumulativeXp).toBe(runningXp);
    }
    expect(model.totalXp).toBe(runningXp);
    expect(model.eras.reduce((sum, e) => sum + e.xpBadge.xp, 0)).toBe(model.totalXp);

    // Keyboard stepping across milestones.
    const r1 = handleOdysseyKey(model, null, "ArrowRight");
    expect(r1.handled).toBe(true);
    expect(r1.milestoneId).toBe(model.milestones[0].id);

    const r2 = handleOdysseyKey(model, r1.milestoneId, "ArrowRight");
    expect(r2.milestoneId).toBe(model.milestones[1].id);

    const rBack = handleOdysseyKey(model, r2.milestoneId, "ArrowLeft");
    expect(rBack.milestoneId).toBe(model.milestones[0].id);

    // Era shortcut keys 1..5 jump to each era's keystone milestone.
    for (let eraNum = 1; eraNum <= 5; eraNum++) {
      const jumped = handleOdysseyKey(model, null, String(eraNum));
      expect(jumped.handled).toBe(true);
      expect(jumped.eraSlug).toBe(model.eras[eraNum - 1].slug);
      expect(jumped.milestoneId).toBe(model.eras[eraNum - 1].milestones[0].id);
    }

    // Escape clears selection.
    const cleared = handleOdysseyKey(model, r1.milestoneId, "Escape");
    expect(cleared.handled).toBe(true);
    expect(cleared.milestoneId).toBeNull();

    // Unrecognized key leaves selection untouched.
    const ignored = handleOdysseyKey(model, r1.milestoneId, "x");
    expect(ignored.handled).toBe(false);
    expect(ignored.milestoneId).toBe(r1.milestoneId);

    // Proximity lookup finds exact milestone and returns null when far away.
    const target = model.milestones[5];
    const found = findNearestMilestone(model, target.position.x + 0.5, target.position.z - 0.5, 8);
    expect(found?.id).toBe(target.id);
    expect(findNearestMilestone(model, 0, 0, 8)).toBeNull();

    // Chrono parser check.
    expect(parseChronoDate("2021-05")).toBeLessThan(parseChronoDate("2021-07"));
    expect(parseChronoDate("2023-01")).toBeGreaterThan(parseChronoDate("2022-02"));
  });
});
