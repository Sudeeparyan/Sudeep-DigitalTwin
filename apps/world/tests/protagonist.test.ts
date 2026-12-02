import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import {
  PROTAGONIST_LOD_BUDGETS,
  VRM_PRESET_EXPRESSIONS,
  computeBlinkWeight,
  createInitialExpressionState,
  protagonistAvatarUrl,
  selectProtagonistLod,
  stepExpressions,
} from "../src/world/protagonist";

const APP = join(dirname(fileURLToPath(import.meta.url)), "..");

describe("protagonist VRM 1.0 asset and runtime (SDT-AVT-001)", () => {
  it("ships a valid VRMC_vrm 1.0 binary with 22 humanoid bones, 18 preset expressions, and <= 2 materials", () => {
    const buf = readFileSync(join(APP, "public/avatars/sudeep.vrm"));
    expect(buf.subarray(0, 4).toString("ascii")).toBe("glTF");
    expect(buf.readUInt32LE(4)).toBe(2);
    expect(buf.readUInt32LE(8)).toBe(buf.length);
    const jsonLen = buf.readUInt32LE(12);
    const json = JSON.parse(buf.subarray(20, 20 + jsonLen).toString("utf8"));
    const vrmc = json.extensions?.VRMC_vrm;
    expect(vrmc?.specVersion).toBe("1.0");
    expect(Object.keys(vrmc.humanoid.humanBones).length).toBeGreaterThanOrEqual(22);
    for (const preset of VRM_PRESET_EXPRESSIONS) {
      expect(vrmc.expressions.preset[preset]).toBeDefined();
    }
    expect(json.materials.length).toBeLessThanOrEqual(2);
    expect(buf.length).toBeLessThanOrEqual(2.5 * 1024 * 1024);
  });

  it("crossfades moods and visemes smoothly and clamps weights into [0, 1]", () => {
    let state = createInitialExpressionState();
    expect(state.values.neutral).toBe(1);
    state = stepExpressions(state, { mood: "happy", moodIntensity: 1.5, visemes: { aa: 0.9, oh: -0.3 } }, 0.08);
    expect(state.values.happy).toBeGreaterThan(0.5);
    expect(state.values.happy).toBeLessThanOrEqual(1);
    expect(state.values.aa).toBeGreaterThan(0.4);
    expect(state.values.oh).toBe(0);
    for (let i = 0; i < 20; i++) {
      state = stepExpressions(state, { mood: "happy", visemes: { aa: 0.8 } }, 0.05);
    }
    expect(state.values.happy).toBeGreaterThan(0.99);
    expect(state.values.aa).toBeCloseTo(0.8, 2);
  });

  it("drives periodic blink pulse and selects appropriate LOD tier", () => {
    expect(computeBlinkWeight(1.0)).toBe(0);
    expect(computeBlinkWeight(4.08)).toBeGreaterThan(0.9);
    expect(selectProtagonistLod({ isTouch: false, viewportWidth: 1440 }).tier).toBe("lod0");
    expect(selectProtagonistLod({ isTouch: true, viewportWidth: 390 }).tier).toBe("standard");
    expect(selectProtagonistLod({ isTouch: true, viewportWidth: 390, deviceMemoryGb: 4 })).toEqual(
      PROTAGONIST_LOD_BUDGETS.lod1,
    );
    expect(protagonistAvatarUrl("/")).toBe("/avatars/sudeep.vrm");
  });
});
