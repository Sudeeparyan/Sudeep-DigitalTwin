// Pure TypeScript domain model for Island Trailer Holo-Screens (SDT-WLD-010, doc 14 §5.6, AGENTS.md R13/R14/R16).
// Zero Three.js or React imports: loads & sanitizes the 13-trailer catalog, maps each trailer to its flagship
// island billboard transform (matching RepoIslands / RepoArchipelago), selects the single nearest island for the
// shared VideoTexture slot, resolves mobile autoplay & low-power policies, and computes exact draw-call budgets.
import defaultTrailersCatalogJson from "../../../public/trailers/trailers.json";
import { islandRadius, ringRadius } from "../../domain/layout";
import { languageColour, repoList, type WorldRepo } from "../../domain/repos";
import { isPeerCollabRepo, safeArchipelagoLabel } from "../zones/archipelago/model";

export const TRAILER_ACTIVATION_RADIUS = 28;
export const TRAILER_RELEASE_HYSTERESIS = 1.5;
export const TRAILER_MAX_DRAW_CALLS = 2;
export const TRAILER_POSTERS_ONLY_MAX_DRAW_CALLS = 1;
export const DEFAULT_ATLAS_TILE_WIDTH = 320;
export const DEFAULT_ATLAS_TILE_HEIGHT = 180;
export const VIDEO_OVERLAY_NORMAL_OFFSET = 0.035;

export type TrailerFormat = "landscape" | "vertical" | "square";
export type TrailerKind = "flagship" | "world_milestone";
export type TrailerPlaybackMode = "posters-only" | "video-nearest";

export interface Vec3 {
  readonly x: number;
  readonly y: number;
  readonly z: number;
}

export type PlayerPositionInput =
  | { readonly x: number; readonly y?: number; readonly z: number }
  | { readonly pos: { readonly x: number; readonly y?: number; readonly z: number } };

export interface RawTrailerCatalogGates {
  readonly authorship_gate?: boolean;
  readonly privacy_gate?: boolean;
  readonly fact_gate?: boolean;
  readonly poster_non_blank?: boolean;
}

export interface RawTrailerManifestGates {
  readonly privacy_scan?: boolean;
  readonly self_watch?: boolean;
  readonly file_checks?: boolean;
  readonly licences?: boolean;
  readonly owner_approved?: boolean;
}

export interface RawTrailerCatalogEntry {
  readonly id?: string;
  readonly slug?: string;
  readonly repo: string;
  readonly kind?: string;
  readonly milestone?: string | null;
  readonly title: string;
  readonly tagline?: string;
  readonly poster: string;
  readonly release_mp4_url?: string;
  readonly video_url?: string;
  readonly duration_s?: number;
  readonly format?: string;
  readonly poster_width?: number;
  readonly poster_height?: number;
  readonly poster_bytes?: number;
  readonly gates_passed?: RawTrailerCatalogGates;
  readonly gates?: RawTrailerManifestGates;
  readonly approval_status?: string;
  readonly approved_on?: string;
  readonly language?: string | null;
  readonly group?: string;
  readonly repo_url?: string | null;
}

export interface RawTrailerCatalog {
  readonly schema?: string;
  readonly owner?: string;
  readonly release_tag?: string | null;
  readonly count?: number;
  readonly trailers: readonly RawTrailerCatalogEntry[];
}

export interface TrailerEntry {
  readonly id: string;
  readonly slug: string;
  readonly repo: string;
  readonly kind: TrailerKind;
  readonly milestone: string | null;
  readonly title: string;
  readonly tagline: string;
  readonly poster: string;
  readonly videoUrl: string;
  readonly approvalStatus: string;
  readonly durationS: number;
  readonly format: TrailerFormat;
  readonly posterWidth: number;
  readonly posterHeight: number;
  readonly posterBytes: number;
  readonly language: string | null;
  readonly group: string;
  readonly repoUrl: string | null;
}

export interface TrailerManifestData {
  readonly schema: string;
  readonly owner: string;
  readonly releaseTag: string | null;
  readonly count: number;
  readonly trailers: readonly TrailerEntry[];
}

export interface AtlasSlot {
  readonly index: number;
  readonly col: number;
  readonly row: number;
  readonly uOffset: number;
  readonly vOffset: number;
  readonly uScale: number;
  readonly vScale: number;
  readonly pixelX: number;
  readonly pixelY: number;
  readonly pixelWidth: number;
  readonly pixelHeight: number;
}

export interface PosterAtlasLayout {
  readonly count: number;
  readonly cols: number;
  readonly rows: number;
  readonly tileWidth: number;
  readonly tileHeight: number;
  readonly width: number;
  readonly height: number;
  readonly slots: readonly AtlasSlot[];
}

export interface TrailerBillboard {
  readonly index: number;
  readonly id: string;
  readonly slug: string;
  readonly repo: string;
  readonly displayLabel: string;
  readonly kind: TrailerKind;
  readonly milestone: string | null;
  readonly title: string;
  readonly tagline: string;
  readonly poster: string;
  readonly videoUrl: string;
  readonly approvalStatus: string;
  readonly durationS: number;
  readonly format: TrailerFormat;
  readonly language: string | null;
  readonly accentColor: string;
  readonly group: string;
  readonly ring: number;
  readonly matchedRepo: boolean;
  readonly islandPosition: Vec3;
  readonly islandRadius: number;
  readonly position: Vec3;
  readonly videoPosition: Vec3;
  readonly normal: Vec3;
  readonly rotationY: number;
  readonly width: number;
  readonly height: number;
  readonly atlasSlot: AtlasSlot;
}

export interface TrailerWorldModel {
  readonly manifest: TrailerManifestData;
  readonly billboards: readonly TrailerBillboard[];
  readonly atlas: PosterAtlasLayout;
  readonly matchedRepoCount: number;
}

export interface SelectNearestTrailerOptions {
  /** Maximum horizontal/3D distance in metres to claim the shared VideoTexture slot (default 28m). */
  readonly activationRadius?: number;
  /** Currently active billboard ID for boundary hysteresis (optional). */
  readonly currentActiveId?: string | null;
  /** Hysteresis margin in metres when currentActiveId is set (default 1.5m). */
  readonly hysteresis?: number;
  /** Measure horizontal XZ distance (default true) or full 3D Euclidean distance. */
  readonly horizontalOnly?: boolean;
}

export interface NearestTrailerSelection {
  readonly active: TrailerBillboard | null;
  readonly distance: number | null;
  readonly withinRange: boolean;
  readonly activationRadius: number;
  readonly candidateCount: number;
}

export interface PlaybackPolicyInput {
  readonly isMobile?: boolean;
  readonly reducedMotion?: boolean;
  readonly lowPower?: boolean;
  readonly muted?: boolean;
  readonly userGestured?: boolean;
  readonly documentHidden?: boolean;
}

export interface TrailerPlaybackPolicy {
  readonly mode: TrailerPlaybackMode;
  readonly allowVideoAllocation: boolean;
  readonly shouldPlay: boolean;
  readonly autoplay: boolean;
  readonly muted: boolean;
  readonly playsInline: boolean;
  readonly loop: boolean;
  readonly preload: "none";
  readonly maxActiveVideos: 0 | 1;
  readonly reason:
    | "low-power"
    | "reduced-motion"
    | "tab-hidden"
    | "mobile-muted-autoplay"
    | "desktop-nearest-autoplay";
}

export interface TrailerDrawCallOptions {
  readonly billboardCount?: number;
  readonly playbackMode?: TrailerPlaybackMode;
  readonly hasActiveVideo?: boolean;
  readonly lowPower?: boolean;
  readonly reducedMotion?: boolean;
}

export interface TrailerDrawCallReport {
  readonly posterAtlasDrawCalls: number;
  readonly videoOverlayDrawCalls: number;
  readonly totalDrawCalls: number;
  readonly maxBudget: number;
  readonly maxVideoTextures: 0 | 1;
  readonly postersOnly: boolean;
  readonly deltaOverPosterAtlas: number;
  readonly withinBudget: boolean;
}

const BILLBOARD_DIMENSIONS: Readonly<Record<TrailerFormat, { readonly width: number; readonly height: number }>> = {
  landscape: { width: 3.84, height: 2.16 },
  vertical: { width: 1.62, height: 2.88 },
  square: { width: 2.4, height: 2.4 },
};

const SAFE_POSTER_RE = /^trailers\/[A-Za-z0-9_./-]+\.(?:webp|png|jpg|jpeg)$/i;
const SAFE_VIDEO_URL_RE = /^https:\/\/[^\s]+$/i;
const EMAIL_RE = /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,24}/;
const LOCAL_DRIVE_RE = /(?:^|[^A-Za-z0-9])[A-Za-z]:[\\/]/;

/** Runtime-constructed forbidden path markers (AGENTS.md R16: never literal-fold into bundle). */
function getForbiddenTokens(): readonly string[] {
  const slash = "/";
  return [
    ["private", "vault"].join("_"),
    ["private", "inputs"].join("_"),
    ["example", "code"].join("_"),
    ["00", "inbox"].join("-"),
    [slash, "daily", slash].join(""),
    [slash, "people", slash].join(""),
    [["", "desks"].join("_"), slash].join(""),
    [["", "backup"].join("_"), slash].join(""),
    [slash, "Users", slash].join(""),
    [slash, "home", slash].join(""),
  ];
}

/** True when a string contains any forbidden private path, local path, or email leak. */
export function containsPrivateLeak(value: string | null | undefined): boolean {
  if (!value) return false;
  const lower = value.toLowerCase();
  for (const token of getForbiddenTokens()) {
    if (lower.includes(token.toLowerCase())) return true;
  }
  if (LOCAL_DRIVE_RE.test(value)) return true;
  if (EMAIL_RE.test(value)) return true;
  return false;
}

/** Deterministic URL-safe slug for trailer/repo identifiers. */
export function toTrailerSlug(value: string): string {
  return value
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

function normalizeFormat(raw: string | undefined): TrailerFormat {
  if (raw === "vertical" || raw === "square") return raw;
  return "landscape";
}

function normalizeKind(raw: string | undefined): TrailerKind {
  return raw === "world_milestone" ? "world_milestone" : "flagship";
}

function sanitizePosterPath(raw: string): string | null {
  const cleaned = raw.trim().replace(/^\/+/, "");
  if (!cleaned || cleaned.includes("..")) return null;
  if (containsPrivateLeak(cleaned)) return null;
  return SAFE_POSTER_RE.test(cleaned) ? cleaned : null;
}

function sanitizeVideoUrl(raw: string | undefined): string {
  if (!raw) return "";
  const cleaned = raw.trim();
  if (!SAFE_VIDEO_URL_RE.test(cleaned) || containsPrivateLeak(cleaned)) return "";
  return cleaned;
}

function sanitizePublicText(raw: string | undefined, fallback: string): string {
  const text = (raw ?? "").trim();
  if (!text || containsPrivateLeak(text)) return fallback;
  return text;
}

function gatesAllowPublicDisplay(entry: RawTrailerCatalogEntry): boolean {
  if (entry.gates_passed) {
    if (entry.gates_passed.privacy_gate === false) return false;
    if (entry.gates_passed.authorship_gate === false) return false;
  }
  if (entry.gates) {
    if (entry.gates.privacy_scan === false) return false;
    if (entry.gates.self_watch === false) return false;
  }
  return true;
}

/**
 * Parses and sanitizes a raw trailer catalog (`sdt.trailer-catalog/1`) or contract manifest
 * (`sdt.trailer-manifest/1`), rejecting any peer-collab, private-path, or failed-gate entries (R16).
 */
export function parseTrailerManifest(raw: RawTrailerCatalog | TrailerManifestData): TrailerManifestData {
  if ("trailers" in raw && Array.isArray(raw.trailers)) {
    const entries: TrailerEntry[] = [];
    const seenIds = new Set<string>();

    for (const item of raw.trailers) {
      const repo = (item.repo ?? "").trim();
      if (!repo || isPeerCollabRepo(repo) || containsPrivateLeak(repo)) continue;
      if ("gates_passed" in item || "gates" in item) {
        if (!gatesAllowPublicDisplay(item as RawTrailerCatalogEntry)) continue;
      }

      const poster = sanitizePosterPath(item.poster ?? "");
      if (!poster) continue;

      const rawItem = item as RawTrailerCatalogEntry & Partial<TrailerEntry>;
      const slug = toTrailerSlug(rawItem.slug ?? rawItem.id ?? repo);
      const id = toTrailerSlug(rawItem.id ?? slug);
      if (!id || seenIds.has(id)) continue;
      seenIds.add(id);

      const videoUrl = sanitizeVideoUrl(rawItem.videoUrl ?? rawItem.release_mp4_url ?? rawItem.video_url);
      const repoUrlCandidate = rawItem.repoUrl ?? rawItem.repo_url ?? null;
      const repoUrl =
        repoUrlCandidate && SAFE_VIDEO_URL_RE.test(repoUrlCandidate) && !containsPrivateLeak(repoUrlCandidate)
          ? repoUrlCandidate
          : null;

      entries.push({
        id,
        slug,
        repo,
        kind: normalizeKind(rawItem.kind),
        milestone: typeof rawItem.milestone === "string" && !containsPrivateLeak(rawItem.milestone) ? rawItem.milestone : null,
        title: sanitizePublicText(rawItem.title, repo),
        tagline: sanitizePublicText(rawItem.tagline, ""),
        poster,
        videoUrl,
        durationS: clampPositive(rawItem.durationS ?? rawItem.duration_s ?? 20, 1, 120),
        format: normalizeFormat(rawItem.format),
        posterWidth: Math.max(64, Math.round(rawItem.posterWidth ?? rawItem.poster_width ?? 640)),
        posterHeight: Math.max(64, Math.round(rawItem.posterHeight ?? rawItem.poster_height ?? 360)),
        posterBytes: Math.max(0, Math.round(rawItem.posterBytes ?? rawItem.poster_bytes ?? 0)),
        language: rawItem.language ?? null,
        group: rawItem.group ?? "B",
        repoUrl,
        approvalStatus: rawItem.approvalStatus ?? rawItem.approval_status ?? (rawItem.approved_on ? "approved" : "pending_owner_release"),
      });
    }

    const rawCatalog = raw as RawTrailerCatalog & Partial<TrailerManifestData>;
    return {
      schema: rawCatalog.schema ?? "sdt.trailer-catalog/1",
      owner: sanitizePublicText(rawCatalog.owner, "Sudeeparyan"),
      releaseTag: rawCatalog.releaseTag ?? rawCatalog.release_tag ?? null,
      count: entries.length,
      trailers: entries,
    };
  }

  return {
    schema: "sdt.trailer-catalog/1",
    owner: "Sudeeparyan",
    releaseTag: null,
    count: 0,
    trailers: [],
  };
}

/** Default parsed trailer catalog sourced directly from `apps/world/public/trailers/trailers.json` (13 entries). */
export const defaultTrailerManifest: TrailerManifestData = parseTrailerManifest(
  defaultTrailersCatalogJson as unknown as RawTrailerCatalog,
);

/** Async loader for fetching `trailers.json` at runtime, falling back to `defaultTrailerManifest` on failure. */
export async function loadTrailerManifest(
  url = "/trailers/trailers.json",
  fetchImpl: typeof fetch | undefined = typeof fetch === "function" ? fetch : undefined,
): Promise<TrailerManifestData> {
  if (!fetchImpl) return defaultTrailerManifest;
  try {
    const response = await fetchImpl(url);
    if (!response.ok) return defaultTrailerManifest;
    const json = (await response.json()) as RawTrailerCatalog;
    const parsed = parseTrailerManifest(json);
    return parsed.count > 0 ? parsed : defaultTrailerManifest;
  } catch {
    return defaultTrailerManifest;
  }
}

/**
 * Computes a deterministic power-friendly 2D grid atlas packing all trailer posters into a single texture
 * so every billboard draws inside ONE `InstancedMesh` (doc 14 §5.6, AGENTS.md R14).
 */
export function computePosterAtlasLayout(
  count: number,
  tileWidth = DEFAULT_ATLAS_TILE_WIDTH,
  tileHeight = DEFAULT_ATLAS_TILE_HEIGHT,
): PosterAtlasLayout {
  const safeCount = Math.max(0, Math.floor(count));
  const cols = safeCount === 0 ? 1 : Math.ceil(Math.sqrt(safeCount));
  const rows = safeCount === 0 ? 1 : Math.ceil(safeCount / cols);
  const width = cols * tileWidth;
  const height = rows * tileHeight;
  const uScale = 1 / cols;
  const vScale = 1 / rows;

  const slots: AtlasSlot[] = [];
  for (let i = 0; i < safeCount; i++) {
    const col = i % cols;
    const row = Math.floor(i / cols);
    slots.push({
      index: i,
      col,
      row,
      uOffset: col * uScale,
      // Canvas row 0 is at the top of the image; with WebGL flipY=true that maps to the top V band.
      vOffset: 1 - (row + 1) * vScale,
      uScale,
      vScale,
      pixelX: col * tileWidth,
      pixelY: row * tileHeight,
      pixelWidth: tileWidth,
      pixelHeight: tileHeight,
    });
  }

  return { count: safeCount, cols, rows, tileWidth, tileHeight, width, height, slots };
}

/**
 * Maps every trailer in the manifest onto its flagship/milestone island position (matching RepoIslands /
 * RepoArchipelago coordinates), facing inward toward the Command Nexus plaza with deterministic dimensions.
 */
export function buildTrailerWorldModel(options?: {
  readonly manifest?: RawTrailerCatalog | TrailerManifestData;
  readonly repos?: readonly WorldRepo[];
  readonly tileWidth?: number;
  readonly tileHeight?: number;
}): TrailerWorldModel {
  const manifest = options?.manifest ? parseTrailerManifest(options.manifest) : defaultTrailerManifest;
  const repos = options?.repos ?? repoList.repos;
  const repoByLower = new Map<string, WorldRepo>();
  for (const repo of repos) {
    repoByLower.set(repo.name.toLowerCase(), repo);
  }

  const atlas = computePosterAtlasLayout(
    manifest.trailers.length,
    options?.tileWidth ?? DEFAULT_ATLAS_TILE_WIDTH,
    options?.tileHeight ?? DEFAULT_ATLAS_TILE_HEIGHT,
  );

  let matchedRepoCount = 0;
  const billboards: TrailerBillboard[] = manifest.trailers.map((entry, index) => {
    const matched = repoByLower.get(entry.repo.toLowerCase());
    if (matched) matchedRepoCount += 1;

    const dims = BILLBOARD_DIMENSIONS[entry.format];
    let islandPos: Vec3;
    let r: number;
    let ring: number;
    let language: string | null;

    if (matched) {
      islandPos = {
        x: round2(matched.position.x),
        y: round2(matched.position.y),
        z: round2(matched.position.z),
      };
      r = islandRadius(matched);
      ring = matched.ring;
      language = matched.language ?? entry.language;
    } else {
      // Deterministic Ring-0 fallback placement when a synthetic test trailer is not in repos.json.
      const fallbackAngle = (index * 2 * Math.PI) / Math.max(1, manifest.trailers.length);
      const fallbackRadius = ringRadius(0);
      islandPos = {
        x: round2(Math.cos(fallbackAngle) * fallbackRadius),
        y: round2(3.5 + (index % 3) * 1.4),
        z: round2(Math.sin(fallbackAngle) * fallbackRadius),
      };
      r = 1.9;
      ring = 0;
      language = entry.language;
    }

    // Face inward toward the Nexus origin (0, y, 0) so visitors approaching from the plaza see the holo-screen.
    const radialDist = Math.hypot(islandPos.x, islandPos.z);
    const nx = radialDist > 1e-6 ? -islandPos.x / radialDist : 0;
    const nz = radialDist > 1e-6 ? -islandPos.z / radialDist : 1;
    const rotationY = round4(Math.atan2(nx, nz));

    // Position screen slightly toward the inward rim of the island and clear of the portal ring / beacon.
    const inwardOffset = r * 0.55;
    const screenX = round2(islandPos.x + nx * inwardOffset);
    const screenY = round2(islandPos.y + 0.2 + dims.height / 2 + 1.05);
    const screenZ = round2(islandPos.z + nz * inwardOffset);

    const videoPosition: Vec3 = {
      x: round3(screenX + nx * VIDEO_OVERLAY_NORMAL_OFFSET),
      y: screenY,
      z: round3(screenZ + nz * VIDEO_OVERLAY_NORMAL_OFFSET),
    };

    return {
      index,
      id: entry.id,
      slug: entry.slug,
      repo: entry.repo,
      displayLabel: safeArchipelagoLabel(entry.repo),
      kind: entry.kind,
      milestone: entry.milestone,
      title: entry.title,
      tagline: entry.tagline,
      poster: entry.poster,
      videoUrl: entry.videoUrl,
      approvalStatus: entry.approvalStatus,
      durationS: entry.durationS,
      format: entry.format,
      language,
      accentColor: languageColour(language),
      group: entry.group,
      ring,
      matchedRepo: Boolean(matched),
      islandPosition: islandPos,
      islandRadius: r,
      position: { x: screenX, y: screenY, z: screenZ },
      videoPosition,
      normal: { x: round4(nx), y: 0, z: round4(nz) },
      rotationY,
      width: dims.width,
      height: dims.height,
      atlasSlot: atlas.slots[index],
    };
  });

  return {
    manifest,
    billboards,
    atlas,
    matchedRepoCount,
  };
}

/** Normalizes either `{ x, y, z }` (worldState.body) or `{ pos: { x, y, z } }` into a Vec3. */
export function readPlayerPosition(input: PlayerPositionInput): Vec3 {
  if ("pos" in input && input.pos) {
    return { x: input.pos.x, y: input.pos.y ?? 0, z: input.pos.z };
  }
  const flat = input as { readonly x: number; readonly y?: number; readonly z: number };
  return { x: flat.x, y: flat.y ?? 0, z: flat.z };
}

function measureDistance(a: Vec3, b: Vec3, horizontalOnly: boolean): number {
  const dx = a.x - b.x;
  const dz = a.z - b.z;
  if (horizontalOnly) return Math.hypot(dx, dz);
  const dy = a.y - b.y;
  return Math.hypot(dx, dy, dz);
}

/**
 * Pure deterministic selector choosing which SINGLE nearest billboard within `activationRadius` (<= 28m)
 * claims the one shared `VideoTexture` slot. Optional `currentActiveId` applies gentle boundary hysteresis.
 */
export function selectNearestTrailer(
  playerPos: PlayerPositionInput,
  billboards: readonly TrailerBillboard[],
  options?: SelectNearestTrailerOptions,
): NearestTrailerSelection {
  const activationRadius = Math.max(0, options?.activationRadius ?? TRAILER_ACTIVATION_RADIUS);
  const horizontalOnly = options?.horizontalOnly ?? true;
  const currentActiveId = options?.currentActiveId ?? null;
  const hysteresis = currentActiveId ? Math.max(0, options?.hysteresis ?? TRAILER_RELEASE_HYSTERESIS) : 0;

  if (billboards.length === 0) {
    return {
      active: null,
      distance: null,
      withinRange: false,
      activationRadius,
      candidateCount: 0,
    };
  }

  const origin = readPlayerPosition(playerPos);
  const scored = billboards.map((billboard) => ({
    billboard,
    distance: measureDistance(origin, billboard.position, horizontalOnly),
  }));

  scored.sort(
    (a, b) =>
      a.distance - b.distance ||
      a.billboard.id.localeCompare(b.billboard.id) ||
      a.billboard.index - b.billboard.index,
  );

  const inRange = scored.filter((entry) => entry.distance <= activationRadius);
  const best = scored[0];

  if (inRange.length === 0) {
    // Allow hysteresis retention for the already-active billboard while just barely over the radius.
    if (currentActiveId && hysteresis > 0) {
      const retained = scored.find((entry) => entry.billboard.id === currentActiveId);
      if (retained && retained.distance <= activationRadius + hysteresis) {
        return {
          active: retained.billboard,
          distance: round3(retained.distance),
          withinRange: true,
          activationRadius,
          candidateCount: 1,
        };
      }
    }
    return {
      active: null,
      distance: round3(best.distance),
      withinRange: false,
      activationRadius,
      candidateCount: 0,
    };
  }

  // If the previously active billboard is still within activationRadius and nearly tied with the closest, keep it.
  if (currentActiveId && hysteresis > 0 && inRange[0].billboard.id !== currentActiveId) {
    const current = inRange.find((entry) => entry.billboard.id === currentActiveId);
    if (current && current.distance - inRange[0].distance <= 0.5) {
      return {
        active: current.billboard,
        distance: round3(current.distance),
        withinRange: true,
        activationRadius,
        candidateCount: inRange.length,
      };
    }
  }

  return {
    active: inRange[0].billboard,
    distance: round3(inRange[0].distance),
    withinRange: true,
    activationRadius,
    candidateCount: inRange.length,
  };
}

/** True for phone/mobile viewports including 390x844 (portrait) and 844x390 (landscape). */
export function isMobileViewport(width: number, height: number, hasCoarsePointer = false): boolean {
  const shortSide = Math.min(width, height);
  const longSide = Math.max(width, height);
  if (hasCoarsePointer && shortSide <= 540) return true;
  return shortSide <= 480 && longSide <= 960;
}

/**
 * Pure playback policy enforcing doc 14 §5.6:
 * - Low-power OR `prefers-reduced-motion`: posters-only (never allocates or plays video).
 * - Mobile (390x844 / 844x390 touch): muted + playsInline + loop autoplay on the nearest island only.
 * - Desktop: muted + playsInline + loop autoplay on nearest island; tap-to-unmute once `userGestured`.
 */
export function resolvePlaybackMode(input: PlaybackPolicyInput = {}): TrailerPlaybackPolicy {
  const isMobile = Boolean(input.isMobile);
  const reducedMotion = Boolean(input.reducedMotion);
  const lowPower = Boolean(input.lowPower);
  const userGestured = Boolean(input.userGestured);
  const requestedMuted = input.muted ?? true;
  const documentHidden = Boolean(input.documentHidden);

  if (lowPower || reducedMotion) {
    return {
      mode: "posters-only",
      allowVideoAllocation: false,
      shouldPlay: false,
      autoplay: false,
      muted: true,
      playsInline: true,
      loop: false,
      preload: "none",
      maxActiveVideos: 0,
      reason: lowPower ? "low-power" : "reduced-motion",
    };
  }

  // Mobile and browser autoplay rules require muted=true until an explicit user gesture occurs.
  const effectiveMuted = userGestured ? requestedMuted : true;

  if (documentHidden) {
    return {
      mode: "video-nearest",
      allowVideoAllocation: true,
      shouldPlay: false,
      autoplay: true,
      muted: effectiveMuted,
      playsInline: true,
      loop: true,
      preload: "none",
      maxActiveVideos: 1,
      reason: "tab-hidden",
    };
  }

  if (isMobile) {
    return {
      mode: "video-nearest",
      allowVideoAllocation: true,
      shouldPlay: true,
      autoplay: true,
      muted: effectiveMuted,
      playsInline: true,
      loop: true,
      preload: "none",
      maxActiveVideos: 1,
      reason: "mobile-muted-autoplay",
    };
  }

  return {
    mode: "video-nearest",
    allowVideoAllocation: true,
    shouldPlay: true,
    autoplay: true,
    muted: effectiveMuted,
    playsInline: true,
    loop: true,
    preload: "none",
    maxActiveVideos: 1,
    reason: "desktop-nearest-autoplay",
  };
}

/**
 * Exact draw-call budget for Island Trailer Holo-Screens (AGENTS.md R14, doc 14 §5.6):
 * - 1 InstancedMesh for ALL poster billboards via a single shared poster texture atlas
 * - +1 shared VideoTexture overlay quad moved onto the single nearest active island (0 when posters-only!)
 * Strictly <= 2 draw calls total, and <= 1 draw call in low-power / reduced-motion posters-only mode.
 */
export function estimateTrailerDrawCalls(options?: TrailerDrawCallOptions): TrailerDrawCallReport {
  const billboardCount = Math.max(0, Math.floor(options?.billboardCount ?? defaultTrailerManifest.count));
  const postersOnly =
    options?.playbackMode === "posters-only" ||
    options?.lowPower === true ||
    options?.reducedMotion === true;

  const posterAtlasDrawCalls = billboardCount > 0 ? 1 : 0;
  const hasActiveVideo = options?.hasActiveVideo ?? !postersOnly;
  const videoOverlayDrawCalls = !postersOnly && billboardCount > 0 && hasActiveVideo ? 1 : 0;
  const totalDrawCalls = posterAtlasDrawCalls + videoOverlayDrawCalls;
  const maxBudget = postersOnly ? TRAILER_POSTERS_ONLY_MAX_DRAW_CALLS : TRAILER_MAX_DRAW_CALLS;

  return {
    posterAtlasDrawCalls,
    videoOverlayDrawCalls,
    totalDrawCalls,
    maxBudget,
    maxVideoTextures: postersOnly ? 0 : 1,
    postersOnly,
    deltaOverPosterAtlas: videoOverlayDrawCalls,
    withinBudget: totalDrawCalls <= maxBudget,
  };
}

function clampPositive(value: number, min: number, max: number): number {
  if (!Number.isFinite(value)) return min;
  return Math.min(max, Math.max(min, value));
}

function round2(v: number): number {
  const r = Math.round(v * 100) / 100;
  return r === 0 ? 0 : r;
}

function round3(v: number): number {
  const r = Math.round(v * 1000) / 1000;
  return r === 0 ? 0 : r;
}

function round4(v: number): number {
  const r = Math.round(v * 10000) / 10000;
  return r === 0 ? 0 : r;
}
