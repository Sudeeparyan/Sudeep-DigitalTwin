// Pure TypeScript LOD & animation crossfade configuration for Sudeep's protagonist avatar (SDT-AVT-001).

export const PROTAGONIST_VRM_PATH = "avatars/sudeep.vrm";

export type QualityTier = "lod0" | "standard" | "lod1";

export interface ProtagonistLodBudget {
  readonly tier: QualityTier;
  readonly maxTriangles: number;
  readonly maxMaterials: number;
  readonly maxDrawCalls: number;
  readonly crossfadeSec: number;
  readonly expressionsEnabled: boolean;
}

export const PROTAGONIST_LOD_BUDGETS: Record<QualityTier, ProtagonistLodBudget> = {
  lod0: {
    tier: "lod0",
    maxTriangles: 18000,
    maxMaterials: 2,
    maxDrawCalls: 2,
    crossfadeSec: 0.18,
    expressionsEnabled: true,
  },
  standard: {
    tier: "standard",
    maxTriangles: 14000,
    maxMaterials: 2,
    maxDrawCalls: 2,
    crossfadeSec: 0.16,
    expressionsEnabled: true,
  },
  lod1: {
    tier: "lod1",
    maxTriangles: 9000,
    maxMaterials: 2,
    maxDrawCalls: 2,
    crossfadeSec: 0.12,
    expressionsEnabled: false,
  },
};

export interface DeviceHints {
  readonly isTouch: boolean;
  readonly viewportWidth: number;
  readonly deviceMemoryGb?: number;
}

export function selectProtagonistLod(hints: DeviceHints): ProtagonistLodBudget {
  if (hints.deviceMemoryGb !== undefined && hints.deviceMemoryGb <= 4) {
    return PROTAGONIST_LOD_BUDGETS.lod1;
  }
  if (hints.isTouch || hints.viewportWidth < 900) {
    return PROTAGONIST_LOD_BUDGETS.standard;
  }
  return PROTAGONIST_LOD_BUDGETS.lod0;
}

export function protagonistAvatarUrl(baseUrl: string): string {
  const normalized = baseUrl.endsWith("/") ? baseUrl : `${baseUrl}/`;
  return `${normalized}${PROTAGONIST_VRM_PATH}`;
}
