/**
 * Typed HTTP client for Owner Memory Cinema & Public Learning Log (SDT-UI-007; AGENTS.md R16/R25).
 *
 * Owner-only endpoints (never called in visitor mode):
 * - GET  `/v1/jarvis/video/notes`
 * - GET  `/v1/jarvis/video/recall`
 * - POST `/v1/jarvis/video/ingest`
 *
 * Defense-in-depth privacy boundary:
 * - Visitor mode NEVER issues requests to private video endpoints and always returns locked empty
 *   responses (`locked: true`, `notes: []`, `moments: []`).
 * - HTTP 401/403 from Jarvis immediately locks the Owner Cinema view.
 * - Public Learning Log is strictly static and audited through `sanitizePublicLearningLog`.
 */

import {
  buildTimestampJumpUrl,
  canAccessOwnerCinema,
  clampSeconds,
  filterPublicLearningCards,
  formatTimestamp,
  isValidWatchNoteFrontmatter,
  PUBLIC_LEARNING_LOG,
  sanitizePublicLearningLog,
  type CinemaCallerScope,
  type OwnerWatchNote,
  type PublicLearningCard,
  type VideoRecallMoment,
  type WatchDepth,
  type WatchNoteKeyframe,
  type WatchNoteKeyMoment,
} from "./model";

export interface MemoryCinemaClientOptions {
  baseUrl?: string;
  scope?: CinemaCallerScope;
  ownerAuthenticated?: boolean;
  token?: string;
  fetchImpl?: typeof fetch;
  timeoutMs?: number;
  publicCards?: readonly unknown[];
}

export interface ListNotesParams {
  q?: string;
  depth?: WatchDepth | "all";
  limit?: number;
}

export interface ListNotesResponse {
  ok: boolean;
  locked: boolean;
  offline: boolean;
  scope: CinemaCallerScope;
  notes: OwnerWatchNote[];
  error: string | null;
}

export interface VideoRecallRequest {
  query: string;
  k?: number;
}

export interface VideoRecallResponse {
  ok: boolean;
  locked: boolean;
  offline: boolean;
  scope: CinemaCallerScope;
  query: string;
  moments: VideoRecallMoment[];
  error: string | null;
}

export interface VideoIngestRequest {
  url: string;
  intent?: string;
  depth?: WatchDepth;
  title?: string;
  channel?: string;
}

export interface VideoIngestResponse {
  ok: boolean;
  locked: boolean;
  offline: boolean;
  status: "queued" | "watched" | "locked" | "offline" | "error";
  video_id?: string;
  note_path?: string;
  message: string;
  error: string | null;
}

export interface MemoryCinemaApiClient {
  readonly scope: CinemaCallerScope;
  readonly ownerAuthenticated: boolean;
  listNotes(params?: ListNotesParams): Promise<ListNotesResponse>;
  recallMoments(req: VideoRecallRequest): Promise<VideoRecallResponse>;
  ingestVideo(req: VideoIngestRequest): Promise<VideoIngestResponse>;
  getPublicLearningLog(query?: string, topic?: string): PublicLearningCard[];
}

const DEFAULT_TIMEOUT_MS = 5000;
const LOCKED_NOTES_MSG = "Owner Vault locked — sign in with owner credentials to view private WatchNotes.";
const LOCKED_RECALL_MSG = "Owner Vault locked — semantic video recall is restricted to owner mode.";
const LOCKED_INGEST_MSG = "Owner Vault locked — queuing videos for Memory Cinema is owner-only.";

function resolveBaseUrl(raw?: string): string {
  if (!raw) return "";
  return raw.replace(/\/+$/, "");
}

function buildOwnerHeaders(token?: string, includeJson = false): Record<string, string> {
  const headers: Record<string, string> = {
    Accept: "application/json",
  };
  if (includeJson) {
    headers["Content-Type"] = "application/json";
  }
  if (token && token.trim()) {
    headers.Authorization = `Bearer ${token.trim()}`;
  }
  return headers;
}

async function fetchJsonWithTimeout(
  fetchImpl: typeof fetch,
  url: string,
  init: RequestInit,
  timeoutMs: number,
): Promise<{ status: number; ok: boolean; data: unknown } | { networkError: string }> {
  const controller = typeof AbortController !== "undefined" ? new AbortController() : null;
  const timer = controller ? setTimeout(() => controller.abort(), timeoutMs) : null;
  try {
    const res = await fetchImpl(url, {
      ...init,
      signal: controller ? controller.signal : init.signal,
    });
    const contentType = res.headers?.get?.("content-type") ?? "";
    let data: unknown = null;
    if (contentType.includes("application/json")) {
      try {
        data = await res.json();
      } catch {
        data = null;
      }
    }
    return { status: res.status, ok: res.ok, data };
  } catch (err) {
    const msg = err instanceof Error ? err.message : "Network request failed";
    return { networkError: msg };
  } finally {
    if (timer) clearTimeout(timer);
  }
}

function normalizeKeyMoment(raw: unknown, videoId: string, sourceUrl: string, idx: number): WatchNoteKeyMoment | null {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;
  const obj = raw as Record<string, unknown>;
  const sec = clampSeconds(typeof obj.timestamp_s === "number" ? obj.timestamp_s : Number(obj.timestamp_s ?? 0));
  const label = typeof obj.label === "string" && obj.label.trim() ? obj.label.trim() : `Moment ${idx + 1}`;
  const summary = typeof obj.summary === "string" ? obj.summary.trim() : "";
  const id = typeof obj.id === "string" && obj.id.trim() ? obj.id.trim() : `${videoId}-m-${idx + 1}`;
  return {
    id,
    timestamp_s: sec,
    timestamp: typeof obj.timestamp === "string" && obj.timestamp.trim() ? obj.timestamp.trim() : formatTimestamp(sec),
    label,
    summary,
    jump_url:
      typeof obj.jump_url === "string" && obj.jump_url.trim()
        ? obj.jump_url.trim()
        : buildTimestampJumpUrl(videoId, sec, sourceUrl),
  };
}

function normalizeKeyframe(raw: unknown, idx: number): WatchNoteKeyframe | null {
  if (typeof raw === "string" && /^hero-[0-9]{2}\.(webp|jpg)$/.test(raw)) {
    return {
      filename: raw,
      timestamp_s: idx * 30,
      timestamp: formatTimestamp(idx * 30),
      caption: `Keyframe ${idx + 1}`,
    };
  }
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;
  const obj = raw as Record<string, unknown>;
  if (typeof obj.filename !== "string" || !/^hero-[0-9]{2}\.(webp|jpg)$/.test(obj.filename)) return null;
  const sec = clampSeconds(typeof obj.timestamp_s === "number" ? obj.timestamp_s : Number(obj.timestamp_s ?? 0));
  return {
    filename: obj.filename,
    timestamp_s: sec,
    timestamp: typeof obj.timestamp === "string" && obj.timestamp.trim() ? obj.timestamp.trim() : formatTimestamp(sec),
    caption: typeof obj.caption === "string" && obj.caption.trim() ? obj.caption.trim() : `Keyframe ${idx + 1}`,
    ...(typeof obj.src === "string" && obj.src.trim() ? { src: obj.src.trim() } : {}),
  };
}

export function normalizeOwnerWatchNote(raw: unknown): OwnerWatchNote | null {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;
  const obj = raw as Record<string, unknown>;
  const fmCandidate = obj.frontmatter ?? obj;
  if (!isValidWatchNoteFrontmatter(fmCandidate)) return null;

  const videoId = fmCandidate.video_id;
  const sourceUrl = fmCandidate.source_url;

  const rawMoments = Array.isArray(obj.key_moments) ? obj.key_moments : [];
  const keyMoments = rawMoments
    .map((m, idx) => normalizeKeyMoment(m, videoId, sourceUrl, idx))
    .filter((m): m is WatchNoteKeyMoment => m !== null);

  const rawKeyframes = Array.isArray(obj.keyframes)
    ? obj.keyframes
    : fmCandidate.hero_frames;
  const keyframes = rawKeyframes
    .map((kf, idx) => normalizeKeyframe(kf, idx))
    .filter((kf): kf is WatchNoteKeyframe => kf !== null)
    .slice(0, 6);

  const tldr = Array.isArray(obj.tldr)
    ? obj.tldr.filter((line): line is string => typeof line === "string" && line.trim().length > 0)
    : [];

  const concepts = Array.isArray(obj.concepts)
    ? obj.concepts.filter((c): c is string => typeof c === "string" && c.trim().length > 0)
    : [];

  return {
    visibility: "owner",
    frontmatter: fmCandidate,
    tldr,
    key_moments: keyMoments,
    keyframes,
    concepts,
    ...(typeof obj.note_path === "string" && obj.note_path.trim() ? { note_path: obj.note_path.trim() } : {}),
    ...(typeof obj.promoted === "boolean" ? { promoted: obj.promoted } : {}),
    ...(obj.pacing && typeof obj.pacing === "object" ? { pacing: obj.pacing as OwnerWatchNote["pacing"] } : {}),
    ...(obj.hook && typeof obj.hook === "object" ? { hook: obj.hook as OwnerWatchNote["hook"] } : {}),
  };
}

export function normalizeRecallMoment(raw: unknown): VideoRecallMoment | null {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;
  const obj = raw as Record<string, unknown>;
  if (typeof obj.video_id !== "string" || !obj.video_id.trim()) return null;
  if (typeof obj.title !== "string" || !obj.title.trim()) return null;

  const sec = clampSeconds(typeof obj.timestamp_s === "number" ? obj.timestamp_s : Number(obj.timestamp_s ?? 0));
  const videoId = obj.video_id.trim();
  const rawUrl = typeof obj.url === "string" ? obj.url.trim() : "";

  return {
    video_id: videoId,
    title: obj.title.trim(),
    channel: typeof obj.channel === "string" ? obj.channel.trim() : "",
    note_path: typeof obj.note_path === "string" ? obj.note_path.trim() : "",
    timestamp_s: sec,
    timestamp:
      typeof obj.timestamp === "string" && obj.timestamp.trim()
        ? obj.timestamp.trim()
        : formatTimestamp(sec),
    url: rawUrl || buildTimestampJumpUrl(videoId, sec),
    snippet: typeof obj.snippet === "string" ? obj.snippet.trim() : "",
    score: typeof obj.score === "number" && Number.isFinite(obj.score) ? obj.score : 0,
  };
}

export function createMemoryCinemaClient(options: MemoryCinemaClientOptions = {}): MemoryCinemaApiClient {
  const scope: CinemaCallerScope = options.scope ?? "visitor";
  const ownerAuthenticated = canAccessOwnerCinema(scope, Boolean(options.ownerAuthenticated));
  const baseUrl = resolveBaseUrl(options.baseUrl);
  const fetchImpl = options.fetchImpl ?? globalThis.fetch;
  const timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS;
  const sanitizedPublic = sanitizePublicLearningLog(options.publicCards ?? PUBLIC_LEARNING_LOG).safe;

  return {
    scope,
    ownerAuthenticated,

    getPublicLearningLog(query = "", topic = "all"): PublicLearningCard[] {
      return filterPublicLearningCards(sanitizedPublic, query, topic);
    },

    async listNotes(params: ListNotesParams = {}): Promise<ListNotesResponse> {
      if (!canAccessOwnerCinema(scope, ownerAuthenticated)) {
        return {
          ok: false,
          locked: true,
          offline: false,
          scope: "visitor",
          notes: [],
          error: LOCKED_NOTES_MSG,
        };
      }

      if (typeof fetchImpl !== "function") {
        return {
          ok: false,
          locked: false,
          offline: true,
          scope: "owner",
          notes: [],
          error: "Fetch API unavailable in this environment.",
        };
      }

      const qs = new URLSearchParams();
      if (params.q?.trim()) qs.set("q", params.q.trim());
      if (params.depth && params.depth !== "all") qs.set("depth", params.depth);
      if (typeof params.limit === "number" && params.limit > 0) qs.set("limit", String(Math.round(params.limit)));
      const suffix = qs.toString() ? `?${qs.toString()}` : "";
      const url = `${baseUrl}/v1/jarvis/video/notes${suffix}`;

      const res = await fetchJsonWithTimeout(
        fetchImpl,
        url,
        { method: "GET", headers: buildOwnerHeaders(options.token, false) },
        timeoutMs,
      );

      if ("networkError" in res) {
        return {
          ok: false,
          locked: false,
          offline: true,
          scope: "owner",
          notes: [],
          error: `Local Jarvis daemon unavailable (${res.networkError}).`,
        };
      }

      if (res.status === 401 || res.status === 403) {
        return {
          ok: false,
          locked: true,
          offline: false,
          scope: "visitor",
          notes: [],
          error: LOCKED_NOTES_MSG,
        };
      }

      if (!res.ok || !res.data || typeof res.data !== "object") {
        return {
          ok: false,
          locked: false,
          offline: res.status === 404 || res.status === 503,
          scope: "owner",
          notes: [],
          error: `Video notes endpoint returned HTTP ${res.status}.`,
        };
      }

      const payload = res.data as Record<string, unknown>;
      const rawList = Array.isArray(payload.notes)
        ? payload.notes
        : Array.isArray(payload.items)
          ? payload.items
          : [];

      const notes = rawList
        .map((entry) => normalizeOwnerWatchNote(entry))
        .filter((n): n is OwnerWatchNote => n !== null);

      return {
        ok: true,
        locked: false,
        offline: false,
        scope: "owner",
        notes,
        error: null,
      };
    },

    async recallMoments(req: VideoRecallRequest): Promise<VideoRecallResponse> {
      const query = (req.query ?? "").trim();
      if (!canAccessOwnerCinema(scope, ownerAuthenticated)) {
        return {
          ok: false,
          locked: true,
          offline: false,
          scope: "visitor",
          query,
          moments: [],
          error: LOCKED_RECALL_MSG,
        };
      }

      if (!query) {
        return {
          ok: true,
          locked: false,
          offline: false,
          scope: "owner",
          query: "",
          moments: [],
          error: null,
        };
      }

      if (typeof fetchImpl !== "function") {
        return {
          ok: false,
          locked: false,
          offline: true,
          scope: "owner",
          query,
          moments: [],
          error: "Fetch API unavailable in this environment.",
        };
      }

      const k = Math.max(1, Math.min(20, Math.round(req.k ?? 6)));
      const qs = new URLSearchParams({ q: query, k: String(k) });
      const url = `${baseUrl}/v1/jarvis/video/recall?${qs.toString()}`;

      const res = await fetchJsonWithTimeout(
        fetchImpl,
        url,
        { method: "GET", headers: buildOwnerHeaders(options.token, false) },
        timeoutMs,
      );

      if ("networkError" in res) {
        return {
          ok: false,
          locked: false,
          offline: true,
          scope: "owner",
          query,
          moments: [],
          error: `Local Jarvis daemon unavailable (${res.networkError}).`,
        };
      }

      if (res.status === 401 || res.status === 403) {
        return {
          ok: false,
          locked: true,
          offline: false,
          scope: "visitor",
          query,
          moments: [],
          error: LOCKED_RECALL_MSG,
        };
      }

      if (!res.ok || !res.data || typeof res.data !== "object") {
        return {
          ok: false,
          locked: false,
          offline: res.status === 404 || res.status === 503,
          scope: "owner",
          query,
          moments: [],
          error: `Recall endpoint returned HTTP ${res.status}.`,
        };
      }

      const payload = res.data as Record<string, unknown>;
      // Never accept owner moments if backend explicitly downgraded scope to public.
      if (payload.scope === "public") {
        return {
          ok: false,
          locked: true,
          offline: false,
          scope: "visitor",
          query,
          moments: [],
          error: LOCKED_RECALL_MSG,
        };
      }

      const rawMoments = Array.isArray(payload.moments) ? payload.moments : [];
      const moments = rawMoments
        .map((m) => normalizeRecallMoment(m))
        .filter((m): m is VideoRecallMoment => m !== null);

      return {
        ok: true,
        locked: false,
        offline: false,
        scope: "owner",
        query,
        moments,
        error: null,
      };
    },

    async ingestVideo(req: VideoIngestRequest): Promise<VideoIngestResponse> {
      if (!canAccessOwnerCinema(scope, ownerAuthenticated)) {
        return {
          ok: false,
          locked: true,
          offline: false,
          status: "locked",
          message: LOCKED_INGEST_MSG,
          error: LOCKED_INGEST_MSG,
        };
      }

      const trimmedUrl = (req.url ?? "").trim();
      if (!/^https?:\/\/[^\s]+$/i.test(trimmedUrl)) {
        return {
          ok: false,
          locked: false,
          offline: false,
          status: "error",
          message: "Provide a valid http(s) video URL to queue.",
          error: "Invalid video URL.",
        };
      }

      if (typeof fetchImpl !== "function") {
        return {
          ok: false,
          locked: false,
          offline: true,
          status: "offline",
          message: "Fetch API unavailable in this environment.",
          error: "Fetch API unavailable.",
        };
      }

      const url = `${baseUrl}/v1/jarvis/video/ingest`;
      const body = {
        url: trimmedUrl,
        intent: (req.intent ?? "").trim().slice(0, 500),
        depth: req.depth ?? "skim",
        ...(req.title?.trim() ? { title: req.title.trim().slice(0, 300) } : {}),
        ...(req.channel?.trim() ? { channel: req.channel.trim().slice(0, 200) } : {}),
      };

      const res = await fetchJsonWithTimeout(
        fetchImpl,
        url,
        {
          method: "POST",
          headers: buildOwnerHeaders(options.token, true),
          body: JSON.stringify(body),
        },
        timeoutMs,
      );

      if ("networkError" in res) {
        return {
          ok: false,
          locked: false,
          offline: true,
          status: "offline",
          message: "Local Jarvis daemon unavailable for video ingest.",
          error: res.networkError,
        };
      }

      if (res.status === 401 || res.status === 403) {
        return {
          ok: false,
          locked: true,
          offline: false,
          status: "locked",
          message: LOCKED_INGEST_MSG,
          error: LOCKED_INGEST_MSG,
        };
      }

      if (!res.ok) {
        const detail =
          res.data && typeof res.data === "object" && typeof (res.data as Record<string, unknown>).detail === "string"
            ? String((res.data as Record<string, unknown>).detail)
            : `Video ingest failed (HTTP ${res.status}).`;
        return {
          ok: false,
          locked: false,
          offline: res.status === 404 || res.status === 503,
          status: "error",
          message: detail,
          error: detail,
        };
      }

      const payload = (res.data && typeof res.data === "object" ? res.data : {}) as Record<string, unknown>;
      const statusVal = payload.status === "watched" ? "watched" : "queued";

      return {
        ok: true,
        locked: false,
        offline: false,
        status: statusVal,
        ...(typeof payload.video_id === "string" ? { video_id: payload.video_id } : {}),
        ...(typeof payload.note_path === "string" ? { note_path: payload.note_path } : {}),
        message:
          statusVal === "watched"
            ? "Video watched and filed into your private owner vault."
            : "Video queued for Reel-Scout in your private owner vault.",
        error: null,
      };
    },
  };
}
