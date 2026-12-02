import { existsSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it, vi } from "vitest";
import type { RepoList } from "../../../packages/world-data/generated/ts/repo-list";
import {
  TRAILER_ACTIVATION_RADIUS,
  TRAILER_MAX_DRAW_CALLS,
  TRAILER_POSTERS_ONLY_MAX_DRAW_CALLS,
  VIDEO_OVERLAY_NORMAL_OFFSET,
  buildTrailerWorldModel,
  computePosterAtlasLayout,
  containsPrivateLeak,
  defaultTrailerManifest,
  estimateTrailerDrawCalls,
  isMobileViewport,
  loadTrailerManifest,
  parseTrailerManifest,
  resolvePlaybackMode,
  selectNearestTrailer,
  trailerScreenStore,
  type RawTrailerCatalog,
} from "../src/world/trailers";
import { buildArchipelagoModel } from "../src/world/zones/archipelago/model";

const REPO_ROOT = join(dirname(fileURLToPath(import.meta.url)), "../../..");
const PUBLIC_TRAILERS_JSON = join(REPO_ROOT, "apps/world/public/trailers/trailers.json");
const PUBLIC_DIR = join(REPO_ROOT, "apps/world/public");
const REPOS_JSON_PATH = join(REPO_ROOT, "packages/world-data/repos/repos.json");

function loadCommittedRepos(): RepoList {
  return JSON.parse(readFileSync(REPOS_JSON_PATH, "utf8")) as RepoList;
}

describe("Island Trailer Holo-Screens domain model (SDT-WLD-010, doc 14 §5.6)", () => {
  it("loads all 13 flagship & world-milestone trailers from apps/world/public/trailers/trailers.json", () => {
    const rawOnDisk = JSON.parse(readFileSync(PUBLIC_TRAILERS_JSON, "utf8")) as RawTrailerCatalog;
    expect(rawOnDisk.count).toBe(13);
    expect(rawOnDisk.trailers).toHaveLength(13);

    expect(defaultTrailerManifest.count).toBe(13);
    expect(defaultTrailerManifest.trailers).toHaveLength(13);

    const flagships = defaultTrailerManifest.trailers.filter((t) => t.kind === "flagship");
    const milestones = defaultTrailerManifest.trailers.filter((t) => t.kind === "world_milestone");
    expect(flagships).toHaveLength(12);
    expect(milestones).toHaveLength(1);
    expect(milestones[0].repo).toBe("Sudeep-DigitalTwin");

    // Every committed WebP poster referenced in trailers.json exists under apps/world/public/.
    for (const entry of defaultTrailerManifest.trailers) {
      expect(entry.poster.startsWith("trailers/")).toBe(true);
      expect(entry.poster.endsWith(".webp")).toBe(true);
      expect(existsSync(join(PUBLIC_DIR, entry.poster))).toBe(true);
      expect(entry.videoUrl.startsWith("https://github.com/Sudeeparyan/Sudeep-DigitalTwin/releases/download/")).toBe(
        true,
      );
    }
  });

  it("maps every trailer to its exact flagship/milestone island position matching RepoArchipelago & RepoIslands", () => {
    const repos = loadCommittedRepos().repos;
    const archipelago = buildArchipelagoModel(repos);
    const model1 = buildTrailerWorldModel({ repos });
    const model2 = buildTrailerWorldModel({ repos });

    // Pure determinism
    expect(model1).toEqual(model2);
    expect(model1.billboards).toHaveLength(13);
    expect(model1.matchedRepoCount).toBe(13);

    // Every flagship portal in RepoArchipelago has a matching trailer billboard at the exact island coords.
    for (const portal of archipelago.flagships) {
      const billboard = model1.billboards.find(
        (b) => b.repo.toLowerCase() === portal.repoName.toLowerCase(),
      );
      expect(billboard, `missing trailer billboard for flagship ${portal.repoName}`).toBeDefined();
      expect(billboard!.islandPosition).toEqual(portal.islandPosition);
      expect(billboard!.position.y).toBeGreaterThan(portal.islandPosition.y + 1.5);
      // 16:9 landscape aspect ratio
      expect(billboard!.width / billboard!.height).toBeCloseTo(16 / 9, 4);
      // Video overlay sits slightly in front of the poster plane along its facing normal
      const dx = billboard!.videoPosition.x - billboard!.position.x;
      const dz = billboard!.videoPosition.z - billboard!.position.z;
      expect(Math.hypot(dx, dz)).toBeCloseTo(VIDEO_OVERLAY_NORMAL_OFFSET, 3);
      // Facing inward toward origin (dot product with vector to origin > 0)
      const toOriginX = -billboard!.islandPosition.x;
      const toOriginZ = -billboard!.islandPosition.z;
      expect(billboard!.normal.x * toOriginX + billboard!.normal.z * toOriginZ).toBeGreaterThan(0);
    }

    // Atlas packs all 13 posters into a 4x4 grid with valid non-overlapping UV rects.
    expect(model1.atlas.cols).toBe(4);
    expect(model1.atlas.rows).toBe(4);
    expect(model1.atlas.slots).toHaveLength(13);
    const uniqueCells = new Set(model1.atlas.slots.map((s) => `${s.col},${s.row}`));
    expect(uniqueCells.size).toBe(13);
    for (const slot of model1.atlas.slots) {
      expect(slot.uOffset).toBeGreaterThanOrEqual(0);
      expect(slot.vOffset).toBeGreaterThanOrEqual(0);
      expect(slot.uOffset + slot.uScale).toBeLessThanOrEqual(1.0001);
      expect(slot.vOffset + slot.vScale).toBeLessThanOrEqual(1.0001);
    }
  });

  it("selects the single nearest island deterministically within <= 28m and releases when out of range", () => {
    const model = buildTrailerWorldModel();
    const target = model.billboards[0];
    const farTarget = model.billboards[model.billboards.length - 1];

    // Right next to target billboard (works with flat worldState.body {x,y,z} and nested {pos:{x,y,z}})
    const flatPick = selectNearestTrailer(
      { x: target.position.x + 2, y: 0, z: target.position.z - 1 },
      model.billboards,
    );
    const nestedPick = selectNearestTrailer(
      { pos: { x: target.position.x + 2, y: 0, z: target.position.z - 1 } },
      model.billboards,
    );
    expect(flatPick.withinRange).toBe(true);
    expect(flatPick.active?.id).toBe(target.id);
    expect(flatPick.distance).toBeLessThanOrEqual(TRAILER_ACTIVATION_RADIUS);
    expect(nestedPick).toEqual(flatPick);

    // Move near a different island: the single slot moves cleanly to that island
    const otherPick = selectNearestTrailer(
      { x: farTarget.position.x, y: 0, z: farTarget.position.z + 3 },
      model.billboards,
    );
    expect(otherPick.withinRange).toBe(true);
    expect(otherPick.active?.id).toBe(farTarget.id);

    // Far away from every island (> 28m): no active trailer
    const farAway = selectNearestTrailer({ x: 999, y: 0, z: 999 }, model.billboards);
    expect(farAway.withinRange).toBe(false);
    expect(farAway.active).toBeNull();
    expect(farAway.candidateCount).toBe(0);

    // Exact boundary test: 28m activates, 28.05m does not (without hysteresis)
    const atEdge = selectNearestTrailer(
      { x: target.position.x + 28, y: 0, z: target.position.z },
      [target],
    );
    expect(atEdge.withinRange).toBe(true);
    expect(atEdge.active?.id).toBe(target.id);

    const pastEdge = selectNearestTrailer(
      { x: target.position.x + 28.05, y: 0, z: target.position.z },
      [target],
    );
    expect(pastEdge.withinRange).toBe(false);
    expect(pastEdge.active).toBeNull();

    // Hysteresis retains current active billboard just slightly outside 28m, then releases past 29.5m
    const hysteresisRetain = selectNearestTrailer(
      { x: target.position.x + 29, y: 0, z: target.position.z },
      [target],
      { currentActiveId: target.id, hysteresis: 1.5 },
    );
    expect(hysteresisRetain.withinRange).toBe(true);
    expect(hysteresisRetain.active?.id).toBe(target.id);

    const hysteresisRelease = selectNearestTrailer(
      { x: target.position.x + 30, y: 0, z: target.position.z },
      [target],
      { currentActiveId: target.id, hysteresis: 1.5 },
    );
    expect(hysteresisRelease.withinRange).toBe(false);
    expect(hysteresisRelease.active).toBeNull();

    // Deterministic tie-break when two billboards are strictly equidistant
    const syntheticA = { ...target, id: "alpha-lab", position: { x: -10, y: 4, z: 0 } };
    const syntheticB = { ...target, id: "beta-lab", position: { x: 10, y: 4, z: 0 } };
    const tie1 = selectNearestTrailer({ x: 0, y: 0, z: 0 }, [syntheticB, syntheticA]);
    const tie2 = selectNearestTrailer({ x: 0, y: 0, z: 0 }, [syntheticA, syntheticB]);
    expect(tie1.active?.id).toBe("alpha-lab");
    expect(tie2.active?.id).toBe("alpha-lab");
  });

  it("enforces low-power and prefers-reduced-motion posters-only policy (never allocates video)", () => {
    const lowPowerPolicy = resolvePlaybackMode({
      isMobile: false,
      reducedMotion: false,
      lowPower: true,
      muted: false,
      userGestured: true,
    });
    expect(lowPowerPolicy.mode).toBe("posters-only");
    expect(lowPowerPolicy.allowVideoAllocation).toBe(false);
    expect(lowPowerPolicy.shouldPlay).toBe(false);
    expect(lowPowerPolicy.autoplay).toBe(false);
    expect(lowPowerPolicy.maxActiveVideos).toBe(0);
    expect(lowPowerPolicy.reason).toBe("low-power");

    const reducedMotionPolicy = resolvePlaybackMode({
      isMobile: true,
      reducedMotion: true,
      lowPower: false,
      muted: true,
      userGestured: true,
    });
    expect(reducedMotionPolicy.mode).toBe("posters-only");
    expect(reducedMotionPolicy.allowVideoAllocation).toBe(false);
    expect(reducedMotionPolicy.shouldPlay).toBe(false);
    expect(reducedMotionPolicy.maxActiveVideos).toBe(0);
    expect(reducedMotionPolicy.reason).toBe("reduced-motion");
  });

  it("enforces mobile muted + playsInline + loop autoplay on 390x844 and 844x390 touch viewports", () => {
    expect(isMobileViewport(390, 844, true)).toBe(true);
    expect(isMobileViewport(844, 390, true)).toBe(true);
    expect(isMobileViewport(1440, 900, false)).toBe(false);

    // Before user gesture, mobile strictly enforces muted=true & playsInline=true even if muted=false requested
    const mobileInitial = resolvePlaybackMode({
      isMobile: true,
      reducedMotion: false,
      lowPower: false,
      muted: false,
      userGestured: false,
    });
    expect(mobileInitial.mode).toBe("video-nearest");
    expect(mobileInitial.allowVideoAllocation).toBe(true);
    expect(mobileInitial.shouldPlay).toBe(true);
    expect(mobileInitial.autoplay).toBe(true);
    expect(mobileInitial.muted).toBe(true);
    expect(mobileInitial.playsInline).toBe(true);
    expect(mobileInitial.loop).toBe(true);
    expect(mobileInitial.preload).toBe("none");
    expect(mobileInitial.maxActiveVideos).toBe(1);
    expect(mobileInitial.reason).toBe("mobile-muted-autoplay");

    // Tap-to-unmute after explicit user gesture preserves playsInline & single active video
    const mobileUnmuted = resolvePlaybackMode({
      isMobile: true,
      reducedMotion: false,
      lowPower: false,
      muted: false,
      userGestured: true,
    });
    expect(mobileUnmuted.muted).toBe(false);
    expect(mobileUnmuted.playsInline).toBe(true);
    expect(mobileUnmuted.loop).toBe(true);
    expect(mobileUnmuted.maxActiveVideos).toBe(1);

    // Background tab pauses video cleanly
    const tabHidden = resolvePlaybackMode({
      isMobile: true,
      reducedMotion: false,
      lowPower: false,
      muted: true,
      userGestured: false,
      documentHidden: true,
    });
    expect(tabHidden.shouldPlay).toBe(false);
    expect(tabHidden.reason).toBe("tab-hidden");
  });

  it("enforces strict draw-call budget: <= 2 standard (<= 1 posters-only) even at 200 islands", () => {
    const standard = estimateTrailerDrawCalls({
      billboardCount: 13,
      playbackMode: "video-nearest",
      hasActiveVideo: true,
    });
    expect(standard.posterAtlasDrawCalls).toBe(1);
    expect(standard.videoOverlayDrawCalls).toBe(1);
    expect(standard.totalDrawCalls).toBe(2);
    expect(standard.totalDrawCalls).toBeLessThanOrEqual(TRAILER_MAX_DRAW_CALLS);
    expect(standard.deltaOverPosterAtlas).toBeLessThanOrEqual(1);
    expect(standard.maxVideoTextures).toBe(1);
    expect(standard.withinBudget).toBe(true);

    const lowPower = estimateTrailerDrawCalls({
      billboardCount: 13,
      lowPower: true,
    });
    expect(lowPower.postersOnly).toBe(true);
    expect(lowPower.posterAtlasDrawCalls).toBe(1);
    expect(lowPower.videoOverlayDrawCalls).toBe(0);
    expect(lowPower.totalDrawCalls).toBe(1);
    expect(lowPower.totalDrawCalls).toBeLessThanOrEqual(TRAILER_POSTERS_ONLY_MAX_DRAW_CALLS);
    expect(lowPower.maxVideoTextures).toBe(0);
    expect(lowPower.withinBudget).toBe(true);

    const reducedMotion = estimateTrailerDrawCalls({
      billboardCount: 200,
      reducedMotion: true,
    });
    expect(reducedMotion.totalDrawCalls).toBe(1);
    expect(reducedMotion.withinBudget).toBe(true);

    const scale200 = estimateTrailerDrawCalls({
      billboardCount: 200,
      playbackMode: "video-nearest",
      hasActiveVideo: true,
    });
    expect(scale200.totalDrawCalls).toBe(2);
    expect(scale200.withinBudget).toBe(true);

    const atlas200 = computePosterAtlasLayout(200);
    expect(atlas200.cols * atlas200.rows).toBeGreaterThanOrEqual(200);
    expect(atlas200.slots).toHaveLength(200);
  });

  it("sanitizes injected manifests and guarantees zero private vault leaks (R16/R21)", () => {
    // Construct synthetic forbidden probes dynamically so zero forbidden literals appear in test code.
    const privateVaultToken = ["private", "vault"].join("_");
    const privateInputsToken = ["private", "inputs"].join("_");
    const fakeEmail = ["leak", "example.com"].join("@");
    const fakeWinPath = ["C:", "Users", "secret", "demo.mp4"].join("\\");

    const poisonedManifest: RawTrailerCatalog = {
      schema: "sdt.trailer-catalog/1",
      owner: "Sudeeparyan",
      trailers: [
        {
          id: "safe-lab",
          repo: "DSW-Local-RAG",
          title: "DSW-Local-RAG Trailer",
          tagline: "Local RAG system",
          poster: "trailers/posters/dsw-local-rag.webp",
          release_mp4_url:
            "https://github.com/Sudeeparyan/Sudeep-DigitalTwin/releases/download/trailers-2026.12/DSW-Local-RAG.mp4",
          gates_passed: { authorship_gate: true, privacy_gate: true },
        },
        {
          id: "peer-leak",
          repo: "peer-collab-hidden",
          title: "Peer Repo",
          poster: "trailers/posters/peer.webp",
          release_mp4_url: "https://github.com/Sudeeparyan/Sudeep-DigitalTwin/releases/download/trailers-2026.12/p.mp4",
        },
        {
          id: "vault-poster",
          repo: "SafeRepo1",
          title: "Bad Poster",
          poster: `${privateVaultToken}/secret.webp`,
          release_mp4_url: "https://github.com/Sudeeparyan/Sudeep-DigitalTwin/releases/download/trailers-2026.12/s.mp4",
        },
        {
          id: "failed-gate",
          repo: "SafeRepo2",
          title: "Failed Privacy Gate",
          poster: "trailers/posters/ok.webp",
          gates_passed: { privacy_gate: false },
        },
        {
          id: "traversal-poster",
          repo: "SafeRepo3",
          title: "Path Traversal",
          poster: "trailers/../secrets.webp",
        },
        {
          id: "sanitized-fields",
          repo: "TRACE",
          title: `Contact ${fakeEmail}`,
          tagline: `Stored in ${fakeWinPath} and ${privateInputsToken}`,
          poster: "trailers/posters/trace.webp",
          release_mp4_url: `https://example.com/${privateVaultToken}/leak.mp4`,
        },
      ],
    };

    const parsed = parseTrailerManifest(poisonedManifest);
    expect(parsed.trailers.map((t) => t.id)).toEqual(["safe-lab", "sanitized-fields"]);

    const sanitized = parsed.trailers.find((t) => t.id === "sanitized-fields")!;
    expect(sanitized.title).toBe("TRACE");
    expect(sanitized.tagline).toBe("");
    expect(sanitized.videoUrl).toBe("");

    // Every real committed billboard passes privacy leak checks
    const realModel = buildTrailerWorldModel();
    for (const b of realModel.billboards) {
      expect(containsPrivateLeak(b.title)).toBe(false);
      expect(containsPrivateLeak(b.tagline)).toBe(false);
      expect(containsPrivateLeak(b.poster)).toBe(false);
      expect(containsPrivateLeak(b.videoUrl)).toBe(false);
      expect(containsPrivateLeak(b.displayLabel)).toBe(false);
    }
  });

  it("supports trailerScreenStore bridge subscriptions and async loadTrailerManifest fallback", async () => {
    const listener = vi.fn();
    const unsub = trailerScreenStore.subscribe(listener);
    const model = buildTrailerWorldModel();
    const policy = resolvePlaybackMode({ isMobile: true });
    const drawCalls = estimateTrailerDrawCalls({ billboardCount: model.billboards.length });

    trailerScreenStore.publish({
      billboards: model.billboards,
      activeBillboard: model.billboards[0],
      activeDistance: 6.5,
      playbackPolicy: policy,
      playbackState: "playing",
      muted: true,
      userGestured: false,
      loadedPostersCount: 13,
      drawCalls,
    });

    expect(listener).toHaveBeenCalledTimes(1);
    expect(trailerScreenStore.snapshot?.activeBillboard?.id).toBe(model.billboards[0].id);
    expect(trailerScreenStore.snapshot?.playbackState).toBe("playing");

    trailerScreenStore.reset();
    expect(trailerScreenStore.snapshot).toBeNull();
    unsub();

    // Async loader handles failed network fetch by falling back to committed 13-trailer catalog
    const failingFetch = vi.fn().mockRejectedValue(new Error("offline"));
    const fallback = await loadTrailerManifest("/trailers/trailers.json", failingFetch as unknown as typeof fetch);
    expect(fallback.count).toBe(13);

    // Async loader parses a contract-format sdt.trailer-manifest/1 response cleanly
    const contractPayload = {
      schema: "sdt.trailer-manifest/1",
      trailers: [
        {
          repo: "DSW-Local-RAG",
          title: "DSW-Local-RAG Launch",
          poster: "trailers/dsw-local-rag.webp",
          poster_bytes: 17962,
          video_url:
            "https://github.com/Sudeeparyan/Sudeep-DigitalTwin/releases/download/trailers-2026.12/DSW-Local-RAG.mp4",
          duration_s: 20,
          format: "landscape",
          credits: [],
          approved_on: "2026-12-01",
          gates: {
            privacy_scan: true,
            self_watch: true,
            file_checks: true,
            licences: true,
            owner_approved: true,
          },
        },
      ],
    };
    const okFetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => contractPayload,
    });
    const loaded = await loadTrailerManifest("/trailers/trailers.json", okFetch as unknown as typeof fetch);
    expect(loaded.count).toBe(1);
    expect(loaded.trailers[0].repo).toBe("DSW-Local-RAG");
    expect(loaded.trailers[0].approvalStatus).toBe("approved");
  });
});
