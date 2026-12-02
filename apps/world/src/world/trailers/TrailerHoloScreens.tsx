// Island Trailer Holo-Screens React Three Fiber Component (SDT-WLD-010, doc 14 §5.6, AGENTS.md R13/R14/R16).
// Renders ALL flagship & milestone trailer posters inside ONE InstancedMesh backed by a single shared poster
// texture atlas (Draw Call 1), plus at most ONE reusable THREE.VideoTexture overlay quad positioned onto the
// single nearest island within <= 28m (Draw Call 2; omitted completely in low-power or reduced-motion mode -> <= 1).
import { useFrame, type ThreeEvent } from "@react-three/fiber";
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import type { WorldRepo } from "../../domain/repos";
import { worldState } from "../worldState";
import {
  TRAILER_ACTIVATION_RADIUS,
  buildTrailerWorldModel,
  estimateTrailerDrawCalls,
  isMobileViewport,
  resolvePlaybackMode,
  selectNearestTrailer,
  type PosterAtlasLayout,
  type RawTrailerCatalog,
  type TrailerBillboard,
  type TrailerDrawCallReport,
  type TrailerManifestData,
  type TrailerPlaybackPolicy,
} from "./model";

export type TrailerVideoPlaybackState =
  | "posters-only"
  | "idle"
  | "loading"
  | "playing"
  | "paused"
  | "blocked"
  | "error";

export interface TrailerScreenSnapshot {
  readonly billboards: readonly TrailerBillboard[];
  readonly activeBillboard: TrailerBillboard | null;
  readonly activeDistance: number | null;
  readonly playbackPolicy: TrailerPlaybackPolicy;
  readonly playbackState: TrailerVideoPlaybackState;
  readonly muted: boolean;
  readonly userGestured: boolean;
  readonly loadedPostersCount: number;
  readonly drawCalls: TrailerDrawCallReport;
}

/**
 * Lightweight non-React HUD & test bridge exposing active nearest trailer island & playback state
 * (zero React re-renders inside useFrame; mirrors Probe.tsx & CommandNexus.tsx store patterns).
 */
export const trailerScreenStore = {
  snapshot: null as TrailerScreenSnapshot | null,
  listeners: new Set<() => void>(),
  subscribe(listener: () => void): () => void {
    trailerScreenStore.listeners.add(listener);
    return () => {
      trailerScreenStore.listeners.delete(listener);
    };
  },
  publish(snapshot: TrailerScreenSnapshot): void {
    trailerScreenStore.snapshot = snapshot;
    trailerScreenStore.listeners.forEach((fn) => fn());
  },
  reset(): void {
    trailerScreenStore.snapshot = null;
    trailerScreenStore.listeners.forEach((fn) => fn());
  },
};

export interface TrailerHoloScreensProps {
  /** Optional trailer catalog/manifest override (defaults to apps/world/public/trailers/trailers.json). */
  readonly manifest?: RawTrailerCatalog | TrailerManifestData;
  /** Optional public repo catalog override (defaults to packages/world-data/repos/repos.json). */
  readonly repos?: readonly WorldRepo[];
  /** Activation radius in metres for the single shared VideoTexture slot (default 28m). */
  readonly activationRadius?: number;
  /** Force low-power posters-only mode (never allocates video element or VideoTexture). */
  readonly lowPower?: boolean;
  /** Force prefers-reduced-motion posters-only mode (auto-detected if omitted). */
  readonly reducedMotion?: boolean;
  /** Force mobile autoplay policy (auto-detected from viewport & coarse pointer if omitted). */
  readonly isMobile?: boolean;
  /** Base URL prefix for loading poster WebP assets (defaults to Vite BASE_URL or "/"). */
  readonly baseUrl?: string;
  /** Fired when a visitor clicks/taps any trailer holo-screen billboard. */
  readonly onSelectBillboard?: (billboard: TrailerBillboard) => void;
  /** Fired whenever the single nearest active trailer island changes. */
  readonly onActiveChange?: (billboard: TrailerBillboard | null) => void;
  /** Reports exact instanced + video draw-call budget on mount or policy change. */
  readonly onBudgetReport?: (report: TrailerDrawCallReport) => void;
}

const POSTER_VERTEX_SHADER = /* glsl */ `
  attribute vec4 aAtlasRect;
  attribute vec3 aAccentColor;
  varying vec2 vPosterUv;
  varying vec2 vLocalUv;
  varying vec3 vAccentColor;

  void main() {
    vLocalUv = uv;
    vPosterUv = aAtlasRect.xy + uv * aAtlasRect.zw;
    vAccentColor = aAccentColor;
    vec4 worldPos = modelMatrix * instanceMatrix * vec4(position, 1.0);
    gl_Position = projectionMatrix * viewMatrix * worldPos;
  }
`;

const POSTER_FRAGMENT_SHADER = /* glsl */ `
  uniform sampler2D uAtlas;
  uniform float uTime;
  varying vec2 vPosterUv;
  varying vec2 vLocalUv;
  varying vec3 vAccentColor;

  void main() {
    vec4 tex = texture2D(uAtlas, vPosterUv);
    float edgeX = min(vLocalUv.x, 1.0 - vLocalUv.x);
    float edgeY = min(vLocalUv.y, 1.0 - vLocalUv.y);
    float border = 1.0 - smoothstep(0.014, 0.032, min(edgeX, edgeY));
    float scan = 0.965 + 0.035 * sin(vLocalUv.y * 120.0 - uTime * 2.2);
    vec3 color = mix(tex.rgb * scan, vAccentColor * 1.25, border * 0.85);
    gl_FragColor = vec4(color, 0.96);
  }
`;

// Module-scoped scratch math objects so useFrame performs zero per-frame allocations.
const _mat = new THREE.Matrix4();
const _pos = new THREE.Vector3();
const _quat = new THREE.Quaternion();
const _scale = new THREE.Vector3();
const _euler = new THREE.Euler();
const _col = new THREE.Color();

function normalizeBaseUrl(baseUrl?: string): string {
  const raw = baseUrl ?? (typeof import.meta !== "undefined" ? import.meta.env?.BASE_URL : "/") ?? "/";
  return raw.endsWith("/") ? raw : `${raw}/`;
}

function detectReducedMotion(): boolean {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") return false;
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function detectMobileDevice(): boolean {
  if (typeof window === "undefined") return false;
  const coarse =
    typeof window.matchMedia === "function" && window.matchMedia("(pointer: coarse)").matches;
  return isMobileViewport(window.innerWidth, window.innerHeight, coarse);
}

function detectSaveDataLowPower(): boolean {
  if (typeof navigator === "undefined") return false;
  const nav = navigator as Navigator & { connection?: { saveData?: boolean } };
  return Boolean(nav.connection?.saveData);
}

/** Paints a crisp procedural holographic fallback card into a billboard's atlas slot. */
function paintProceduralPosterCard(
  ctx: CanvasRenderingContext2D,
  billboard: TrailerBillboard,
): void {
  const { pixelX: x, pixelY: y, pixelWidth: w, pixelHeight: h } = billboard.atlasSlot;

  const bg = ctx.createLinearGradient(x, y, x + w, y + h);
  bg.addColorStop(0, "#0b1224");
  bg.addColorStop(1, "#162447");
  ctx.fillStyle = bg;
  ctx.fillRect(x, y, w, h);

  // Subtle top accent stripe in language colour
  ctx.fillStyle = billboard.accentColor;
  ctx.fillRect(x, y, w, Math.max(4, Math.round(h * 0.04)));

  // Subtle framing border
  ctx.strokeStyle = "rgba(148, 163, 184, 0.35)";
  ctx.lineWidth = 2;
  ctx.strokeRect(x + 4, y + 4, w - 8, h - 8);

  // Repo title
  ctx.fillStyle = "#f8fafc";
  ctx.font = `700 ${Math.max(14, Math.round(h * 0.13))}px system-ui, -apple-system, sans-serif`;
  ctx.textBaseline = "top";
  const label = billboard.displayLabel.slice(0, 26);
  ctx.fillText(label, x + 16, y + Math.round(h * 0.16), w - 32);

  // Kind / language pill text
  ctx.fillStyle = billboard.accentColor;
  ctx.font = `600 ${Math.max(11, Math.round(h * 0.08))}px system-ui, -apple-system, sans-serif`;
  const badge = billboard.milestone
    ? `${billboard.milestone} WORLD TRAILER`
    : `${billboard.language ?? "PUBLIC"} FLAGSHIP LAB`;
  ctx.fillText(badge, x + 16, y + Math.round(h * 0.36), w - 32);

  // Tagline preview
  if (billboard.tagline) {
    ctx.fillStyle = "#cbd5e1";
    ctx.font = `400 ${Math.max(10, Math.round(h * 0.075))}px system-ui, -apple-system, sans-serif`;
    const snippet = billboard.tagline.length > 48 ? `${billboard.tagline.slice(0, 45)}...` : billboard.tagline;
    ctx.fillText(snippet, x + 16, y + Math.round(h * 0.56), w - 32);
  }

  // Play emblem bottom-right
  const cx = x + w - 28;
  const cy = y + h - 26;
  ctx.beginPath();
  ctx.arc(cx, cy, 14, 0, Math.PI * 2);
  ctx.fillStyle = "rgba(15, 23, 42, 0.85)";
  ctx.fill();
  ctx.strokeStyle = billboard.accentColor;
  ctx.lineWidth = 2;
  ctx.stroke();
  ctx.beginPath();
  ctx.moveTo(cx - 4, cy - 6);
  ctx.lineTo(cx + 7, cy);
  ctx.lineTo(cx - 4, cy + 6);
  ctx.closePath();
  ctx.fillStyle = "#f8fafc";
  ctx.fill();
}

function createPosterAtlasTexture(
  atlas: PosterAtlasLayout,
  billboards: readonly TrailerBillboard[],
): { canvas: HTMLCanvasElement | null; texture: THREE.Texture } {
  if (typeof document === "undefined") {
    const data = new Uint8Array([15, 23, 42, 255]);
    const fallback = new THREE.DataTexture(data, 1, 1);
    fallback.colorSpace = THREE.SRGBColorSpace;
    fallback.needsUpdate = true;
    return { canvas: null, texture: fallback };
  }

  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, atlas.width);
  canvas.height = Math.max(1, atlas.height);
  const ctx = canvas.getContext("2d");
  if (ctx) {
    ctx.fillStyle = "#090f1f";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    for (const billboard of billboards) {
      paintProceduralPosterCard(ctx, billboard);
    }
  }

  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.minFilter = THREE.LinearFilter;
  texture.magFilter = THREE.LinearFilter;
  texture.generateMipmaps = false;
  texture.needsUpdate = true;
  return { canvas, texture };
}

export function TrailerHoloScreens({
  manifest,
  repos,
  activationRadius = TRAILER_ACTIVATION_RADIUS,
  lowPower,
  reducedMotion,
  isMobile,
  baseUrl,
  onSelectBillboard,
  onActiveChange,
  onBudgetReport,
}: TrailerHoloScreensProps) {
  const model = useMemo(
    () => buildTrailerWorldModel({ manifest, repos }),
    [manifest, repos],
  );

  const [envReducedMotion, setEnvReducedMotion] = useState<boolean>(() => detectReducedMotion());
  const [envMobile, setEnvMobile] = useState<boolean>(() => detectMobileDevice());
  const [envLowPower] = useState<boolean>(() => detectSaveDataLowPower());
  const [documentHidden, setDocumentHidden] = useState<boolean>(
    () => typeof document !== "undefined" && document.hidden,
  );
  const [mutedPref, setMutedPref] = useState<boolean>(true);
  const [userGestured, setUserGestured] = useState<boolean>(false);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const mq =
      typeof window.matchMedia === "function"
        ? window.matchMedia("(prefers-reduced-motion: reduce)")
        : null;
    const onMotionChange = () => setEnvReducedMotion(detectReducedMotion());
    const onResize = () => setEnvMobile(detectMobileDevice());
    const onVisibility = () => setDocumentHidden(document.hidden);

    mq?.addEventListener?.("change", onMotionChange);
    window.addEventListener("resize", onResize);
    document.addEventListener("visibilitychange", onVisibility);

    return () => {
      mq?.removeEventListener?.("change", onMotionChange);
      window.removeEventListener("resize", onResize);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, []);

  const effectiveLowPower = lowPower ?? envLowPower;
  const effectiveReducedMotion = reducedMotion ?? envReducedMotion;
  const effectiveMobile = isMobile ?? envMobile;

  const playbackPolicy = useMemo(
    () =>
      resolvePlaybackMode({
        isMobile: effectiveMobile,
        reducedMotion: effectiveReducedMotion,
        lowPower: effectiveLowPower,
        muted: mutedPref,
        userGestured,
        documentHidden,
      }),
    [effectiveMobile, effectiveReducedMotion, effectiveLowPower, mutedPref, userGestured, documentHidden],
  );

  const drawCallReport = useMemo(
    () =>
      estimateTrailerDrawCalls({
        billboardCount: model.billboards.length,
        playbackMode: playbackPolicy.mode,
        hasActiveVideo: playbackPolicy.allowVideoAllocation,
      }),
    [model.billboards.length, playbackPolicy.mode, playbackPolicy.allowVideoAllocation],
  );

  useEffect(() => {
    onBudgetReport?.(drawCallReport);
  }, [drawCallReport, onBudgetReport]);

  // Poster atlas texture & instanced geometry/material (Draw Call 1)
  const atlasResources = useMemo(
    () => createPosterAtlasTexture(model.atlas, model.billboards),
    [model.atlas, model.billboards],
  );

  const posterGeometry = useMemo(() => {
    const geo = new THREE.PlaneGeometry(1, 1);
    const count = Math.max(1, model.billboards.length);
    const rects = new Float32Array(count * 4);
    const accents = new Float32Array(count * 3);

    model.billboards.forEach((b, i) => {
      rects[i * 4] = b.atlasSlot.uOffset;
      rects[i * 4 + 1] = b.atlasSlot.vOffset;
      rects[i * 4 + 2] = b.atlasSlot.uScale;
      rects[i * 4 + 3] = b.atlasSlot.vScale;
      _col.set(b.accentColor);
      accents[i * 3] = _col.r;
      accents[i * 3 + 1] = _col.g;
      accents[i * 3 + 2] = _col.b;
    });

    geo.setAttribute("aAtlasRect", new THREE.InstancedBufferAttribute(rects, 4));
    geo.setAttribute("aAccentColor", new THREE.InstancedBufferAttribute(accents, 3));
    return geo;
  }, [model.billboards]);

  const posterMaterial = useMemo(() => {
    return new THREE.ShaderMaterial({
      uniforms: {
        uAtlas: { value: atlasResources.texture },
        uTime: { value: 0 },
      },
      vertexShader: POSTER_VERTEX_SHADER,
      fragmentShader: POSTER_FRAGMENT_SHADER,
      transparent: true,
      side: THREE.DoubleSide,
    });
  }, [atlasResources.texture]);

  useEffect(() => {
    return () => {
      posterGeometry.dispose();
      posterMaterial.dispose();
      atlasResources.texture.dispose();
    };
  }, [posterGeometry, posterMaterial, atlasResources.texture]);

  const posterMeshRef = useRef<THREE.InstancedMesh>(null);
  const videoMeshRef = useRef<THREE.Mesh>(null);
  const videoElRef = useRef<HTMLVideoElement | null>(null);
  const videoTexRef = useRef<THREE.VideoTexture | null>(null);
  const videoSrcRef = useRef<string>("");
  const activeBillboardRef = useRef<TrailerBillboard | null>(null);
  const activeDistanceRef = useRef<number | null>(null);
  const playbackStateRef = useRef<TrailerVideoPlaybackState>(
    playbackPolicy.allowVideoAllocation ? "idle" : "posters-only",
  );
  const loadedPostersRef = useRef<number>(0);
  const frameTickRef = useRef<number>(0);
  const policyRef = useRef<TrailerPlaybackPolicy>(playbackPolicy);
  policyRef.current = playbackPolicy;
  const drawCallRef = useRef<TrailerDrawCallReport>(drawCallReport);
  drawCallRef.current = drawCallReport;
  const mutedRef = useRef<boolean>(playbackPolicy.muted);
  mutedRef.current = playbackPolicy.muted;
  const userGesturedRef = useRef<boolean>(userGestured);
  userGesturedRef.current = userGestured;

  const publishStore = useCallback(() => {
    trailerScreenStore.publish({
      billboards: model.billboards,
      activeBillboard: activeBillboardRef.current,
      activeDistance: activeDistanceRef.current,
      playbackPolicy: policyRef.current,
      playbackState: playbackStateRef.current,
      muted: mutedRef.current,
      userGestured: userGesturedRef.current,
      loadedPostersCount: loadedPostersRef.current,
      drawCalls: drawCallRef.current,
    });
  }, [model.billboards]);

  // Populate InstancedMesh matrices for all poster billboards
  useLayoutEffect(() => {
    const mesh = posterMeshRef.current;
    if (!mesh || model.billboards.length === 0) return;

    model.billboards.forEach((b, i) => {
      _pos.set(b.position.x, b.position.y, b.position.z);
      _euler.set(0, b.rotationY, 0);
      _quat.setFromEuler(_euler);
      _scale.set(b.width, b.height, 1);
      mesh.setMatrixAt(i, _mat.compose(_pos, _quat, _scale));
    });
    mesh.instanceMatrix.needsUpdate = true;
    mesh.computeBoundingSphere();
  }, [model.billboards]);

  // Asynchronously load WebP poster images into the shared 2D canvas atlas
  useEffect(() => {
    loadedPostersRef.current = 0;
    publishStore();
    const canvas = atlasResources.canvas;
    if (!canvas || typeof Image === "undefined") return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let cancelled = false;
    const prefix = normalizeBaseUrl(baseUrl);
    const activeImages: HTMLImageElement[] = [];

    for (const billboard of model.billboards) {
      const img = new Image();
      img.crossOrigin = "anonymous";
      img.decoding = "async";
      img.onload = () => {
        if (cancelled) return;
        const { pixelX, pixelY, pixelWidth, pixelHeight } = billboard.atlasSlot;
        ctx.drawImage(img, pixelX, pixelY, pixelWidth, pixelHeight);
        atlasResources.texture.needsUpdate = true;
        loadedPostersRef.current += 1;
        publishStore();
      };
      img.onerror = () => {
        // Keep procedural fallback card already painted into the atlas slot.
      };
      img.src = `${prefix}${billboard.poster}`;
      activeImages.push(img);
    }

    return () => {
      cancelled = true;
      for (const img of activeImages) {
        img.onload = null;
        img.onerror = null;
      }
    };
  }, [atlasResources, baseUrl, model.billboards, publishStore]);

  // Single reusable <video> + THREE.VideoTexture lifecycle (strictly disabled in posters-only mode)
  const [videoTexture, setVideoTexture] = useState<THREE.VideoTexture | null>(null);

  useEffect(() => {
    if (!playbackPolicy.allowVideoAllocation || model.billboards.length === 0 || typeof document === "undefined") {
      playbackStateRef.current = "posters-only";
      videoElRef.current = null;
      videoTexRef.current = null;
      videoSrcRef.current = "";
      setVideoTexture(null);
      publishStore();
      return;
    }

    const video = document.createElement("video");
    video.crossOrigin = "anonymous";
    video.preload = "none";
    video.loop = true;
    video.muted = true;
    video.playsInline = true;
    video.setAttribute("playsinline", "");
    video.setAttribute("webkit-playsinline", "");

    const texture = new THREE.VideoTexture(video);
    texture.colorSpace = THREE.SRGBColorSpace;
    texture.minFilter = THREE.LinearFilter;
    texture.magFilter = THREE.LinearFilter;
    texture.generateMipmaps = false;

    const onPlaying = () => {
      playbackStateRef.current = "playing";
      if (videoMeshRef.current && activeBillboardRef.current) {
        videoMeshRef.current.visible = true;
      }
      publishStore();
    };
    const onPause = () => {
      if (playbackStateRef.current === "playing") {
        playbackStateRef.current = "paused";
        publishStore();
      }
    };
    const onError = () => {
      playbackStateRef.current = "error";
      if (videoMeshRef.current) videoMeshRef.current.visible = false;
      publishStore();
    };

    video.addEventListener("playing", onPlaying);
    video.addEventListener("pause", onPause);
    video.addEventListener("error", onError);

    videoElRef.current = video;
    videoTexRef.current = texture;
    videoSrcRef.current = "";
    playbackStateRef.current = "idle";
    setVideoTexture(texture);
    publishStore();

    return () => {
      video.removeEventListener("playing", onPlaying);
      video.removeEventListener("pause", onPause);
      video.removeEventListener("error", onError);
      try {
        video.pause();
        video.removeAttribute("src");
        video.load();
      } catch {
        // Ignore teardown errors in headless / jsdom environments.
      }
      texture.dispose();
      videoElRef.current = null;
      videoTexRef.current = null;
      videoSrcRef.current = "";
      setVideoTexture(null);
    };
  }, [playbackPolicy.allowVideoAllocation, model.billboards.length, publishStore]);

  // Synchronize muted / pause state whenever policy changes (e.g. tab hidden or tap-to-unmute)
  useEffect(() => {
    const video = videoElRef.current;
    if (!video) {
      publishStore();
      return;
    }
    video.muted = playbackPolicy.muted;
    video.playsInline = playbackPolicy.playsInline;
    video.loop = playbackPolicy.loop;

    if (!playbackPolicy.shouldPlay) {
      video.pause();
      if (videoMeshRef.current) videoMeshRef.current.visible = false;
      playbackStateRef.current = playbackPolicy.allowVideoAllocation ? "paused" : "posters-only";
    } else if (activeBillboardRef.current && videoSrcRef.current) {
      const playAttempt = video.play();
      if (playAttempt && typeof playAttempt.catch === "function") {
        playAttempt.catch(() => {
          playbackStateRef.current = "blocked";
          if (videoMeshRef.current) videoMeshRef.current.visible = false;
          publishStore();
        });
      }
    }
    publishStore();
  }, [playbackPolicy, publishStore]);

  const applyNearestSelection = useCallback(
    (next: TrailerBillboard | null, distance: number | null) => {
      const prev = activeBillboardRef.current;
      activeBillboardRef.current = next;
      activeDistanceRef.current = distance;

      if (prev?.id !== next?.id) {
        onActiveChange?.(next);
      }

      const policy = policyRef.current;
      const video = videoElRef.current;
      const videoMesh = videoMeshRef.current;

      if (!policy.allowVideoAllocation || !video || !videoMesh) {
        playbackStateRef.current = "posters-only";
        if (prev?.id !== next?.id) publishStore();
        return;
      }

      // Enforce AGENTS.md R25: only stream release MP4 once owner approval_status === "approved".
      // Pending releases render cleanly via the local WebP poster atlas with zero network errors.
      const isPublishedVideo = Boolean(next && next.videoUrl && next.approvalStatus === "approved");
      if (!isPublishedVideo || !policy.shouldPlay) {
        video.pause();
        videoMesh.visible = false;
        playbackStateRef.current = !isPublishedVideo
          ? "posters-only"
          : policy.shouldPlay
            ? "idle"
            : "paused";
        if (prev?.id !== next?.id) publishStore();
        return;
      }
      if (!next) return;

      // Position the single shared VideoTexture overlay quad onto the active billboard.
      videoMesh.position.set(next.videoPosition.x, next.videoPosition.y, next.videoPosition.z);
      videoMesh.rotation.set(0, next.rotationY, 0);
      videoMesh.scale.set(next.width * 0.96, next.height * 0.96, 1);

      if (videoSrcRef.current !== next.videoUrl) {
        videoSrcRef.current = next.videoUrl;
        videoMesh.visible = false;
        playbackStateRef.current = "loading";
        video.muted = policy.muted;
        video.playsInline = policy.playsInline;
        video.loop = policy.loop;
        video.src = next.videoUrl;
        video.load();
        const playAttempt = video.play();
        if (playAttempt && typeof playAttempt.catch === "function") {
          playAttempt.catch(() => {
            playbackStateRef.current = "blocked";
            if (videoMeshRef.current) videoMeshRef.current.visible = false;
            publishStore();
          });
        }
        publishStore();
      } else if (video.paused) {
        const playAttempt = video.play();
        if (playAttempt && typeof playAttempt.catch === "function") {
          playAttempt.catch(() => {
            playbackStateRef.current = "blocked";
            if (videoMeshRef.current) videoMeshRef.current.visible = false;
            publishStore();
          });
        }
      } else if (video.readyState >= 2) {
        videoMesh.visible = true;
      }
    },
    [onActiveChange, publishStore],
  );

  // Per-frame shader pulse & throttled nearest-island proximity update (zero heap allocations).
  useFrame(() => {
    posterMaterial.uniforms.uTime.value = effectiveReducedMotion ? 0 : worldState.simTime;

    frameTickRef.current += 1;
    if (frameTickRef.current % 6 !== 0 && !worldState.capture) return;

    const selection = selectNearestTrailer(worldState.body, model.billboards, {
      activationRadius,
      currentActiveId: activeBillboardRef.current?.id ?? null,
    });
    if (
      selection.active?.id !== activeBillboardRef.current?.id ||
      selection.distance !== activeDistanceRef.current
    ) {
      applyNearestSelection(selection.active, selection.distance);
    }
  });

  const handlePosterClick = useCallback(
    (e: ThreeEvent<MouseEvent>) => {
      e.stopPropagation();
      const idx = e.instanceId;
      if (typeof idx !== "number" || idx < 0 || idx >= model.billboards.length) return;
      const billboard = model.billboards[idx];
      setUserGestured(true);
      if (activeBillboardRef.current?.id === billboard.id && playbackPolicy.allowVideoAllocation) {
        setMutedPref((prev) => !prev);
      }
      onSelectBillboard?.(billboard);
    },
    [model.billboards, onSelectBillboard, playbackPolicy.allowVideoAllocation],
  );

  const handleVideoClick = useCallback(
    (e: ThreeEvent<MouseEvent>) => {
      e.stopPropagation();
      setUserGestured(true);
      setMutedPref((prev) => !prev);
      if (activeBillboardRef.current) {
        onSelectBillboard?.(activeBillboardRef.current);
      }
    },
    [onSelectBillboard],
  );

  if (model.billboards.length === 0) return null;

  return (
    <group name="island-trailer-holo-screens">
      {/* Draw Call 1: All trailer poster billboards packed into ONE InstancedMesh + ONE shared poster atlas */}
      <instancedMesh
        key={`trailer-posters-${model.billboards.length}`}
        ref={posterMeshRef}
        args={[posterGeometry, posterMaterial, model.billboards.length]}
        name="trailer-poster-billboards"
        onClick={handlePosterClick}
      />

      {/* Draw Call 2 (omitted in low-power / reduced-motion): ONE reusable VideoTexture overlay quad */}
      {playbackPolicy.allowVideoAllocation && videoTexture && (
        <mesh
          ref={videoMeshRef}
          name="trailer-active-video-screen"
          visible={false}
          onClick={handleVideoClick}
        >
          <planeGeometry args={[1, 1]} />
          <meshBasicMaterial map={videoTexture} toneMapped={false} side={THREE.DoubleSide} />
        </mesh>
      )}
    </group>
  );
}
