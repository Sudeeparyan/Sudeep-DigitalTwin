import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import {
  MemoryCinemaPanel,
  PUBLIC_LEARNING_LOG,
  auditPublicLearningCard,
  buildTimestampJumpUrl,
  canAccessOwnerCinema,
  createInitialMemoryCinemaState,
  createMemoryCinemaClient,
  filterOwnerWatchNotes,
  filterPublicLearningCards,
  formatTimestamp,
  formatTimestampParam,
  getPrivacyBoundaryBadge,
  isValidWatchNoteFrontmatter,
  memoryCinemaReducer,
  parseTimestampSeconds,
  resolveVisibleOwnerNotes,
  resolveVisibleRecallMoments,
  sanitizePublicLearningLog,
  type OwnerWatchNote,
  type VideoRecallMoment,
  type WatchNoteFrontmatter,
} from "../src/hud/memory-cinema";

function makeFrontmatter(overrides: Partial<WatchNoteFrontmatter> = {}): WatchNoteFrontmatter {
  return {
    title: "Hybrid RAG Evaluation Deep Dive",
    type: "resource",
    status: "active",
    tags: ["watched", "video", "rag", "evals"],
    created: "2026-11-28",
    updated: "2026-11-28",
    source: "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    source_url: "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    video_id: "dQw4w9WgXcQ",
    channel: "Retrieval Systems Lab",
    duration: "14:22",
    duration_s: 862,
    watched_at: "2026-11-28T18:30:00Z",
    intent: "Compare BM25 + cross-encoder reranking latency",
    depth: "watch",
    hero_frames: ["hero-01.webp", "hero-02.webp"],
    transcript_source: "captions",
    ...overrides,
  };
}

function makeOwnerWatchNote(overrides: Partial<OwnerWatchNote> = {}): OwnerWatchNote {
  const frontmatter = overrides.frontmatter ?? makeFrontmatter();
  const vid = frontmatter.video_id;
  const srcUrl = frontmatter.source_url;
  return {
    visibility: "owner",
    frontmatter,
    tldr: [
      "Hybrid BM25 + dense retrieval improved recall@10 by 14% over dense-only.",
      "Cross-encoder reranking kept p95 latency under 180ms at top-20 candidates.",
    ],
    key_moments: [
      {
        id: `${vid}-m1`,
        timestamp_s: 42,
        timestamp: "00:42",
        label: "BM25 + vector fusion formula",
        summary: "Reciprocal Rank Fusion baseline with k=60.",
        jump_url: buildTimestampJumpUrl(vid, 42, srcUrl),
      },
      {
        id: `${vid}-m2`,
        timestamp_s: 315,
        timestamp: "05:15",
        label: "Reranker latency budget",
        summary: "Batching 20 passages on local GPU.",
        jump_url: buildTimestampJumpUrl(vid, 315, srcUrl),
      },
    ],
    keyframes: [
      {
        filename: "hero-01.webp",
        timestamp_s: 42,
        timestamp: "00:42",
        caption: "RRF fusion diagram",
      },
      {
        filename: "hero-02.webp",
        timestamp_s: 315,
        timestamp: "05:15",
        caption: "Latency histogram benchmark",
      },
    ],
    concepts: ["hybrid-rag", "reranking"],
    note_path: "vault/watched/hybrid-rag-eval-2026-11-28.md",
    ...overrides,
  };
}

function makeRecallMoment(overrides: Partial<VideoRecallMoment> = {}): VideoRecallMoment {
  return {
    video_id: "dQw4w9WgXcQ",
    title: "Hybrid RAG Evaluation Deep Dive",
    channel: "Retrieval Systems Lab",
    note_path: "vault/watched/hybrid-rag-eval-2026-11-28.md",
    timestamp_s: 42,
    timestamp: "00:42",
    url: "https://youtu.be/dQw4w9WgXcQ?t=42",
    snippet: "Reciprocal Rank Fusion blends sparse and dense rankings cleanly.",
    score: 0.94,
    ...overrides,
  };
}

function jsonFetch(body: unknown, status = 200): typeof fetch {
  return vi.fn(async () => ({
    ok: status >= 200 && status < 300,
    status,
    headers: new Headers({ "content-type": "application/json" }),
    json: async () => body,
  })) as unknown as typeof fetch;
}

describe("SDT-UI-007 visitor isolation & Public Learning Log", () => {
  it("blocks visitor client from calling private video endpoints and never returns WatchNotes", async () => {
    const spyFetch = jsonFetch({ notes: [makeOwnerWatchNote()] });
    const visitorClient = createMemoryCinemaClient({
      baseUrl: "http://127.0.0.1:8140",
      scope: "visitor",
      ownerAuthenticated: false,
      fetchImpl: spyFetch,
    });

    const notesRes = await visitorClient.listNotes();
    expect(notesRes.ok).toBe(false);
    expect(notesRes.locked).toBe(true);
    expect(notesRes.scope).toBe("visitor");
    expect(notesRes.notes).toEqual([]);

    const recallRes = await visitorClient.recallMoments({ query: "reranking" });
    expect(recallRes.ok).toBe(false);
    expect(recallRes.locked).toBe(true);
    expect(recallRes.moments).toEqual([]);

    const ingestRes = await visitorClient.ingestVideo({ url: "https://youtu.be/dQw4w9WgXcQ" });
    expect(ingestRes.ok).toBe(false);
    expect(ingestRes.locked).toBe(true);
    expect(ingestRes.status).toBe("locked");

    // Defense-in-depth: visitor mode never even touches the network for private video endpoints.
    expect(spyFetch).not.toHaveBeenCalled();

    // Public Learning Log remains accessible in visitor mode.
    const publicCards = visitorClient.getPublicLearningLog("rag");
    expect(publicCards.length).toBeGreaterThanOrEqual(1);
    expect(publicCards.every((c) => c.visibility === "public" && c.promoted === true)).toBe(true);
  });

  it("cannot render private WatchNotes or recall hits in visitor mode even if passed as props", () => {
    const secretNote = makeOwnerWatchNote({
      frontmatter: makeFrontmatter({
        title: "PRIVATE-WATCH-TITLE-DO-NOT-LEAK",
        intent: "Secret personal study intent",
      }),
      tldr: ["Confidential transcript insight from owner watch history."],
    });
    const secretRecall = makeRecallMoment({
      title: "PRIVATE-RECALL-TITLE-DO-NOT-LEAK",
      snippet: "Confidential recall quote that must never render to visitors.",
    });

    // Visitor on Owner Cinema tab sees locked vault screen only.
    const lockedHtml = renderToStaticMarkup(
      createElement(MemoryCinemaPanel, {
        open: true,
        callerScope: "visitor",
        ownerAuthenticated: false,
        initialTab: "owner-cinema",
        initialNotes: [secretNote],
        initialRecallMoments: [secretRecall],
      }),
    );

    expect(lockedHtml).toContain("Public Only · Vault Locked");
    expect(lockedHtml).toContain("Owner Memory Cinema is Locked");
    expect(lockedHtml).toContain("Browse Public Learning Log");
    expect(lockedHtml).not.toContain("PRIVATE-WATCH-TITLE-DO-NOT-LEAK");
    expect(lockedHtml).not.toContain("Confidential transcript insight");
    expect(lockedHtml).not.toContain("PRIVATE-RECALL-TITLE-DO-NOT-LEAK");
    expect(lockedHtml).not.toContain("Confidential recall quote");
    expect(lockedHtml).not.toContain("hero-01.webp");

    // Visitor on Learning Log tab renders curated public study cards cleanly.
    const publicHtml = renderToStaticMarkup(
      createElement(MemoryCinemaPanel, {
        open: true,
        callerScope: "visitor",
        ownerAuthenticated: false,
        initialTab: "learning-log",
        initialNotes: [secretNote],
      }),
    );

    expect(publicHtml).toContain("Public Learning Log");
    expect(publicHtml).toContain("Hybrid Retrieval &amp; Reranking Evaluation Loops");
    expect(publicHtml).toContain("Vault Locked");
    expect(publicHtml).not.toContain("PRIVATE-WATCH-TITLE-DO-NOT-LEAK");
  });

  it("purges owner notes immediately when scope downgrades from owner to visitor", () => {
    const note = makeOwnerWatchNote();
    const recall = makeRecallMoment();

    let state = createInitialMemoryCinemaState({
      open: true,
      activeTab: "owner-cinema",
      callerScope: "owner",
      ownerAuthenticated: true,
      initialNotes: [note],
      initialRecallMoments: [recall],
    });

    expect(state.ownerNotes).toHaveLength(1);
    expect(state.recallMoments).toHaveLength(1);
    expect(canAccessOwnerCinema(state.callerScope, state.ownerAuthenticated)).toBe(true);

    state = memoryCinemaReducer(state, {
      type: "SET_SCOPE",
      scope: "visitor",
      ownerAuthenticated: false,
    });

    expect(state.callerScope).toBe("visitor");
    expect(state.ownerAuthenticated).toBe(false);
    expect(state.connection).toBe("locked");
    expect(state.ownerNotes).toEqual([]);
    expect(state.recallMoments).toEqual([]);
    expect(state.selectedVideoId).toBeNull();
    expect(resolveVisibleOwnerNotes("visitor", true, [note])).toEqual([]);
    expect(resolveVisibleRecallMoments("owner", false, [recall])).toEqual([]);
    expect(getPrivacyBoundaryBadge("visitor", false).label).toBe("Public Only · Vault Locked");
  });
});

describe("SDT-UI-007 Owner Cinema rendering, filtering & ?t= jump links", () => {
  it("formats ?t=<sec> jump URLs and labels accurately across YouTube, HTTP, and local sources", () => {
    expect(buildTimestampJumpUrl("dQw4w9WgXcQ", 42)).toBe("https://youtu.be/dQw4w9WgXcQ?t=42");
    expect(buildTimestampJumpUrl("dQw4w9WgXcQ", -12)).toBe("https://youtu.be/dQw4w9WgXcQ?t=0");
    expect(buildTimestampJumpUrl("dQw4w9WgXcQ", 91.6)).toBe("https://youtu.be/dQw4w9WgXcQ?t=92");

    expect(
      buildTimestampJumpUrl("web:talk-01", 125, "https://archive.example.org/watch?v=talk01"),
    ).toBe("https://archive.example.org/watch?v=talk01&t=125");

    expect(
      buildTimestampJumpUrl("web:talk-01", 60, "https://archive.example.org/watch?v=talk01&t=10"),
    ).toBe("https://archive.example.org/watch?v=talk01&t=60");

    expect(buildTimestampJumpUrl("local:ab12cd34ef56", 42)).toBe("local:ab12cd34ef56?t=42");

    expect(formatTimestamp(42)).toBe("00:42");
    expect(formatTimestamp(3665)).toBe("01:01:05");
    expect(formatTimestampParam(42)).toBe("?t=42s");
    expect(parseTimestampSeconds("?t=42s")).toBe(42);
    expect(parseTimestampSeconds("05:15")).toBe(315);
    expect(parseTimestampSeconds("1:01:05")).toBe(3665);
  });

  it("renders Owner WatchNotes, keyframes, recall hits, and ?t= jump buttons in owner mode", () => {
    const note = makeOwnerWatchNote();
    const recall = makeRecallMoment();

    const ownerHtml = renderToStaticMarkup(
      createElement(MemoryCinemaPanel, {
        open: true,
        callerScope: "owner",
        ownerAuthenticated: true,
        initialTab: "owner-cinema",
        initialNotes: [note],
        initialRecallMoments: [recall],
      }),
    );

    expect(ownerHtml).toContain("Owner Vault Unlocked");
    expect(ownerHtml).toContain("Hybrid RAG Evaluation Deep Dive");
    expect(ownerHtml).toContain("?t=42s");
    expect(ownerHtml).toContain("?t=315s");
    expect(ownerHtml).toContain("https://youtu.be/dQw4w9WgXcQ?t=42");
    expect(ownerHtml).toContain("https://youtu.be/dQw4w9WgXcQ?t=315");
    expect(ownerHtml).toContain("hero-01.webp");
    expect(ownerHtml).toContain("hero-02.webp");
    expect(ownerHtml).toContain("Timestamped Recall Matches");
    expect(ownerHtml).toContain("Queue Video to Owner Vault");
    expect(ownerHtml).not.toContain("Owner Memory Cinema is Locked");
  });

  it("filters owner WatchNotes by search query and depth accurately", () => {
    const ragNote = makeOwnerWatchNote({
      frontmatter: makeFrontmatter({
        video_id: "ragVideo0001",
        title: "Hybrid RAG Evaluation Deep Dive",
        depth: "watch",
        tags: ["watched", "video", "rag"],
      }),
    });
    const glNote = makeOwnerWatchNote({
      frontmatter: makeFrontmatter({
        video_id: "glVideo00002",
        title: "InstancedMesh Draw Call Profiling in Three.js",
        channel: "WebGL Graphics Guild",
        depth: "deep",
        intent: "Keep 3D islands under 100 draw calls",
        tags: ["watched", "video", "webgl", "threejs"],
      }),
      tldr: ["Merged static island meshes cut draw calls by 68%."],
      key_moments: [
        {
          id: "gl-m1",
          timestamp_s: 95,
          timestamp: "01:35",
          label: "InstancedMesh batching",
          summary: "Combine identical island props into one instanced draw call.",
          jump_url: "https://youtu.be/glVideo00002?t=95",
        },
      ],
      keyframes: [],
      concepts: ["instanced-mesh", "draw-calls"],
    });
    const skimNote = makeOwnerWatchNote({
      frontmatter: makeFrontmatter({
        video_id: "mcpVideo0003",
        title: "MCP Server Authorization Overview",
        channel: "Protocol Weekly",
        intent: "Review OAuth 2.1 scoped tool tokens",
        depth: "skim",
        tags: ["watched", "video", "mcp"],
      }),
      tldr: ["OAuth 2.1 scoped tokens for governed tool execution."],
      key_moments: [],
      keyframes: [],
      concepts: ["mcp", "oauth"],
    });

    const all = [ragNote, glNote, skimNote];

    expect(filterOwnerWatchNotes(all, "reranking")).toHaveLength(1);
    expect(filterOwnerWatchNotes(all, "reranking")[0].frontmatter.video_id).toBe("ragVideo0001");

    expect(filterOwnerWatchNotes(all, "draw calls")).toHaveLength(1);
    expect(filterOwnerWatchNotes(all, "draw calls")[0].frontmatter.video_id).toBe("glVideo00002");

    expect(filterOwnerWatchNotes(all, "", "deep")).toHaveLength(1);
    expect(filterOwnerWatchNotes(all, "", "deep")[0].frontmatter.video_id).toBe("glVideo00002");

    expect(filterOwnerWatchNotes(all, "", "skim")).toHaveLength(1);
    expect(filterOwnerWatchNotes(all, "", "skim")[0].frontmatter.video_id).toBe("mcpVideo0003");

    expect(filterOwnerWatchNotes(all, "nonexistent-topic")).toHaveLength(0);
  });

  it("fetches /v1/jarvis/video/{notes,recall,ingest} with Bearer auth in owner mode and locks on 403", async () => {
    const rawNote = makeOwnerWatchNote();
    const fetchSpy = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const headers = (init?.headers ?? {}) as Record<string, string>;
      expect(headers.Authorization).toBe("Bearer owner-session-token");

      if (url.includes("/v1/jarvis/video/notes")) {
        return {
          ok: true,
          status: 200,
          headers: new Headers({ "content-type": "application/json" }),
          json: async () => ({ notes: [rawNote] }),
        };
      }
      if (url.includes("/v1/jarvis/video/recall")) {
        return {
          ok: true,
          status: 200,
          headers: new Headers({ "content-type": "application/json" }),
          json: async () => ({
            scope: "owner",
            query: "reranking",
            moments: [makeRecallMoment()],
          }),
        };
      }
      if (url.includes("/v1/jarvis/video/ingest")) {
        return {
          ok: true,
          status: 201,
          headers: new Headers({ "content-type": "application/json" }),
          json: async () => ({ status: "queued", video_id: "dQw4w9WgXcQ" }),
        };
      }
      return {
        ok: false,
        status: 404,
        headers: new Headers({ "content-type": "application/json" }),
        json: async () => ({}),
      };
    }) as unknown as typeof fetch;

    const ownerClient = createMemoryCinemaClient({
      baseUrl: "http://127.0.0.1:8140",
      scope: "owner",
      ownerAuthenticated: true,
      token: "owner-session-token",
      fetchImpl: fetchSpy,
    });

    const notesRes = await ownerClient.listNotes({ depth: "watch" });
    expect(notesRes.ok).toBe(true);
    expect(notesRes.locked).toBe(false);
    expect(notesRes.notes).toHaveLength(1);
    expect(notesRes.notes[0].key_moments[0].jump_url).toBe("https://youtu.be/dQw4w9WgXcQ?t=42");

    const recallRes = await ownerClient.recallMoments({ query: "reranking", k: 5 });
    expect(recallRes.ok).toBe(true);
    expect(recallRes.moments).toHaveLength(1);
    expect(recallRes.moments[0].url).toBe("https://youtu.be/dQw4w9WgXcQ?t=42");

    const ingestRes = await ownerClient.ingestVideo({
      url: "https://youtu.be/dQw4w9WgXcQ",
      intent: "Review reranker benchmarks",
      depth: "watch",
    });
    expect(ingestRes.ok).toBe(true);
    expect(ingestRes.status).toBe("queued");

    // 403 from server immediately locks down without leaking notes
    const lockedClient = createMemoryCinemaClient({
      baseUrl: "http://127.0.0.1:8140",
      scope: "owner",
      ownerAuthenticated: true,
      fetchImpl: jsonFetch({ detail: "owner only" }, 403),
    });
    const denied = await lockedClient.listNotes();
    expect(denied.ok).toBe(false);
    expect(denied.locked).toBe(true);
    expect(denied.notes).toEqual([]);
  });

  it("validates WatchNote frontmatter strictly against watch-note.schema.json rules", () => {
    expect(isValidWatchNoteFrontmatter(makeFrontmatter())).toBe(true);
    expect(isValidWatchNoteFrontmatter(makeFrontmatter({ video_id: "bad id with spaces" }))).toBe(false);
    expect(
      isValidWatchNoteFrontmatter(
        makeFrontmatter({
          hero_frames: [
            "hero-01.webp",
            "hero-02.webp",
            "hero-03.webp",
            "hero-04.webp",
            "hero-05.webp",
            "hero-06.webp",
            "hero-07.webp",
          ],
        }),
      ),
    ).toBe(false);
    expect(isValidWatchNoteFrontmatter(makeFrontmatter({ created: "28-11-2026" }))).toBe(false);
    expect(isValidWatchNoteFrontmatter(makeFrontmatter({ duration_s: -5 }))).toBe(false);
  });
});

describe("SDT-UI-007 Public Learning Log strict public-only sanitizer", () => {
  it("verifies every static PUBLIC_LEARNING_LOG card has zero private paths, tokens, or fields", () => {
    expect(PUBLIC_LEARNING_LOG.length).toBeGreaterThanOrEqual(4);
    for (const card of PUBLIC_LEARNING_LOG) {
      const audit = auditPublicLearningCard(card);
      expect(audit.valid).toBe(true);
      expect(audit.reasons).toEqual([]);
    }
    const { safe, rejected } = sanitizePublicLearningLog(PUBLIC_LEARNING_LOG);
    expect(safe).toHaveLength(PUBLIC_LEARNING_LOG.length);
    expect(rejected).toHaveLength(0);

    // Search & topic filtering work cleanly on sanitized public cards
    expect(filterPublicLearningCards(safe, "instanced", "3D WebGL")).toHaveLength(1);
    expect(filterPublicLearningCards(safe, "instanced", "RAG & Evals")).toHaveLength(0);
  });

  it("rejects any candidate public card containing private paths, transcripts, personal video URLs, or secrets", () => {
    const vaultToken = ["private", "_vault", "/Second", "Brain/", "00-", "inbox/watched"].join("");
    const localWinPath = ["C:\\", "Us", "ers\\demo\\Desk", "top\\note.md"].join("");
    const canaryToken = ["SDT-", "CANARY-", "0123456789abcdef"].join("");
    const fakeEmail = ["demo.user", "example.invalid"].join("@");

    const contaminated = [
      // 1. Contains private WatchNote fields
      {
        ...PUBLIC_LEARNING_LOG[0],
        transcript: "[00:12] Never publish raw creator transcripts",
        hero_frames: ["hero-01.webp"],
      },
      // 2. Contains private vault path inside takeaway
      {
        ...PUBLIC_LEARNING_LOG[0],
        id: "bad-vault-path",
        takeaway: `Saved inside ${vaultToken} for later`,
      },
      // 3. Contains personal YouTube video URL
      {
        ...PUBLIC_LEARNING_LOG[0],
        id: "bad-video-url",
        referenceUrl: "https://youtu.be/dQw4w9WgXcQ?t=42",
      },
      // 4. Contains local Windows user path
      {
        ...PUBLIC_LEARNING_LOG[0],
        id: "bad-local-path",
        appliedIn: `Loaded from ${localWinPath}`,
      },
      // 5. Contains canary token or email
      {
        ...PUBLIC_LEARNING_LOG[0],
        id: "bad-canary-email",
        takeaway: `Contact ${fakeEmail} with ${canaryToken}`,
      },
      // 6. Not promoted / wrong visibility
      {
        ...PUBLIC_LEARNING_LOG[0],
        id: "bad-visibility",
        visibility: "owner",
        promoted: false,
      },
      // 7. One clean card to verify mixed batch keeps only valid cards
      PUBLIC_LEARNING_LOG[1],
    ];

    const result = sanitizePublicLearningLog(contaminated);
    expect(result.safe).toHaveLength(1);
    expect(result.safe[0].id).toBe(PUBLIC_LEARNING_LOG[1].id);
    expect(result.rejected).toHaveLength(6);

    expect(result.rejected[0].reasons).toContain("forbidden-field:transcript");
    expect(result.rejected[0].reasons).toContain("forbidden-field:hero_frames");
    expect(result.rejected[1].reasons.some((r) => r.includes("private-vault-path"))).toBe(true);
    expect(result.rejected[2].reasons.some((r) => r.includes("personal-video-url"))).toBe(true);
    expect(result.rejected[3].reasons.some((r) => r.includes("local-windows-path"))).toBe(true);
    expect(result.rejected[4].reasons.some((r) => r.includes("canary-token"))).toBe(true);
    expect(result.rejected[4].reasons.some((r) => r.includes("email-address"))).toBe(true);
    expect(result.rejected[5].reasons).toContain("visibility-not-public");
    expect(result.rejected[5].reasons).toContain("not-promoted");
  });
});
