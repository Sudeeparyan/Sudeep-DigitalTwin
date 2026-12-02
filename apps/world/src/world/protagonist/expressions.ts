// Pure TypeScript VRM 1.0 facial expression & viseme crossfade controller (AGENTS.md R13, SDT-AVT-001).

export const VRM_PRESET_EXPRESSIONS = [
  "happy",
  "angry",
  "sad",
  "relaxed",
  "surprised",
  "aa",
  "ih",
  "ou",
  "ee",
  "oh",
  "blink",
  "blinkLeft",
  "blinkRight",
  "lookUp",
  "lookDown",
  "lookLeft",
  "lookRight",
  "neutral",
] as const;

export type VrmExpressionName = (typeof VRM_PRESET_EXPRESSIONS)[number];
export type VisemeName = "aa" | "ih" | "ou" | "ee" | "oh";
export type MoodName = "neutral" | "happy" | "relaxed" | "surprised" | "angry" | "sad";

export interface ExpressionWeights {
  readonly values: Record<VrmExpressionName, number>;
  readonly blinkPhase: number;
}

export interface ExpressionTarget {
  readonly mood: MoodName;
  readonly moodIntensity?: number;
  readonly visemes?: Partial<Record<VisemeName, number>>;
  readonly blinkEnabled?: boolean;
}

export function clampWeight(v: number): number {
  if (!Number.isFinite(v)) return 0;
  return v < 0 ? 0 : v > 1 ? 1 : v;
}

export function createInitialExpressionState(): ExpressionWeights {
  const values = Object.fromEntries(VRM_PRESET_EXPRESSIONS.map((k) => [k, k === "neutral" ? 1 : 0])) as Record<
    VrmExpressionName,
    number
  >;
  return { values, blinkPhase: 0 };
}

/** Natural periodic blink pulse (~every 4.2s, 160ms closed arc). */
export function computeBlinkWeight(phaseSec: number): number {
  const cycle = ((phaseSec % 4.2) + 4.2) % 4.2;
  if (cycle < 3.96) return 0;
  const local = (cycle - 3.96) / 0.24; // 0..1
  return clampWeight(Math.sin(local * Math.PI));
}

/**
 * Smooth exponential crossfade step toward target mood, visemes, and blink pulse.
 * Zero Three.js dependencies so tests run purely in Node/Vitest.
 */
export function stepExpressions(
  current: ExpressionWeights,
  target: ExpressionTarget,
  dtSec: number,
  blendSpeed = 12,
): ExpressionWeights {
  const dt = Math.max(0, Math.min(dtSec, 0.25));
  const alpha = 1 - Math.exp(-Math.max(0.5, blendSpeed) * dt);
  const nextPhase = current.blinkPhase + dt;
  const blinkWeight = target.blinkEnabled === false ? 0 : computeBlinkWeight(nextPhase);
  const moodWeight = clampWeight(target.moodIntensity ?? 1);

  const desired: Record<VrmExpressionName, number> = Object.fromEntries(
    VRM_PRESET_EXPRESSIONS.map((k) => [k, 0]),
  ) as Record<VrmExpressionName, number>;

  desired[target.mood] = moodWeight;
  if (target.mood !== "neutral") {
    desired.neutral = clampWeight(1 - moodWeight);
  }
  if (target.visemes) {
    for (const v of ["aa", "ih", "ou", "ee", "oh"] as const) {
      if (target.visemes[v] !== undefined) {
        desired[v] = clampWeight(target.visemes[v]!);
      }
    }
  }
  desired.blink = blinkWeight;

  const nextValues = { ...current.values };
  for (const key of VRM_PRESET_EXPRESSIONS) {
    const prev = current.values[key] ?? 0;
    const goal = desired[key] ?? 0;
    const blended = prev + (goal - prev) * alpha;
    nextValues[key] = blended < 0.001 ? 0 : blended > 0.999 ? 1 : blended;
  }

  return { values: nextValues, blinkPhase: nextPhase };
}
