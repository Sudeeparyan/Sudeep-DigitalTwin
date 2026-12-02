// Pure TypeScript 3D codebase diorama layout engine for sdt.repo-graph/1 (SDT-WLD-004, AGENTS.md R13).
// Zero Three.js or React imports: deterministic district packing, module tower sizing, test-coverage
// shield halos, quadratic Bezier dependency arcs, and exact instanced draw-call budgeting (<= 4).
import type { RepoGraph } from "../../../../../packages/world-data/generated/ts/repo-graph";

export const DIORAMA_MAX_DRAW_CALLS = 4;
export const ARC_SPLINE_SEGMENTS = 6;

const DEFAULT_CELL_PITCH = 1.15;
const DEFAULT_PAD_PADDING = 0.44;
const DEFAULT_DISTRICT_GAP = 0.72;
const PAD_HEIGHT = 0.22;

export type Vec3 = readonly [number, number, number];

export interface DioramaLayoutOptions {
  /** Optional maximum XZ radius in metres; uniform XZ scaling fits large repos cleanly onto a pad. */
  fitRadius?: number;
  /** Grid pitch between adjacent module towers inside a district (default 1.15 m). */
  cellPitch?: number;
  /** Border padding around a district's tower grid (default 0.44 m). */
  padPadding?: number;
  /** Minimum clearance gap between neighbouring district pads (default 0.72 m). */
  districtGap?: number;
  /** Number of line segments per arc spline (default 6). */
  arcSegments?: number;
}

export interface DioramaDistrictPad {
  readonly id: string;
  readonly path: string;
  readonly fileCount: number;
  readonly nodeCount: number;
  readonly x: number;
  readonly y: number;
  readonly z: number;
  readonly width: number;
  readonly depth: number;
  readonly height: number;
  readonly color: string;
}

export interface DioramaTower {
  readonly id: string;
  readonly districtId: string;
  readonly path: string;
  readonly language: string;
  readonly loc: number;
  readonly fn: number;
  readonly cls: number;
  readonly top: readonly string[];
  readonly rest?: number;
  readonly isRubble: boolean;
  readonly shieldStrength: number;
  readonly hasShield: boolean;
  readonly x: number;
  readonly y: number;
  readonly z: number;
  readonly baseY: number;
  readonly topY: number;
  readonly width: number;
  readonly depth: number;
  readonly height: number;
  readonly color: string;
}

export interface DioramaShieldHalo {
  readonly nodeId: string;
  readonly x: number;
  readonly y: number;
  readonly z: number;
  readonly radius: number;
  readonly strength: number;
  readonly color: string;
}

export interface DioramaArcSpline {
  readonly sourceId: string;
  readonly targetId: string;
  readonly kind: "i" | "c" | "ic";
  readonly weight: number;
  readonly color: string;
  readonly points: readonly Vec3[];
}

export interface DioramaDrawCallReport {
  readonly districtPads: number;
  readonly moduleTowers: number;
  readonly shieldHalos: number;
  readonly dependencyArcs: number;
  readonly totalDrawCalls: number;
  readonly maxBudget: number;
  readonly withinBudget: boolean;
  readonly totalInstances: number;
}

export interface DioramaBounds {
  readonly minX: number;
  readonly maxX: number;
  readonly minZ: number;
  readonly maxZ: number;
  readonly maxY: number;
  readonly width: number;
  readonly depth: number;
  readonly radius: number;
}

export interface DioramaLayout {
  readonly repo: string;
  readonly commit: string;
  readonly districts: readonly DioramaDistrictPad[];
  readonly towers: readonly DioramaTower[];
  readonly shields: readonly DioramaShieldHalo[];
  readonly arcs: readonly DioramaArcSpline[];
  readonly bounds: DioramaBounds;
  readonly scale: number;
  readonly drawCalls: DioramaDrawCallReport;
  readonly stats: {
    readonly totalFiles: number;
    readonly shownNodes: number;
    readonly shownArcs: number;
    readonly shieldedNodes: number;
    readonly districtCount: number;
  };
}

const LANGUAGE_COLORS: Readonly<Record<string, string>> = {
  python: "#3b82f6",
  typescript: "#22d3ee",
  tsx: "#06b6d4",
  javascript: "#facc15",
  jsx: "#fbbf24",
  html: "#fb7185",
  css: "#a78bfa",
  ejs: "#f43f5e",
  notebook: "#f97316",
  config: "#14b8a6",
  json: "#2dd4bf",
  toml: "#0d9488",
  yaml: "#2dd4bf",
  markdown: "#94a3b8",
  docs: "#94a3b8",
  text: "#94a3b8",
  tex: "#cbd5e1",
  shell: "#84cc16",
  powershell: "#65a30d",
  batch: "#a3e635",
  docker: "#38bdf8",
  rust: "#fb923c",
  go: "#2dd4bf",
  c: "#9ca3af",
  cpp: "#f472b6",
  java: "#ef4444",
  mixed: "#cbd5e1",
};

const DISTRICT_PALETTE: readonly string[] = [
  "#1e293b",
  "#243247",
  "#1c2d3f",
  "#27314a",
  "#1f3344",
  "#293448",
];

const ARC_COLORS: Readonly<Record<"i" | "c" | "ic", string>> = {
  i: "#38bdf8",
  c: "#f59e0b",
  ic: "#c084fc",
};

/** Consistent colour per code-graph language token (case-insensitive). */
export function dioramaLanguageColor(language: string | null | undefined): string {
  if (!language) return "#cbd5e1";
  const key = language.trim().toLowerCase();
  return LANGUAGE_COLORS[key] ?? "#cbd5e1";
}

/** Colour per dependency arc kind: import (cyan), call (amber), import+call (violet). */
export function dioramaArcColor(kind: "i" | "c" | "ic"): string {
  return ARC_COLORS[kind];
}

/** Exact instanced draw-call breakdown for a codebase diorama (strictly <= 4). */
export function estimateDioramaDrawCalls(counts: {
  districts: number;
  towers: number;
  shields: number;
  arcs: number;
}): DioramaDrawCallReport {
  const districtPads = counts.districts > 0 ? 1 : 0;
  const moduleTowers = counts.towers > 0 ? 1 : 0;
  const shieldHalos = counts.shields > 0 ? 1 : 0;
  const dependencyArcs = counts.arcs > 0 ? 1 : 0;
  const totalDrawCalls = districtPads + moduleTowers + shieldHalos + dependencyArcs;
  const totalInstances = counts.districts + counts.towers + counts.shields + counts.arcs;
  return {
    districtPads,
    moduleTowers,
    shieldHalos,
    dependencyArcs,
    totalDrawCalls,
    maxBudget: DIORAMA_MAX_DRAW_CALLS,
    withinBudget: totalDrawCalls <= DIORAMA_MAX_DRAW_CALLS,
    totalInstances,
  };
}

interface PlacedRect {
  cx: number;
  cz: number;
  w: number;
  d: number;
}

function rectsOverlap(a: PlacedRect, b: PlacedRect, gap: number): boolean {
  const eps = 1e-6;
  const dx = Math.abs(a.cx - b.cx);
  const dz = Math.abs(a.cz - b.cz);
  return dx < (a.w + b.w) / 2 + gap - eps && dz < (a.d + b.d) / 2 + gap - eps;
}

/**
 * Deterministic contact-perimeter packing around the origin with golden-angle spiral fallback.
 * Guarantees zero AABB overlap with at least `gap` clearance between all placed rectangles.
 */
function packDistrictRects(
  sizes: readonly { w: number; d: number }[],
  gap: number,
): PlacedRect[] {
  const placed: PlacedRect[] = [];
  for (const { w, d } of sizes) {
    if (placed.length === 0) {
      placed.push({ cx: 0, cz: 0, w, d });
      continue;
    }

    const candidates: Array<{ cx: number; cz: number; dist2: number }> = [];
    for (const p of placed) {
      const xOffset = (p.w + w) / 2 + gap;
      const zOffset = (p.d + d) / 2 + gap;
      const zAligns = [p.cz, p.cz - (p.d - d) / 2, p.cz + (p.d - d) / 2];
      const xAligns = [p.cx, p.cx - (p.w - w) / 2, p.cx + (p.w - w) / 2];

      for (const cz of zAligns) {
        candidates.push({ cx: p.cx + xOffset, cz, dist2: (p.cx + xOffset) ** 2 + cz ** 2 });
        candidates.push({ cx: p.cx - xOffset, cz, dist2: (p.cx - xOffset) ** 2 + cz ** 2 });
      }
      for (const cx of xAligns) {
        candidates.push({ cx, cz: p.cz + zOffset, dist2: cx ** 2 + (p.cz + zOffset) ** 2 });
        candidates.push({ cx, cz: p.cz - zOffset, dist2: cx ** 2 + (p.cz - zOffset) ** 2 });
      }
    }

    candidates.sort((a, b) => a.dist2 - b.dist2 || a.cz - b.cz || a.cx - b.cx);

    let chosen: PlacedRect | null = null;
    for (const c of candidates) {
      const trial: PlacedRect = { cx: c.cx, cz: c.cz, w, d };
      if (!placed.some((other) => rectsOverlap(trial, other, gap))) {
        chosen = trial;
        break;
      }
    }

    // Golden-angle Archimedean spiral fallback (guaranteed to terminate without overlap).
    if (!chosen) {
      const goldenAngle = 2.399963229728653;
      const step = Math.max(w, d, 1) * 0.45 + gap;
      for (let k = 1; k < 4096; k++) {
        const radius = step * Math.sqrt(k);
        const angle = k * goldenAngle;
        const trial: PlacedRect = {
          cx: Math.cos(angle) * radius,
          cz: Math.sin(angle) * radius,
          w,
          d,
        };
        if (!placed.some((other) => rectsOverlap(trial, other, gap))) {
          chosen = trial;
          break;
        }
      }
    }

    placed.push(chosen ?? { cx: placed.length * (w + gap + 2), cz: 0, w, d });
  }
  return placed;
}

function towerHeight(loc: number, fn: number, cls: number, isRubble: boolean, rest?: number): number {
  if (isRubble) {
    const mound = 0.38 + Math.log10(1 + Math.max(1, rest ?? 1)) * 0.45;
    return clamp(mound, 0.38, 1.35);
  }
  const locTerm = Math.log10(1 + Math.max(0, loc)) * 1.12;
  const fnTerm = Math.sqrt(Math.max(0, fn)) * 0.26;
  const clsTerm = Math.min(0.42, Math.max(0, cls) * 0.08);
  return clamp(0.45 + locTerm + fnTerm + clsTerm, 0.45, 5.8);
}

function towerFootprint(fn: number, cls: number, isRubble: boolean, cellPitch: number): number {
  const maxAllowed = cellPitch * 0.68; // keeps >= 32% clear alley between neighbouring towers
  if (isRubble) return Math.min(maxAllowed, cellPitch * 0.62);
  const raw = 0.48 + Math.min(0.26, Math.log10(1 + Math.max(0, fn) + Math.max(0, cls) * 2) * 0.15);
  return clamp(raw, 0.42, maxAllowed);
}

/**
 * Builds a deterministic, zero-overlap 3D architectural diorama layout from any sdt.repo-graph/1 document.
 */
export function buildDioramaLayout(
  graph: RepoGraph,
  options: DioramaLayoutOptions = {},
): DioramaLayout {
  const cellPitch = options.cellPitch ?? DEFAULT_CELL_PITCH;
  const padPadding = options.padPadding ?? DEFAULT_PAD_PADDING;
  const districtGap = options.districtGap ?? DEFAULT_DISTRICT_GAP;
  const arcSegments = Math.max(2, Math.floor(options.arcSegments ?? ARC_SPLINE_SEGMENTS));

  // Group nodes by district id; synthesize a district record if a node references an unlisted id.
  const nodesByDistrict = new Map<string, RepoGraph["nodes"][number][]>();
  for (const node of graph.nodes) {
    const bucket = nodesByDistrict.get(node.d);
    if (bucket) bucket.push(node);
    else nodesByDistrict.set(node.d, [node]);
  }

  const districtSpecMap = new Map<string, { id: string; path: string; files: number }>();
  for (const dist of graph.districts) {
    districtSpecMap.set(dist.id, { id: dist.id, path: dist.path, files: dist.files });
  }
  for (const [dId, list] of nodesByDistrict) {
    if (!districtSpecMap.has(dId)) {
      districtSpecMap.set(dId, { id: dId, path: dId, files: list.length });
    }
  }

  // Deterministic ordering: root "." first, then larger districts closer to the centre.
  const orderedDistricts = [...districtSpecMap.values()].sort((a, b) => {
    const aRoot = a.path === "." ? 0 : 1;
    const bRoot = b.path === "." ? 0 : 1;
    if (aRoot !== bRoot) return aRoot - bRoot;
    const aNodes = nodesByDistrict.get(a.id)?.length ?? 0;
    const bNodes = nodesByDistrict.get(b.id)?.length ?? 0;
    if (aNodes !== bNodes) return bNodes - aNodes;
    return a.path.localeCompare(b.path) || a.id.localeCompare(b.id);
  });

  if (orderedDistricts.length === 0) {
    return {
      repo: graph.repo,
      commit: graph.commit,
      districts: [],
      towers: [],
      shields: [],
      arcs: [],
      bounds: { minX: 0, maxX: 0, minZ: 0, maxZ: 0, maxY: 0, width: 0, depth: 0, radius: 0 },
      scale: 1,
      drawCalls: estimateDioramaDrawCalls({ districts: 0, towers: 0, shields: 0, arcs: 0 }),
      stats: {
        totalFiles: graph.stats.files,
        shownNodes: 0,
        shownArcs: 0,
        shieldedNodes: 0,
        districtCount: 0,
      },
    };
  }

  // Compute grid dimensions & pad rectangles per district.
  const districtPlans = orderedDistricts.map((dist) => {
    const members = [...(nodesByDistrict.get(dist.id) ?? [])].sort(
      (a, b) => b.loc - a.loc || b.fn - a.fn || a.p.localeCompare(b.p) || a.id.localeCompare(b.id),
    );
    const count = members.length;
    const cols = count === 0 ? 1 : Math.ceil(Math.sqrt(count));
    const rows = count === 0 ? 1 : Math.ceil(count / cols);
    const w = count === 0 ? Math.max(1.3, cellPitch + padPadding) : cols * cellPitch + padPadding * 2;
    const d = count === 0 ? Math.max(1.3, cellPitch + padPadding) : rows * cellPitch + padPadding * 2;
    return { dist, members, cols, rows, w, d };
  });

  const packed = packDistrictRects(
    districtPlans.map((p) => ({ w: p.w, d: p.d })),
    districtGap,
  );

  // Recentre packed pads around (0, 0) in XZ.
  let rawMinX = Infinity;
  let rawMaxX = -Infinity;
  let rawMinZ = Infinity;
  let rawMaxZ = -Infinity;
  for (const r of packed) {
    rawMinX = Math.min(rawMinX, r.cx - r.w / 2);
    rawMaxX = Math.max(rawMaxX, r.cx + r.w / 2);
    rawMinZ = Math.min(rawMinZ, r.cz - r.d / 2);
    rawMaxZ = Math.max(rawMaxZ, r.cz + r.d / 2);
  }
  const shiftX = (rawMinX + rawMaxX) / 2;
  const shiftZ = (rawMinZ + rawMaxZ) / 2;

  // Optional uniform XZ fit scale (preserves exact non-overlap invariants).
  let maxCornerRadius = 0;
  for (const r of packed) {
    const cx = r.cx - shiftX;
    const cz = r.cz - shiftZ;
    const cornerDist = Math.hypot(Math.abs(cx) + r.w / 2, Math.abs(cz) + r.d / 2);
    if (cornerDist > maxCornerRadius) maxCornerRadius = cornerDist;
  }
  const scale =
    options.fitRadius && options.fitRadius > 0 && maxCornerRadius > options.fitRadius
      ? options.fitRadius / maxCornerRadius
      : 1;

  const districts: DioramaDistrictPad[] = [];
  const towers: DioramaTower[] = [];
  const shields: DioramaShieldHalo[] = [];
  const towerById = new Map<string, DioramaTower>();
  let maxY = PAD_HEIGHT;

  districtPlans.forEach((plan, idx) => {
    const rect = packed[idx];
    const padX = round4((rect.cx - shiftX) * scale);
    const padZ = round4((rect.cz - shiftZ) * scale);
    const padW = round4(rect.w * scale);
    const padD = round4(rect.d * scale);
    const padH = PAD_HEIGHT;

    districts.push({
      id: plan.dist.id,
      path: plan.dist.path,
      fileCount: plan.dist.files,
      nodeCount: plan.members.length,
      x: padX,
      y: round4(padH / 2),
      z: padZ,
      width: padW,
      depth: padD,
      height: padH,
      color: DISTRICT_PALETTE[idx % DISTRICT_PALETTE.length],
    });

    const scaledPitch = cellPitch * scale;
    plan.members.forEach((node, nIdx) => {
      const col = nIdx % plan.cols;
      const row = Math.floor(nIdx / plan.cols);
      const localX = (col - (plan.cols - 1) / 2) * scaledPitch;
      const localZ = (row - (plan.rows - 1) / 2) * scaledPitch;
      const isRubble = node.id.startsWith("rd");
      const footprint = round4(towerFootprint(node.fn, node.cls, isRubble, cellPitch) * scale);
      const h = round4(towerHeight(node.loc, node.fn, node.cls, isRubble, node.rest));
      const baseY = padH;
      const topY = round4(baseY + h);
      const tx = round4(padX + localX);
      const tz = round4(padZ + localZ);

      const tower: DioramaTower = {
        id: node.id,
        districtId: plan.dist.id,
        path: node.p,
        language: node.l,
        loc: node.loc,
        fn: node.fn,
        cls: node.cls,
        top: node.top,
        ...(node.rest !== undefined ? { rest: node.rest } : {}),
        isRubble,
        shieldStrength: node.sh,
        hasShield: node.sh > 0,
        x: tx,
        y: round4(baseY + h / 2),
        z: tz,
        baseY,
        topY,
        width: footprint,
        depth: footprint,
        height: h,
        color: dioramaLanguageColor(node.l),
      };
      towers.push(tower);
      towerById.set(tower.id, tower);
      if (topY > maxY) maxY = topY;

      if (node.sh > 0) {
        const shieldY = round4(topY + 0.22);
        shields.push({
          nodeId: node.id,
          x: tx,
          y: shieldY,
          z: tz,
          radius: round4(footprint * 0.72),
          strength: node.sh,
          color: node.sh >= 3 ? "#4ade80" : "#22c55e",
        });
        if (shieldY + 0.1 > maxY) maxY = round4(shieldY + 0.1);
      }
    });
  });

  // Deterministic dependency arc splines connecting imported / called towers.
  const sortedArcs = [...graph.arcs].sort(
    (a, b) => a.s.localeCompare(b.s) || a.t.localeCompare(b.t) || a.k.localeCompare(b.k),
  );
  const arcs: DioramaArcSpline[] = [];
  for (const arc of sortedArcs) {
    if (arc.s === arc.t) continue;
    const src = towerById.get(arc.s);
    const dst = towerById.get(arc.t);
    if (!src || !dst) continue;

    const p0x = src.x;
    const p0y = src.topY + 0.08;
    const p0z = src.z;
    const p2x = dst.x;
    const p2y = dst.topY + 0.08;
    const p2z = dst.z;

    const horiz = Math.hypot(p2x - p0x, p2z - p0z);
    const apexLift = Math.min(2.6, 0.52 + horiz * 0.18);
    const p1x = (p0x + p2x) / 2;
    const p1y = Math.max(p0y, p2y) + apexLift;
    const p1z = (p0z + p2z) / 2;

    const points: Vec3[] = [];
    for (let step = 0; step <= arcSegments; step++) {
      const t = step / arcSegments;
      const omt = 1 - t;
      const x = round4(omt * omt * p0x + 2 * omt * t * p1x + t * t * p2x);
      const y = round4(omt * omt * p0y + 2 * omt * t * p1y + t * t * p2y);
      const z = round4(omt * omt * p0z + 2 * omt * t * p1z + t * t * p2z);
      points.push([x, y, z]);
      if (y > maxY) maxY = y;
    }

    arcs.push({
      sourceId: arc.s,
      targetId: arc.t,
      kind: arc.k,
      weight: arc.w,
      color: dioramaArcColor(arc.k),
      points,
    });
  }

  let minX = Infinity;
  let maxX = -Infinity;
  let minZ = Infinity;
  let maxZ = -Infinity;
  let radius = 0;
  for (const d of districts) {
    minX = Math.min(minX, d.x - d.width / 2);
    maxX = Math.max(maxX, d.x + d.width / 2);
    minZ = Math.min(minZ, d.z - d.depth / 2);
    maxZ = Math.max(maxZ, d.z + d.depth / 2);
    radius = Math.max(radius, Math.hypot(Math.abs(d.x) + d.width / 2, Math.abs(d.z) + d.depth / 2));
  }

  const drawCalls = estimateDioramaDrawCalls({
    districts: districts.length,
    towers: towers.length,
    shields: shields.length,
    arcs: arcs.length,
  });

  return {
    repo: graph.repo,
    commit: graph.commit,
    districts,
    towers,
    shields,
    arcs,
    bounds: {
      minX: round4(minX),
      maxX: round4(maxX),
      minZ: round4(minZ),
      maxZ: round4(maxZ),
      maxY: round4(maxY),
      width: round4(maxX - minX),
      depth: round4(maxZ - minZ),
      radius: round4(radius),
    },
    scale: round4(scale),
    drawCalls,
    stats: {
      totalFiles: graph.stats.files,
      shownNodes: towers.length,
      shownArcs: arcs.length,
      shieldedNodes: shields.length,
      districtCount: districts.length,
    },
  };
}

/** True if two module towers intersect in XZ. */
export function towersOverlap(a: DioramaTower, b: DioramaTower, eps = 1e-5): boolean {
  const dx = Math.abs(a.x - b.x);
  const dz = Math.abs(a.z - b.z);
  return dx < (a.width + b.width) / 2 - eps && dz < (a.depth + b.depth) / 2 - eps;
}

/** True if two district pads intersect in XZ. */
export function districtsOverlap(a: DioramaDistrictPad, b: DioramaDistrictPad, eps = 1e-5): boolean {
  const dx = Math.abs(a.x - b.x);
  const dz = Math.abs(a.z - b.z);
  return dx < (a.width + b.width) / 2 - eps && dz < (a.depth + b.depth) / 2 - eps;
}

/** Returns any overlapping tower ID pairs (should always be empty). */
export function findOverlappingTowerPairs(
  towers: readonly DioramaTower[],
): readonly (readonly [string, string])[] {
  const pairs: Array<readonly [string, string]> = [];
  for (let i = 0; i < towers.length; i++) {
    for (let j = i + 1; j < towers.length; j++) {
      if (towersOverlap(towers[i], towers[j])) {
        pairs.push([towers[i].id, towers[j].id]);
      }
    }
  }
  return pairs;
}

/** Returns any overlapping district pad ID pairs (should always be empty). */
export function findOverlappingDistrictPairs(
  districts: readonly DioramaDistrictPad[],
): readonly (readonly [string, string])[] {
  const pairs: Array<readonly [string, string]> = [];
  for (let i = 0; i < districts.length; i++) {
    for (let j = i + 1; j < districts.length; j++) {
      if (districtsOverlap(districts[i], districts[j])) {
        pairs.push([districts[i].id, districts[j].id]);
      }
    }
  }
  return pairs;
}

function clamp(v: number, lo: number, hi: number): number {
  return Math.max(lo, Math.min(hi, v));
}

function round4(v: number): number {
  const r = Math.round(v * 10000) / 10000;
  return r === 0 ? 0 : r;
}
