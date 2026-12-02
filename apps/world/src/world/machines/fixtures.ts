// Schema-validated sdt.machine-events/1 fixtures (ADR-012, SDT-WLD-008):
// - DSW-Local-RAG with all 8 interactive switch combinations (chunkSize x rerank x hybridSearch)
// - All 12 flagship repository machine profiles from packages/world-data/repos/repos.json & RES-006
// - DSA Code Realm algorithm visualizer (BFS, DFS, DP, Dijkstra step replays)
// Pure domain module (AGENTS.md R13): no Three.js or React imports; browser- and Node-safe.
import {
  machineEventsSchema,
  type MachineEvents,
} from "../../../../../packages/world-data/generated/ts/machine-events";

export type MachineEvent = MachineEvents["events"][number];

export type StationKind =
  | "input"
  | "tool"
  | "store"
  | "index"
  | "retriever"
  | "model"
  | "agent"
  | "checker"
  | "gate"
  | "queue"
  | "ui"
  | "output"
  | "data"
  | "config"
  | "human";

export type HonestyMarker = "code" | "recorded" | "injected" | "counterfactual" | "scripted";

export interface MachineStation {
  id: string;
  label: string;
  kind: StationKind;
  position: readonly [number, number, number];
}

export interface MachineEdge {
  id: string;
  from: string;
  to: string;
}

export interface MachineSwitchDef {
  id: string;
  label: string;
  options: readonly (string | boolean)[];
  defaultValue: string | boolean;
  fault: boolean;
  backedBy: HonestyMarker;
}

export type SwitchValues = Record<string, string | boolean>;

export interface MachineProfile {
  id: string;
  repoName: string;
  title: string;
  summary: string;
  analogy: string;
  accentColor: string;
  stations: readonly MachineStation[];
  edges: readonly MachineEdge[];
  switches: readonly MachineSwitchDef[];
  defaultSwitches: SwitchValues;
  simulate: (switches?: SwitchValues, seed?: number) => MachineEvents;
}

export type RagChunkSize = "small" | "large";

export interface RagSwitchState {
  chunkSize: RagChunkSize;
  rerank: boolean;
  hybridSearch: boolean;
}

export type CodeRealmAlgorithmId = "bfs" | "dfs" | "dp" | "dijkstra";

export interface CodeRealmAlgorithmSpec {
  id: CodeRealmAlgorithmId;
  title: string;
  complexity: string;
  summary: string;
  accentColor: string;
}

export const CODE_REALM_PORTAL_META = {
  id: "dsa-code-realm",
  repoName: "DSA",
  title: "Code Realm",
  subtitle: "NeetCode 150 3D Algorithm Visualizer",
  accentColor: "#22d3ee",
  ringColor: "#a78bfa",
  algorithms: ["bfs", "dfs", "dp", "dijkstra"] as readonly CodeRealmAlgorithmId[],
} as const;

export const CODE_REALM_ALGORITHMS: readonly CodeRealmAlgorithmSpec[] = [
  {
    id: "bfs",
    title: "Breadth-First Search (Shortest Unweighted Path)",
    complexity: "O(V + E) time · O(V) space",
    summary: "Explores graph layers via FIFO queue to guarantee minimum hop count.",
    accentColor: "#38bdf8",
  },
  {
    id: "dfs",
    title: "Depth-First Search (Recursive Stack Traversal)",
    complexity: "O(V + E) time · O(V) space",
    summary: "Dives down each branch with a LIFO stack, recording discovery and backtrack order.",
    accentColor: "#a78bfa",
  },
  {
    id: "dp",
    title: "Dynamic Programming (Coin Change Bottom-Up Table)",
    complexity: "O(amount * coins) time · O(amount) space",
    summary: "Fills memoized subproblems from 0 to target amount with optimal substructure.",
    accentColor: "#34d399",
  },
  {
    id: "dijkstra",
    title: "Dijkstra Shortest Path (Min-Heap Relaxation)",
    complexity: "O((V + E) log V) time · O(V) space",
    summary: "Pops minimum tentative distance from a priority queue and relaxes outgoing edges.",
    accentColor: "#f59e0b",
  },
];

/**
 * Pure deterministic 32-char lowercase hex hash (4 mixed FNV-1a lanes).
 * Matches schema pattern ^[0-9a-f]{12,64}$ in both browser and Node environments.
 */
export function deterministicConfigHash(payload: string): string {
  const seeds = [0x811c9dc5, 0x9e3779b1, 0x85ebca77, 0xc2b2ae3d];
  let out = "";
  for (let lane = 0; lane < seeds.length; lane++) {
    let h = seeds[lane] >>> 0;
    for (let i = 0; i < payload.length; i++) {
      h ^= payload.charCodeAt(i) + ((lane + 1) * 31);
      h = Math.imul(h, 0x01000193) >>> 0;
    }
    h ^= h >>> 16;
    h = Math.imul(h, 0x7feb352d) >>> 0;
    h ^= h >>> 15;
    h = Math.imul(h, 0x846ca68b) >>> 0;
    h ^= h >>> 16;
    out += (h >>> 0).toString(16).padStart(8, "0");
  }
  return out;
}

function round2(n: number): number {
  const r = Math.round(n * 100) / 100;
  return r === 0 ? 0 : r;
}

/** Places stations evenly on an open horseshoe arc facing the visitor (+z). */
function arcStations(
  defs: ReadonlyArray<{ id: string; label: string; kind: StationKind }>,
  radius = 5.4,
): readonly MachineStation[] {
  const count = defs.length;
  return defs.map((d, i) => {
    const t = count <= 1 ? 0.5 : i / (count - 1);
    const angle = -Math.PI * 0.85 + t * Math.PI * 0.7; // left-back to right-back arc
    const x = round2(Math.cos(angle) * radius);
    const z = round2(Math.sin(angle) * radius * 0.85);
    const y = 0.7;
    return { ...d, position: [x, y, z] as const };
  });
}

function chainEdges(stations: readonly MachineStation[]): readonly MachineEdge[] {
  const edges: MachineEdge[] = [];
  for (let i = 0; i < stations.length - 1; i++) {
    edges.push({
      id: `e-${stations[i].id}-${stations[i + 1].id}`,
      from: stations[i].id,
      to: stations[i + 1].id,
    });
  }
  return edges;
}

function validateMachineEvents(doc: MachineEvents): MachineEvents {
  const parsed = machineEventsSchema.safeParse(doc);
  if (!parsed.success) {
    throw new Error(
      `Invalid sdt.machine-events/1 fixture for ${doc.machine}: ${parsed.error.issues
        .map((issue) => `${issue.path.join(".")}: ${issue.message}`)
        .join("; ")}`,
    );
  }
  return parsed.data;
}

// ---------------------------------------------------------------------------
// DSW-Local-RAG: All 8 Interactive Switch Combinations
// ---------------------------------------------------------------------------

export const DEFAULT_RAG_SWITCHES: RagSwitchState = {
  chunkSize: "small",
  rerank: true,
  hybridSearch: true,
};

export const RAG_SWITCH_COMBINATIONS: readonly RagSwitchState[] = [
  { chunkSize: "small", rerank: true, hybridSearch: true },
  { chunkSize: "small", rerank: true, hybridSearch: false },
  { chunkSize: "small", rerank: false, hybridSearch: true },
  { chunkSize: "small", rerank: false, hybridSearch: false },
  { chunkSize: "large", rerank: true, hybridSearch: true },
  { chunkSize: "large", rerank: true, hybridSearch: false },
  { chunkSize: "large", rerank: false, hybridSearch: true },
  { chunkSize: "large", rerank: false, hybridSearch: false },
];

export function normalizeRagSwitches(input?: SwitchValues | Partial<RagSwitchState>): RagSwitchState {
  const chunkSize: RagChunkSize = input?.chunkSize === "large" ? "large" : "small";
  const rerank = typeof input?.rerank === "boolean" ? input.rerank : DEFAULT_RAG_SWITCHES.rerank;
  const hybridSearch =
    typeof input?.hybridSearch === "boolean" ? input.hybridSearch : DEFAULT_RAG_SWITCHES.hybridSearch;
  return { chunkSize, rerank, hybridSearch };
}

export function buildDswLocalRagEvents(
  switches?: SwitchValues | Partial<RagSwitchState>,
  seed = 42,
): MachineEvents {
  const cfg = normalizeRagSwitches(switches);
  const safeSeed = Math.max(0, Math.floor(seed));
  const tag = `cs-${cfg.chunkSize}-rr-${cfg.rerank ? "on" : "off"}-hy-${cfg.hybridSearch ? "on" : "off"}`;
  const configHash = deterministicConfigHash(`dsw-local-rag:${safeSeed}:${tag}`);

  const isSmall = cfg.chunkSize === "small";
  const chunkWords = isSmall ? 256 : 512;
  const overlapWords = isSmall ? 32 : 64;
  const chunkCount = isSmall ? 24 : 12;
  const v2ChunkId = isSmall ? "hb-v2-c04-wfh" : "hb-v2-c02-policy";
  const v1ChunkId = isSmall ? "hb-v1-c03-wfh" : "hb-v1-c01-legacy";
  const travelChunkId = isSmall ? "hb-v2-c09-travel" : "hb-v2-c05-ops";

  const indexMode = cfg.hybridSearch ? "minilm-plus-bm25" : "minilm-dense-only";
  const retrievalMethod = cfg.hybridSearch ? "hybrid-rrf" : "dense-cosine";
  const topRetrieved = cfg.hybridSearch
    ? [v2ChunkId, v1ChunkId, travelChunkId]
    : [v1ChunkId, v2ChunkId, travelChunkId];

  const finalTray = cfg.rerank
    ? [v2ChunkId, travelChunkId]
    : topRetrieved.slice(0, isSmall ? 3 : 2);

  // Pure deterministic confidence formula (capped at 95 per RES-006 compliance_utils.py)
  const confidence = Math.min(
    95,
    72 + (isSmall ? 6 : 2) + (cfg.hybridSearch ? 8 : 1) + (cfg.rerank ? 9 : 0),
  );

  const verdictKey =
    confidence >= 95
      ? "ok-high-confidence"
      : confidence >= 91
        ? "ok-verified"
        : confidence >= 88
          ? "ok-reranked"
          : confidence >= 86
            ? "ok-hybrid-raw"
            : confidence >= 84
              ? "ok-broad-reranked"
              : confidence >= 82
                ? "ok-coarse-hybrid"
                : confidence >= 79
                  ? "warn-dense-drift"
                  : "warn-noisy-context";

  const topCandidateScore = cfg.hybridSearch
    ? isSmall
      ? "0.94"
      : "0.89"
    : isSmall
      ? "0.81"
      : "0.76";

  const rerankScore = isSmall ? "0.97" : "0.92";
  const answerTokens = isSmall ? 148 : 236;
  const rerankMs = cfg.rerank ? (isSmall ? 44 : 62) : 4;
  const retrievalMs = cfg.hybridSearch ? (isSmall ? 38 : 29) : (isSmall ? 24 : 18);

  const events: MachineEvent[] = [
    {
      step: 0,
      part: "library",
      action: "load-handbook",
      cards_in_context: ["query:wfh-days", "doc:handbook-v2-2024-06", "doc:handbook-v1-2024-01"],
      evidence: [
        "Invented company handbook corpus loaded (v2 says 3 WFH days, v1 said 2).",
        `Active switch profile: chunkSize=${cfg.chunkSize}, hybridSearch=${cfg.hybridSearch}, rerank=${cfg.rerank}.`,
      ],
      verdict: "ok",
      cost: { tokens: 28, ms: 12 },
      caption: `Library loads invented handbook v1 and v2 for ${cfg.chunkSize} chunk pipeline.`,
      trace: `rag:${tag}:s0-library`,
    },
    {
      step: 1,
      part: "splitter",
      action: isSmall ? "split-fine-256w" : "split-broad-512w",
      cards_in_context: [v2ChunkId, v1ChunkId, travelChunkId],
      evidence: [
        `Split into ${chunkCount} chunks of ${chunkWords} words with ${overlapWords}-word overlap.`,
        isSmall
          ? "Fine chunks isolate the WFH policy paragraph cleanly."
          : "Broad chunks bundle WFH rules with adjacent leave and travel text.",
      ],
      verdict: isSmall ? "fine-granularity" : "broad-context",
      cost: { tokens: isSmall ? 42 : 24, ms: isSmall ? 26 : 16 },
      caption: isSmall
        ? "Splitter cuts 24 tight 256-word chunks isolating the WFH policy line."
        : "Splitter cuts 12 wide 512-word chunks mixing WFH rules with leave policy.",
      trace: `rag:${tag}:s1-split-${cfg.chunkSize}`,
    },
    {
      step: 2,
      part: "embedder",
      action: indexMode,
      cards_in_context: [v2ChunkId, v1ChunkId, `index:${indexMode}`],
      evidence: [
        `Encoded ${chunkCount} chunks via all-MiniLM-L6-v2 (${isSmall ? "256w" : "512w"} spans).`,
        cfg.hybridSearch
          ? "BM25 lexical postings built alongside dense vectors for hybrid fusion."
          : "Dense vector index built only; exact keyword postings disabled.",
      ],
      verdict: cfg.hybridSearch ? "hybrid-index-ready" : "dense-index-ready",
      cost: { tokens: isSmall ? 120 : 96, ms: cfg.hybridSearch ? 82 : 64 },
      caption: cfg.hybridSearch
        ? `Embedder builds MiniLM vectors plus BM25 index across ${chunkCount} ${cfg.chunkSize} chunks.`
        : `Embedder builds dense-only MiniLM vectors across ${chunkCount} ${cfg.chunkSize} chunks.`,
      trace: `rag:${tag}:s2-embed-${cfg.hybridSearch ? "hybrid" : "dense"}`,
    },
    {
      step: 3,
      part: "retriever",
      action: retrievalMethod,
      cards_in_context: topRetrieved,
      evidence: [
        cfg.hybridSearch
          ? `Hybrid RRF matches 'work from home' and ranks ${v2ChunkId} first (score ${topCandidateScore}).`
          : `Dense cosine ranks ${v1ChunkId} ahead of ${v2ChunkId} (top score ${topCandidateScore}).`,
        `Candidate pool built from ${cfg.chunkSize} (${chunkWords}w) chunks.`,
      ],
      verdict: cfg.hybridSearch ? "v2-ranked-first" : "v1-lexical-drift",
      cost: { tokens: cfg.hybridSearch ? 64 : 40, ms: retrievalMs },
      caption: cfg.hybridSearch
        ? `Hybrid search fuses BM25 and cosine, ranking ${v2ChunkId} first (${topCandidateScore}).`
        : `Dense-only search drifts on wording, placing ${v1ChunkId} ahead (${topCandidateScore}).`,
      trace: `rag:${tag}:s3-retrieve-${retrievalMethod}`,
    },
    {
      step: 4,
      part: "reranker",
      action: cfg.rerank ? "cross-encode-rerank" : "skip-rerank",
      cards_in_context: finalTray,
      evidence: [
        cfg.rerank
          ? `Cross-encoder scores ${v2ChunkId} at ${rerankScore} and demotes outdated ${v1ChunkId}.`
          : `Reranker bypassed; raw ${retrievalMethod} ordering enters the prompt tray.`,
        `Context tray holds ${finalTray.length} ${cfg.chunkSize} chunks.`,
      ],
      verdict: cfg.rerank ? "reranked-top1-v2" : "pass-through",
      cost: { tokens: cfg.rerank ? 88 : 0, ms: rerankMs },
      caption: cfg.rerank
        ? `Reranker promotes ${v2ChunkId} (${rerankScore}) and strips stale v1 overlap.`
        : `Reranker off: raw ${cfg.hybridSearch ? "hybrid" : "dense"} tray passes straight to the model.`,
      trace: `rag:${tag}:s4-rerank-${cfg.rerank ? "on" : "off"}`,
    },
    {
      step: 5,
      part: "model",
      action: "ollama-generate",
      cards_in_context: finalTray,
      evidence: [
        `Scripted local Ollama reply over ${finalTray.length} ${cfg.chunkSize} context chunks.`,
        cfg.rerank || cfg.hybridSearch
          ? `Cites ${v2ChunkId}: handbook v2 allows 3 work-from-home days per week.`
          : `Sees ${v1ChunkId} first in tray and hedges between 2 days (v1) and 3 days (v2).`,
      ],
      verdict: cfg.rerank || cfg.hybridSearch ? "grounded-v2" : "ambiguous-v1-v2",
      cost: { tokens: answerTokens, ms: isSmall ? 310 : 420 },
      caption:
        cfg.rerank || cfg.hybridSearch
          ? `Local model answers 3 WFH days citing ${v2ChunkId} (${answerTokens} prompt tokens).`
          : `Local model sees stale ${v1ChunkId} first and hedges on 2 vs 3 WFH days.`,
      trace: `rag:${tag}:s5-model-${cfg.chunkSize}`,
    },
    {
      step: 6,
      part: "answer",
      action: "score-and-emit",
      cards_in_context: [finalTray[0], `confidence:${confidence}`],
      evidence: [
        `Computed compliance confidence score: ${confidence}/95 (${verdictKey}).`,
        `Switches: chunkSize=${cfg.chunkSize}, hybridSearch=${cfg.hybridSearch}, rerank=${cfg.rerank}.`,
      ],
      verdict: verdictKey,
      cost: { tokens: 32, ms: 22 },
      caption: `Confidence ${confidence}/95 (${verdictKey}) with ${cfg.chunkSize} chunks, hybrid ${
        cfg.hybridSearch ? "on" : "off"
      }, rerank ${cfg.rerank ? "on" : "off"}.`,
      trace: `rag:${tag}:s6-answer-${confidence}`,
    },
  ];

  return validateMachineEvents({
    schema: "sdt.machine-events/1",
    machine: "dsw-local-rag",
    seed: safeSeed,
    config_hash: configHash,
    events,
  });
}

// ---------------------------------------------------------------------------
// DSA Code Realm: BFS / DFS / DP / Dijkstra Step Replays (F-09)
// ---------------------------------------------------------------------------

export const CODE_REALM_STATIONS = arcStations(
  [
    { id: "graph-input", label: "Problem Input", kind: "input" },
    { id: "frontier", label: "Frontier Structure", kind: "queue" },
    { id: "explorer", label: "Step Explorer", kind: "agent" },
    { id: "state-table", label: "State Table", kind: "store" },
    { id: "verifier", label: "Invariant Proof", kind: "checker" },
    { id: "result-stage", label: "3D Output Stage", kind: "output" },
  ],
  5.6,
);

export const CODE_REALM_EDGES = chainEdges(CODE_REALM_STATIONS);

export function buildCodeRealmEvents(
  algorithm: CodeRealmAlgorithmId = "bfs",
  seed = 150,
): MachineEvents {
  const safeSeed = Math.max(0, Math.floor(seed));
  const configHash = deterministicConfigHash(`dsa-code-realm:${algorithm}:${safeSeed}`);

  const eventSets: Record<CodeRealmAlgorithmId, MachineEvent[]> = {
    bfs: [
      {
        step: 0,
        part: "graph-input",
        action: "load-unweighted-graph",
        cards_in_context: ["nodes:S,A,B,C,D,T", "target:T"],
        evidence: ["Adjacency list: S->[A,B], A->[C], B->[C,D], C->[T], D->[T]."],
        verdict: "ok",
        cost: { tokens: 0, ms: 6 },
        caption: "BFS loads 6-node graph and sets start node S at distance 0.",
        trace: "code-realm:bfs:s0-init",
      },
      {
        step: 1,
        part: "frontier",
        action: "enqueue-root",
        cards_in_context: ["queue:[S]", "visited:{S}"],
        evidence: ["FIFO queue seeded with S; distance map dist[S] = 0."],
        verdict: "layer-0",
        cost: { tokens: 0, ms: 8 },
        caption: "FIFO queue enqueues S as layer 0 frontier.",
        trace: "code-realm:bfs:s1-enqueue-s",
      },
      {
        step: 2,
        part: "explorer",
        action: "expand-layer-1",
        cards_in_context: ["pop:S", "queue:[A,B]", "visited:{S,A,B}"],
        evidence: ["Dequeue S; discover neighbors A and B with dist = 1."],
        verdict: "layer-1",
        cost: { tokens: 0, ms: 12 },
        caption: "Explorer pops S and discovers layer 1 nodes A and B.",
        trace: "code-realm:bfs:s2-expand-l1",
      },
      {
        step: 3,
        part: "state-table",
        action: "expand-layer-2",
        cards_in_context: ["pop:A,B", "queue:[C,D]", "dist:C=2,D=2"],
        evidence: ["Dequeue A then B; C is marked once so duplicate edge B->C is skipped."],
        verdict: "layer-2",
        cost: { tokens: 0, ms: 14 },
        caption: "State table records dist 2 for C and D while skipping revisited C.",
        trace: "code-realm:bfs:s3-expand-l2",
      },
      {
        step: 4,
        part: "verifier",
        action: "reach-target",
        cards_in_context: ["pop:C", "found:T", "dist:T=3"],
        evidence: ["Target T reached from C at minimum hop distance 3."],
        verdict: "shortest-found",
        cost: { tokens: 0, ms: 10 },
        caption: "Verifier confirms first arrival at T guarantees 3-hop shortest path.",
        trace: "code-realm:bfs:s4-verify",
      },
      {
        step: 5,
        part: "result-stage",
        action: "emit-path",
        cards_in_context: ["path:S->A->C->T", "hops:3"],
        evidence: ["BFS complete in O(V + E) visiting 6 nodes once each."],
        verdict: "ok",
        cost: { tokens: 0, ms: 8 },
        caption: "Code Realm highlights shortest unweighted path S -> A -> C -> T (3 hops).",
        trace: "code-realm:bfs:s5-emit",
      },
    ],
    dfs: [
      {
        step: 0,
        part: "graph-input",
        action: "load-dag",
        cards_in_context: ["nodes:S,A,B,C,D,T", "mode:recursive-dfs"],
        evidence: ["Directed graph S->[A,B], A->[C], C->[T], B->[D], D->[T]."],
        verdict: "ok",
        cost: { tokens: 0, ms: 6 },
        caption: "DFS loads directed graph and clears visited set and call stack.",
        trace: "code-realm:dfs:s0-init",
      },
      {
        step: 1,
        part: "frontier",
        action: "push-stack-branch",
        cards_in_context: ["stack:[S,A,C]", "visited:{S,A,C}"],
        evidence: ["LIFO call stack plunges deep along S -> A -> C before touching B."],
        verdict: "diving",
        cost: { tokens: 0, ms: 11 },
        caption: "Call stack pushes S, A, and C along the leftmost deep branch.",
        trace: "code-realm:dfs:s1-dive",
      },
      {
        step: 2,
        part: "explorer",
        action: "hit-sink-t",
        cards_in_context: ["stack:[S,A,C,T]", "finish:[T]"],
        evidence: ["Node T has no outgoing edges; record post-order finish for T."],
        verdict: "leaf-reached",
        cost: { tokens: 0, ms: 10 },
        caption: "Explorer reaches sink T and begins unwinding stack frames.",
        trace: "code-realm:dfs:s2-leaf",
      },
      {
        step: 3,
        part: "state-table",
        action: "backtrack-to-s",
        cards_in_context: ["stack:[S,B,D]", "finish:[T,C,A]"],
        evidence: ["Unwinds C and A, then explores sibling branch S -> B -> D."],
        verdict: "backtracked",
        cost: { tokens: 0, ms: 13 },
        caption: "Backtracking finishes C and A, then pivots into branch B -> D.",
        trace: "code-realm:dfs:s3-backtrack",
      },
      {
        step: 4,
        part: "verifier",
        action: "skip-visited-t",
        cards_in_context: ["edge:D->T", "visited:T", "acyclic:true"],
        evidence: ["Edge D->T meets already-finished T; zero back-edges confirm DAG."],
        verdict: "dag-verified",
        cost: { tokens: 0, ms: 9 },
        caption: "Verifier sees T already finished and confirms zero cycles in graph.",
        trace: "code-realm:dfs:s4-verify",
      },
      {
        step: 5,
        part: "result-stage",
        action: "emit-topo-order",
        cards_in_context: ["topo:S,B,D,A,C,T", "complexity:O(V+E)"],
        evidence: ["Reversed post-order yields valid topological sequence S, B, D, A, C, T."],
        verdict: "ok",
        cost: { tokens: 0, ms: 8 },
        caption: "Code Realm emits topological order S -> B -> D -> A -> C -> T.",
        trace: "code-realm:dfs:s5-emit",
      },
    ],
    dp: [
      {
        step: 0,
        part: "graph-input",
        action: "load-coin-change",
        cards_in_context: ["coins:[1,3,4]", "amount:6"],
        evidence: ["Greedy picks 4+1+1 (3 coins); optimal DP finds 3+3 (2 coins)."],
        verdict: "ok",
        cost: { tokens: 0, ms: 6 },
        caption: "DP loads Coin Change with coins [1, 3, 4] and target amount 6.",
        trace: "code-realm:dp:s0-init",
      },
      {
        step: 1,
        part: "frontier",
        action: "seed-base-case",
        cards_in_context: ["dp[0]=0", "dp[1..6]=INF"],
        evidence: ["Base state dp[0] = 0 coins; remaining cells initialized to infinity."],
        verdict: "base-ready",
        cost: { tokens: 0, ms: 8 },
        caption: "DP table seeds base case dp[0] = 0 and sets amounts 1..6 to INF.",
        trace: "code-realm:dp:s1-base",
      },
      {
        step: 2,
        part: "explorer",
        action: "fill-amounts-1-to-3",
        cards_in_context: ["dp[1]=1", "dp[2]=2", "dp[3]=1"],
        evidence: ["For amount 3, coin 3 gives dp[0]+1 = 1, beating 1+1+1 = 3."],
        verdict: "subproblems-1-3",
        cost: { tokens: 0, ms: 12 },
        caption: "Explorer fills dp[1]=1, dp[2]=2, and improves dp[3]=1 via coin 3.",
        trace: "code-realm:dp:s2-fill-low",
      },
      {
        step: 3,
        part: "state-table",
        action: "fill-amounts-4-to-6",
        cards_in_context: ["dp[4]=1", "dp[5]=2", "dp[6]=2"],
        evidence: ["At amount 6: min(dp[5]+1=3, dp[3]+1=2, dp[2]+1=3) = 2 coins."],
        verdict: "optimal-found",
        cost: { tokens: 0, ms: 15 },
        caption: "State table computes dp[6] = min(3, 2, 3) = 2 using two 3-coins.",
        trace: "code-realm:dp:s3-fill-high",
      },
      {
        step: 4,
        part: "verifier",
        action: "reconstruct-coins",
        cards_in_context: ["picked:[3,3]", "greedy:[4,1,1]"],
        evidence: ["DP beats greedy (2 coins vs 3 coins) and matches brute-force check."],
        verdict: "verified-optimal",
        cost: { tokens: 0, ms: 9 },
        caption: "Verifier confirms [3, 3] beats greedy [4, 1, 1] with exact sum 6.",
        trace: "code-realm:dp:s4-verify",
      },
      {
        step: 5,
        part: "result-stage",
        action: "emit-dp-table",
        cards_in_context: ["table:[0,1,2,1,1,2,2]", "answer:2"],
        evidence: ["Bottom-up DP completes in 18 cell transitions, O(amount * coins)."],
        verdict: "ok",
        cost: { tokens: 0, ms: 8 },
        caption: "Code Realm lights optimal DP path dp[0] -> dp[3] -> dp[6] (2 coins).",
        trace: "code-realm:dp:s5-emit",
      },
    ],
    dijkstra: [
      {
        step: 0,
        part: "graph-input",
        action: "load-weighted-graph",
        cards_in_context: ["edges:S-A(4),S-B(1),B-A(2),A-T(1),B-T(6)"],
        evidence: ["Non-negative weighted graph loaded; direct B->T costs 6, detour costs 4."],
        verdict: "ok",
        cost: { tokens: 0, ms: 6 },
        caption: "Dijkstra loads weighted graph with 5 non-negative directed edges.",
        trace: "code-realm:dijkstra:s0-init",
      },
      {
        step: 1,
        part: "frontier",
        action: "pop-source-s",
        cards_in_context: ["heap:[(1,B),(4,A)]", "settled:{S}"],
        evidence: ["Pop (0, S); relax S->B to 1 and S->A to 4 in min-heap."],
        verdict: "settled-s",
        cost: { tokens: 0, ms: 10 },
        caption: "Min-heap pops S(0) and relaxes tentative distances B=1 and A=4.",
        trace: "code-realm:dijkstra:s1-pop-s",
      },
      {
        step: 2,
        part: "explorer",
        action: "relax-from-b",
        cards_in_context: ["pop:(1,B)", "relax:A=3", "relax:T=7"],
        evidence: ["Pop (1, B); path S->B->A lowers dist[A] from 4 to 3; dist[T] = 7."],
        verdict: "improved-a",
        cost: { tokens: 0, ms: 13 },
        caption: "Popping B(1) relaxes A down from 4 to 3 and sets T tentatively to 7.",
        trace: "code-realm:dijkstra:s2-relax-b",
      },
      {
        step: 3,
        part: "state-table",
        action: "relax-from-a",
        cards_in_context: ["pop:(3,A)", "relax:T=4", "settled:{S,B,A}"],
        evidence: ["Pop (3, A); edge A->T(1) lowers dist[T] from 7 down to 4."],
        verdict: "improved-t",
        cost: { tokens: 0, ms: 12 },
        caption: "State table settles A(3) and drops target distance T from 7 to 4.",
        trace: "code-realm:dijkstra:s3-relax-a",
      },
      {
        step: 4,
        part: "verifier",
        action: "settle-target-t",
        cards_in_context: ["pop:(4,T)", "skip-stale:(4,A),(7,T)"],
        evidence: ["Stale heap entries skipped; settled dist[T] = 4 is provably minimal."],
        verdict: "optimal-weight-4",
        cost: { tokens: 0, ms: 9 },
        caption: "Verifier settles T at cost 4 and discards stale heap entries.",
        trace: "code-realm:dijkstra:s4-verify",
      },
      {
        step: 5,
        part: "result-stage",
        action: "emit-weighted-path",
        cards_in_context: ["path:S->B->A->T", "total-weight:4"],
        evidence: ["Shortest weighted path S->B->A->T has total cost 1 + 2 + 1 = 4."],
        verdict: "ok",
        cost: { tokens: 0, ms: 8 },
        caption: "Code Realm glows shortest weighted route S -> B -> A -> T (cost 4).",
        trace: "code-realm:dijkstra:s5-emit",
      },
    ],
  };

  return validateMachineEvents({
    schema: "sdt.machine-events/1",
    machine: `dsa-code-realm-${algorithm}`,
    seed: safeSeed,
    config_hash: configHash,
    events: eventSets[algorithm],
  });
}

// ---------------------------------------------------------------------------
// All 12 Flagship Repo Machine Profiles (aligned with repos.json & RES-006)
// ---------------------------------------------------------------------------

interface FlagshipStepBlueprint {
  part: string;
  action: string;
  cards: readonly string[];
  evidence: readonly string[];
  verdict: string | null;
  tokens: number;
  ms: number;
  caption: string;
}

function buildLinearFlagshipEvents(
  machine: string,
  switches: SwitchValues,
  seed: number,
  steps: readonly FlagshipStepBlueprint[],
): MachineEvents {
  const safeSeed = Math.max(0, Math.floor(seed));
  const sortedKey = Object.keys(switches)
    .sort()
    .map((k) => `${k}=${String(switches[k])}`)
    .join("&");
  const configHash = deterministicConfigHash(`${machine}:${safeSeed}:${sortedKey}`);
  const events: MachineEvent[] = steps.map((s, idx) => ({
    step: idx,
    part: s.part,
    action: s.action,
    cards_in_context: [...s.cards],
    evidence: [...s.evidence],
    verdict: s.verdict,
    cost: { tokens: s.tokens, ms: s.ms },
    caption: s.caption,
    trace: `${machine}:${sortedKey || "default"}:s${idx}-${s.part}`,
  }));
  return validateMachineEvents({
    schema: "sdt.machine-events/1",
    machine,
    seed: safeSeed,
    config_hash: configHash,
    events,
  });
}

const DSW_LOCAL_RAG_STATIONS = arcStations([
  { id: "library", label: "Document Library", kind: "store" },
  { id: "splitter", label: "Chunk Splitter", kind: "tool" },
  { id: "embedder", label: "Embedding & Index", kind: "model" },
  { id: "retriever", label: "Retriever", kind: "retriever" },
  { id: "reranker", label: "Reranker & Tray", kind: "checker" },
  { id: "model", label: "Local LLM", kind: "model" },
  { id: "answer", label: "Confidence & Answer", kind: "output" },
]);

const SECOND_BRAIN_STATIONS = arcStations([
  { id: "capture", label: "Capture", kind: "input" },
  { id: "sorter", label: "PARA Sorter", kind: "agent" },
  { id: "wiki_index", label: "Master Index (L2)", kind: "index" },
  { id: "search_index", label: "Vector Search (L3)", kind: "index" },
  { id: "graph", label: "Knowledge Graph (L4)", kind: "index" },
  { id: "librarian", label: "Librarian (L5)", kind: "agent" },
  { id: "recall", label: "Recall Output", kind: "output" },
]);

const CONVERTER_STATIONS = arcStations([
  { id: "upload", label: "Upload Form", kind: "ui" },
  { id: "analyzer", label: "File Analyser", kind: "gate" },
  { id: "class_gate", label: "Classification Gate", kind: "gate" },
  { id: "converter", label: "Markdown Converter", kind: "tool" },
  { id: "confidence", label: "Confidence Scorer", kind: "checker" },
  { id: "store", label: "Manifest Store", kind: "store" },
]);

const TRACE_STATIONS = arcStations([
  { id: "alert", label: "Tower Alert", kind: "input" },
  { id: "validator", label: "Alert Validator", kind: "checker" },
  { id: "principal", label: "Principal Agent", kind: "agent" },
  { id: "fixer", label: "Remediation Tool", kind: "tool" },
  { id: "health", label: "Health Re-Check", kind: "checker" },
  { id: "evaluate", label: "Escalation Gate", kind: "gate" },
]);

const ICARE_STATIONS = arcStations([
  { id: "principal", label: "Principal Agent", kind: "agent" },
  { id: "highway_parent", label: "Highway Parent", kind: "agent" },
  { id: "bus", label: "A2A Message Bus", kind: "queue" },
  { id: "qos", label: "QoS Monitor", kind: "checker" },
  { id: "planning", label: "Planning Child", kind: "agent" },
  { id: "results", label: "Task Results", kind: "output" },
]);

const THESIS_STATIONS = arcStations([
  { id: "sim", label: "Intersection Sim", kind: "input" },
  { id: "observer", label: "Observation Writer", kind: "tool" },
  { id: "bus", label: "Intention Bus", kind: "queue" },
  { id: "agent_a", label: "Agent A & B", kind: "agent" },
  { id: "mapper", label: "Action Mapper", kind: "tool" },
  { id: "log", label: "Episode Log", kind: "output" },
]);

const GRASP_STATIONS = arcStations([
  { id: "perception", label: "1. Perception", kind: "tool" },
  { id: "rag", label: "2. Rule Retrieval", kind: "retriever" },
  { id: "mcp", label: "3. Resource View", kind: "tool" },
  { id: "decision", label: "4. Decision Engine", kind: "agent" },
  { id: "a2a", label: "5. Intention Cast", kind: "queue" },
  { id: "safety", label: "6. Safety Check", kind: "gate" },
  { id: "optimise", label: "7. Metrics Log", kind: "output" },
]);

const UNIFUND_STATIONS = arcStations([
  { id: "onboarding", label: "Onboarding", kind: "ui" },
  { id: "connectors", label: "Connectors", kind: "tool" },
  { id: "chunks", label: "Chunk Store", kind: "store" },
  { id: "chunk_judge", label: "Quality Judge", kind: "checker" },
  { id: "level", label: "Level Calculator", kind: "gate" },
  { id: "timeline", label: "Life-Path Timeline", kind: "output" },
]);

const A11Y_STATIONS = arcStations([
  { id: "url", label: "Fixture Page", kind: "input" },
  { id: "scraper", label: "Headless Browser", kind: "tool" },
  { id: "axe", label: "axe-core Rules", kind: "checker" },
  { id: "reader", label: "Semantic Reader", kind: "model" },
  { id: "combiner", label: "Combiner", kind: "tool" },
  { id: "scorer", label: "WCAG Score", kind: "output" },
]);

const RESUME_STATIONS = arcStations([
  { id: "posting", label: "Saved Posting", kind: "input" },
  { id: "live_check", label: "Live URL Check", kind: "checker" },
  { id: "permit_gate", label: "Permit Gate", kind: "gate" },
  { id: "fit", label: "Evidence Fit", kind: "checker" },
  { id: "guard", label: "Rewrite Guard", kind: "gate" },
  { id: "verdict", label: "Readiness Verdict", kind: "output" },
]);

const DSA_STATIONS = arcStations([
  { id: "catalog", label: "NeetCode Catalog", kind: "data" },
  { id: "solution", label: "Python Solution", kind: "input" },
  { id: "proof", label: "Proof Tests", kind: "checker" },
  { id: "tracer", label: "Line Tracer", kind: "tool" },
  { id: "verifier", label: "Cross-Check", kind: "checker" },
  { id: "stage", label: "3D Lesson Stage", kind: "output" },
]);

const ACADEMY_STATIONS = arcStations([
  { id: "browser", label: "Learner Browser", kind: "ui" },
  { id: "build", label: "Build & Copy", kind: "tool" },
  { id: "bundle", label: "Static Bundle", kind: "store" },
  { id: "server", label: "FastAPI Server", kind: "tool" },
  { id: "cron", label: "Scheduled Ping", kind: "queue" },
]);

export const FLAGSHIP_MACHINE_PROFILES: readonly MachineProfile[] = [
  {
    id: "dsw-local-rag",
    repoName: "DSW-Local-RAG",
    title: "The Open-Book Exam",
    summary: "Local RAG pipeline with interactive chunkSize, hybridSearch, and rerank switches.",
    analogy: "An open-book exam where a librarian fetches pages and an examiner checks citations.",
    accentColor: "#38bdf8",
    stations: DSW_LOCAL_RAG_STATIONS,
    edges: chainEdges(DSW_LOCAL_RAG_STATIONS),
    switches: [
      {
        id: "chunkSize",
        label: "Chunk Size",
        options: ["small", "large"],
        defaultValue: "small",
        fault: false,
        backedBy: "code",
      },
      {
        id: "hybridSearch",
        label: "Hybrid Search",
        options: [true, false],
        defaultValue: true,
        fault: false,
        backedBy: "code",
      },
      {
        id: "rerank",
        label: "Reranker",
        options: [true, false],
        defaultValue: true,
        fault: false,
        backedBy: "code",
      },
    ],
    defaultSwitches: { chunkSize: "small", rerank: true, hybridSearch: true },
    simulate: (sw, seed = 42) => buildDswLocalRagEvents(sw, seed),
  },
  {
    id: "second-brain",
    repoName: "SecondBrain",
    title: "The Librarian's Desk",
    summary: "Five-level PARA memory system: capture, index, semantic vectors, graph, and librarian.",
    analogy: "A town library with a returns slot, card catalogue, link map, and night librarian.",
    accentColor: "#34d399",
    stations: SECOND_BRAIN_STATIONS,
    edges: chainEdges(SECOND_BRAIN_STATIONS),
    switches: [
      {
        id: "indexFresh",
        label: "Fresh Index",
        options: [true, false],
        defaultValue: true,
        fault: true,
        backedBy: "code",
      },
      {
        id: "minilm",
        label: "MiniLM Vectors",
        options: [true, false],
        defaultValue: true,
        fault: true,
        backedBy: "code",
      },
    ],
    defaultSwitches: { indexFresh: true, minilm: true },
    simulate: (sw = { indexFresh: true, minilm: true }, seed = 11) => {
      const fresh = sw.indexFresh !== false;
      const minilm = sw.minilm !== false;
      return buildLinearFlagshipEvents("second-brain", { indexFresh: fresh, minilm }, seed, [
        {
          part: "capture",
          action: "capture-demo-note",
          cards: ["note:semantic-idea"],
          evidence: ["Invented demo note captured into staging area."],
          verdict: "ok",
          tokens: 18,
          ms: 9,
          caption: "Capture stores an invented note on meaning-based retrieval.",
        },
        {
          part: "sorter",
          action: "para-classify",
          cards: ["note:semantic-idea", "shelf:resources"],
          evidence: ["PARA rule places note under resources with review tag."],
          verdict: "filed",
          tokens: 45,
          ms: 28,
          caption: "PARA sorter files the demo note onto the resources shelf.",
        },
        {
          part: "wiki_index",
          action: "rebuild-memory-md",
          cards: ["index:MEMORY.md"],
          evidence: [fresh ? "Master index updated with new line." : "Index skipped rebuild."],
          verdict: fresh ? "fresh" : "stale",
          tokens: 12,
          ms: fresh ? 22 : 4,
          caption: fresh
            ? "Master index refreshes MEMORY.md with the newly filed note."
            : "Master index stays stale because sync did not run.",
        },
        {
          part: "search_index",
          action: minilm ? "minilm-vectorize" : "tfidf-fallback",
          cards: ["query:related-material"],
          evidence: [
            minilm
              ? "MiniLM cosine ranks demo note #1 by semantic similarity."
              : "TF-IDF fallback scores 0 when query shares no exact words.",
          ],
          verdict: minilm && fresh ? "match" : "miss",
          tokens: minilm ? 36 : 0,
          ms: minilm ? 48 : 11,
          caption: minilm
            ? "Vector index scores the query by meaning via MiniLM."
            : "Offline TF-IDF fallback misses synonyms with zero word overlap.",
        },
        {
          part: "graph",
          action: "traverse-hubs",
          cards: ["hubs:top-10", "matches:max-8"],
          evidence: ["Knowledge graph caps view at 10 hubs and 8 ranked matches."],
          verdict: "ok",
          tokens: 0,
          ms: 15,
          caption: "Knowledge graph links the note to retrieval hubs.",
        },
        {
          part: "librarian",
          action: "night-shift-digest",
          cards: ["digest:ready"],
          evidence: ["Librarian-L5 audits orphans and compiles weekly digest."],
          verdict: "ok",
          tokens: 64,
          ms: 52,
          caption: "Librarian L5 links orphans and writes the upkeep digest.",
        },
        {
          part: "recall",
          action: "emit-ranked-notes",
          cards: [fresh && minilm ? "hit:note-semantic-idea" : "hit:none"],
          evidence: [
            fresh && minilm
              ? "Returned demo note at rank #1 with path."
              : "Stale index or TF-IDF fallback yields empty recall.",
          ],
          verdict: fresh && minilm ? "ok" : "miss",
          tokens: 16,
          ms: 10,
          caption:
            fresh && minilm
              ? "Recall returns the demo note first with graph citations."
              : "Recall misses the note due to stale index or TF-IDF fallback.",
        },
      ]);
    },
  },
  {
    id: "sudeep-final-submission",
    repoName: "Sudeep_final_submission",
    title: "The Converter Gate",
    summary: "Governed document-to-Markdown conversion with classification gate and confidence score.",
    analogy: "Photocopying a chapter with a readability stamp and a confidentiality gate.",
    accentColor: "#f59e0b",
    stations: CONVERTER_STATIONS,
    edges: chainEdges(CONVERTER_STATIONS),
    switches: [
      {
        id: "confidential",
        label: "Confidential Label",
        options: [false, true],
        defaultValue: false,
        fault: true,
        backedBy: "code",
      },
      {
        id: "aiCaptions",
        label: "AI Captions",
        options: [true, false],
        defaultValue: true,
        fault: false,
        backedBy: "code",
      },
    ],
    defaultSwitches: { confidential: false, aiCaptions: true },
    simulate: (sw = { confidential: false, aiCaptions: true }, seed = 13) => {
      const confidential = sw.confidential === true;
      const aiCaptions = sw.aiCaptions !== false;
      const pluginAllowed = aiCaptions && !confidential;
      const score = pluginAllowed ? 88 : 78;
      return buildLinearFlagshipEvents(
        "sudeep-final-submission",
        { confidential, aiCaptions },
        seed,
        [
          {
            part: "upload",
            action: "receive-policy-pack",
            cards: ["file:policy_pack.pdf", confidential ? "class:Confidential" : "class:Internal"],
            evidence: ["Invented demo document uploaded with metadata."],
            verdict: "ok",
            tokens: 0,
            ms: 14,
            caption: `Upload receives invented policy_pack (${confidential ? "Confidential" : "Internal"}).`,
          },
          {
            part: "analyzer",
            action: "inspect-structure",
            cards: ["pages:4", "images:2"],
            evidence: ["Analyser detects 2 embedded figures and recommends AI captions."],
            verdict: "ai-recommended",
            tokens: 0,
            ms: 35,
            caption: "File analyser detects embedded figures and flags AI-recommended.",
          },
          {
            part: "class_gate",
            action: confidential ? "drop-ai-plugin" : "allow-ai-plugin",
            cards: [pluginAllowed ? "plugin:enabled" : "plugin:blocked"],
            evidence: [
              confidential
                ? "Classification gate strips AI plugin for Confidential documents."
                : "Internal document passes classification policy.",
            ],
            verdict: confidential ? "silently-blocked" : "ok",
            tokens: 0,
            ms: 6,
            caption: confidential
              ? "Classification gate drops AI plugin for Confidential label."
              : "Classification gate approves standard conversion path.",
          },
          {
            part: "converter",
            action: "markitdown-convert",
            cards: ["output:policy_pack.md"],
            evidence: [
              pluginAllowed
                ? "MarkItDown converts text plus captioned figures."
                : "MarkItDown converts searchable text without figure captions.",
            ],
            verdict: "converted",
            tokens: pluginAllowed ? 140 : 0,
            ms: pluginAllowed ? 210 : 75,
            caption: pluginAllowed
              ? "Converter emits Markdown with AI figure captions attached."
              : "Converter emits text-only Markdown; figures are skipped.",
          },
          {
            part: "confidence",
            action: "compute-weighted-score",
            cards: [`score:${score}`],
            evidence: [`Weighted 35/35/15/15 scorer computes ${score}/100.`],
            verdict: score >= 85 ? "high" : "medium",
            tokens: 0,
            ms: 12,
            caption: `Confidence scorer rates conversion ${score}/100 (${score >= 85 ? "High" : "Medium"}).`,
          },
          {
            part: "store",
            action: "write-manifest",
            cards: ["manifest:sha256"],
            evidence: ["Raw file, Markdown, and SHA-256 manifest persisted locally."],
            verdict: "ok",
            tokens: 0,
            ms: 18,
            caption: "Local store saves Markdown output and SHA-256 manifest.",
          },
        ],
      );
    },
  },
  {
    id: "trace",
    repoName: "TRACE",
    title: "The Self-Healing Control Room",
    summary: "Detect, validate, remediate, and verify loop with escalation gate.",
    analogy: "An ambulance dispatcher who verifies the call, sends a crew, waits, and escalates if unstable.",
    accentColor: "#f43f5e",
    stations: TRACE_STATIONS,
    edges: chainEdges(TRACE_STATIONS),
    switches: [
      {
        id: "fixWorks",
        label: "Fix Succeeds",
        options: [true, false],
        defaultValue: true,
        fault: true,
        backedBy: "injected",
      },
      {
        id: "falseAlarm",
        label: "False Alarm",
        options: [false, true],
        defaultValue: false,
        fault: false,
        backedBy: "code",
      },
    ],
    defaultSwitches: { fixWorks: true, falseAlarm: false },
    simulate: (sw = { fixWorks: true, falseAlarm: false }, seed = 17) => {
      const fixWorks = sw.fixWorks !== false;
      const falseAlarm = sw.falseAlarm === true;
      return buildLinearFlagshipEvents("trace", { fixWorks, falseAlarm }, seed, [
        {
          part: "alert",
          action: "ingest-crash-alert",
          cards: ["tower:Tower-7", "severity:critical"],
          evidence: ["Alert: Agent Process Crash on Tower-7 in us-east-1."],
          verdict: "critical",
          tokens: 0,
          ms: 10,
          caption: "Critical alert arrives for Agent Process Crash on Tower-7.",
        },
        {
          part: "validator",
          action: "check-alert-validity",
          cards: [falseAlarm ? "status:false-positive" : "status:confirmed"],
          evidence: [
            falseAlarm ? "Health monitor rejects alert as false positive." : "Crash verified.",
          ],
          verdict: falseAlarm ? "ok-no-action" : "confirmed",
          tokens: 0,
          ms: 28,
          caption: falseAlarm
            ? "Validator detects false alarm and halts remediation cleanly."
            : "Validator confirms real tower crash and opens workflow.",
        },
        {
          part: "principal",
          action: falseAlarm ? "skip-remediation" : "select-redeploy",
          cards: [falseAlarm ? "action:none" : "action:redeploy_agent"],
          evidence: ["Issue map selects redeploy_agent for process crash."],
          verdict: falseAlarm ? "skipped" : "dispatched",
          tokens: falseAlarm ? 0 : 72,
          ms: falseAlarm ? 4 : 65,
          caption: falseAlarm
            ? "Principal agent logs false alarm with zero tool calls."
            : "Principal agent dispatches redeploy_agent and pages on-call.",
        },
        {
          part: "fixer",
          action: falseAlarm ? "noop" : "redeploy-agent",
          cards: ["tool:redeploy_agent"],
          evidence: [
            falseAlarm
              ? "No tool invoked."
              : fixWorks
                ? "Seeded remediation returns healthy container."
                : "Seeded remediation fails health startup.",
          ],
          verdict: falseAlarm ? "noop" : fixWorks ? "fixed" : "failed",
          tokens: 0,
          ms: falseAlarm ? 2 : 140,
          caption: falseAlarm
            ? "Remediation tools remain idle for false alarm."
            : fixWorks
              ? "Remediation tool redeploys Tower-7 agent successfully."
              : "Remediation tool fails to restore Tower-7 agent.",
        },
        {
          part: "health",
          action: "post-settle-probe",
          cards: ["wait:30s-simulated"],
          evidence: [
            falseAlarm || fixWorks ? "Tower-7 probe reports healthy." : "Tower-7 stays degraded.",
          ],
          verdict: falseAlarm || fixWorks ? "healthy" : "unhealthy",
          tokens: 0,
          ms: 30,
          caption:
            falseAlarm || fixWorks
              ? "Post-settle health probe verifies Tower-7 is healthy."
              : "Post-settle health probe finds Tower-7 still unhealthy.",
        },
        {
          part: "evaluate",
          action: falseAlarm || fixWorks ? "close-incident" : "escalate-humans",
          cards: [falseAlarm || fixWorks ? "outcome:resolved" : "outcome:escalated"],
          evidence: [
            falseAlarm
              ? "False positive recorded."
              : fixWorks
                ? "Resolution verified and logged."
                : "Ops item opened and engineering notified.",
          ],
          verdict: falseAlarm ? "ok-no-action" : fixWorks ? "ok" : "escalated",
          tokens: 0,
          ms: 14,
          caption:
            falseAlarm || fixWorks
              ? "Evaluation gate logs verified resolution."
              : "Evaluation gate escalates failed repair to on-call engineers.",
        },
      ]);
    },
  },
  {
    id: "icare",
    repoName: "ICARE",
    title: "The Three-Tier Command Chain",
    summary: "Principal -> Parent -> Child multi-agent coordination over an A2A ring-buffer bus.",
    analogy: "A kitchen brigade passing order tickets down a rail from head chef to line cooks.",
    accentColor: "#818cf8",
    stations: ICARE_STATIONS,
    edges: chainEdges(ICARE_STATIONS),
    switches: [
      {
        id: "lossyLink",
        label: "Lossy Link",
        options: [false, true],
        defaultValue: false,
        fault: true,
        backedBy: "code",
      },
      {
        id: "tinyBuffer",
        label: "Tiny Bus Buffer",
        options: [false, true],
        defaultValue: false,
        fault: true,
        backedBy: "code",
      },
    ],
    defaultSwitches: { lossyLink: false, tinyBuffer: false },
    simulate: (sw = { lossyLink: false, tinyBuffer: false }, seed = 19) => {
      const lossy = sw.lossyLink === true;
      const tiny = sw.tinyBuffer === true;
      return buildLinearFlagshipEvents("icare", { lossyLink: lossy, tinyBuffer: tiny }, seed, [
        {
          part: "principal",
          action: "activate-highway",
          cards: ["scenario:highway", "speed:30mps"],
          evidence: ["Principal agent sets highway parent active in registry."],
          verdict: "ok",
          tokens: 34,
          ms: 18,
          caption: "Principal activates highway parent for a 30 m/s lane change.",
        },
        {
          part: "highway_parent",
          action: "decompose-3-tasks",
          cards: ["task:track", "task:plan", "task:control"],
          evidence: ["Highway parent splits manoeuvre into track, plan, and control."],
          verdict: "ok",
          tokens: 40,
          ms: 22,
          caption: "Highway parent splits lane change into three child tasks.",
        },
        {
          part: "bus",
          action: tiny ? "hit-backpressure" : "publish-tasks",
          cards: [tiny ? "buffer:2/2-full" : "buffer:3/2048"],
          evidence: [
            tiny
              ? "Third task hits buffer_size=2 and raises BackpressureError."
              : "All three tasks queued cleanly on in-process A2A bus.",
          ],
          verdict: tiny ? "stalled" : "queued",
          tokens: 0,
          ms: 12,
          caption: tiny
            ? "Tiny 2-slot bus buffer overflows with BackpressureError on task 3."
            : "A2A ring buffer delivers all three tasks to child topics.",
        },
        {
          part: "qos",
          action: "measure-link",
          cards: [lossy ? "loss:19%" : "loss:4%", "rtt:32ms"],
          evidence: [
            lossy
              ? "Packet loss 19% exceeds 15% threshold; QoS raises warning."
              : "Link quality nominal under 15% loss and 200 ms RTT limits.",
          ],
          verdict: lossy ? "degraded" : "nominal",
          tokens: 0,
          ms: 9,
          caption: lossy
            ? "QoS monitor flags 19% packet loss above the 15% threshold."
            : "QoS monitor confirms link latency and loss within limits.",
        },
        {
          part: "planning",
          action: "execute-child-tasks",
          cards: ["child:1001", "child:1002", tiny ? "child:1003-missed" : "child:1003"],
          evidence: [
            tiny
              ? "Control child never receives dropped third task."
              : "Tracking, planning, and control children return results.",
          ],
          verdict: tiny ? "incomplete" : "ok",
          tokens: 0,
          ms: 35,
          caption: tiny
            ? "Control child stalls waiting for the dropped bus ticket."
            : "Child agents complete tracking, trajectory plan, and control.",
        },
        {
          part: "results",
          action: "tally-outcomes",
          cards: [tiny ? "completed:2,failed:1" : "completed:3,failed:0"],
          evidence: [
            tiny
              ? "Parent counts 2 completed, 1 stalled by backpressure."
              : lossy
                ? "3 completed with QoS degradation warning."
                : "3 completed and 0 failed.",
          ],
          verdict: tiny ? "stalled" : lossy ? "degraded-delivered" : "ok",
          tokens: 0,
          ms: 11,
          caption: tiny
            ? "Results tally 2 completed and 1 stalled task from bus overflow."
            : "Results tally 3 completed tasks across the three-tier hierarchy.",
        },
      ]);
    },
  },
  {
    id: "thesis-project",
    repoName: "thesis-project",
    title: "Two Cars, One Crossing",
    summary: "Seeded multi-agent intersection replay comparing baseline IDLE vs intention sharing.",
    analogy: "Two drivers at a four-way stop messaging 'I will wait' and 'I will go'.",
    accentColor: "#2dd4bf",
    stations: THESIS_STATIONS,
    edges: chainEdges(THESIS_STATIONS),
    switches: [
      {
        id: "intentions",
        label: "Intention Sharing",
        options: [true, false],
        defaultValue: true,
        fault: false,
        backedBy: "code",
      },
      {
        id: "seedChoice",
        label: "Recorded Seed",
        options: ["seed0", "seed4"],
        defaultValue: "seed0",
        fault: false,
        backedBy: "recorded",
      },
    ],
    defaultSwitches: { intentions: true, seedChoice: "seed0" },
    simulate: (sw = { intentions: true, seedChoice: "seed0" }, seed = 23) => {
      const intentions = sw.intentions !== false;
      const seed4 = sw.seedChoice === "seed4";
      const crash = !intentions || seed4;
      return buildLinearFlagshipEvents(
        "thesis-project",
        { intentions, seedChoice: seed4 ? "seed4" : "seed0" },
        seed,
        [
          {
            part: "sim",
            action: "load-episode",
            cards: [seed4 ? "seed:4" : "seed:0", "cars:2+8"],
            evidence: ["Recorded HighwayEnv intersection episode loaded (no live LLM call)."],
            verdict: "ok",
            tokens: 0,
            ms: 12,
            caption: `Intersection simulator loads recorded episode (${seed4 ? "seed 4" : "seed 0"}).`,
          },
          {
            part: "observer",
            action: "encode-scene",
            cards: ["ttc:2.4s", "risk:elevated"],
            evidence: ["Numeric positions and speeds converted into text snapshot."],
            verdict: "ok",
            tokens: 0,
            ms: 14,
            caption: "Observation writer converts distances and TTC into text.",
          },
          {
            part: "bus",
            action: intentions ? "exchange-intentions" : "silent-baseline",
            cards: [intentions ? "msg:A-yields" : "msg:none"],
            evidence: [
              intentions
                ? "Agent_A publishes yield intention to shared bus."
                : "Baseline disables communication; both cars stay silent.",
            ],
            verdict: intentions ? "shared" : "silent",
            tokens: 0,
            ms: 8,
            caption: intentions
              ? "Intention bus shares Agent A's yield plan with Agent B."
              : "Baseline mode leaves intention bus silent.",
          },
          {
            part: "agent_a",
            action: intentions ? "recorded-llm-step" : "baseline-idle",
            cards: [intentions ? "A:SLOWER,B:FASTER" : "A:IDLE,B:IDLE"],
            evidence: ["Scripted replay of recorded decision JSON at temperature 0.3."],
            verdict: "ok",
            tokens: intentions ? 110 : 0,
            ms: intentions ? 180 : 4,
            caption: intentions
              ? "Agent A slows while Agent B proceeds through the crossing."
              : "Baseline driver holds IDLE for both controlled vehicles.",
          },
          {
            part: "mapper",
            action: "apply-actions",
            cards: [intentions ? "actions:SLOWER/FASTER" : "actions:IDLE/IDLE"],
            evidence: ["Discrete action mapper validates SLOWER, IDLE, or FASTER."],
            verdict: "mapped",
            tokens: 0,
            ms: 6,
            caption: "Action mapper applies validated discrete speed controls.",
          },
          {
            part: "log",
            action: "record-episode-end",
            cards: [crash ? "collision:true" : "collision:false"],
            evidence: [
              !intentions
                ? "Baseline seed 4 log records collision at step 7."
                : seed4
                  ? "Recorded intentions seed 4 lasts 23 steps then marks collision."
                  : "Recorded intentions seed 0 clears crossing in 10 steps cleanly.",
            ],
            verdict: !intentions ? "crash" : seed4 ? "crash-later" : "ok",
            tokens: 0,
            ms: 10,
            caption: !intentions
              ? "Episode log marks a baseline crash at step 7."
              : seed4
                ? "Episode log records a later crash at step 23 even with messages."
                : "Episode log finishes 10 steps cleanly with zero collisions.",
          },
        ],
      );
    },
  },
  {
    id: "grasp",
    repoName: "GRASP",
    title: "The Seven-Step Driving Brain",
    summary: "Rule-based 7-step driving pipeline: perception, RAG, MCP view, decision, A2A, safety, log.",
    analogy: "A learner driver with a rulebook, CB radio, standard gauges, and an instructor brake.",
    accentColor: "#fb923c",
    stations: GRASP_STATIONS,
    edges: chainEdges(GRASP_STATIONS),
    switches: [
      {
        id: "a2aOn",
        label: "A2A Intentions",
        options: [true, false],
        defaultValue: true,
        fault: true,
        backedBy: "code",
      },
      {
        id: "ragOn",
        label: "Rule Retrieval",
        options: [true, false],
        defaultValue: true,
        fault: false,
        backedBy: "code",
      },
    ],
    defaultSwitches: { a2aOn: true, ragOn: true },
    simulate: (sw = { a2aOn: true, ragOn: true }, seed = 29) => {
      const a2aOn = sw.a2aOn !== false;
      const ragOn = sw.ragOn !== false;
      return buildLinearFlagshipEvents("grasp", { a2aOn, ragOn }, seed, [
        {
          part: "perception",
          action: "scan-intersection",
          cards: ["nearest:22m", "budget:15ms"],
          evidence: ["Scenario 1 two-car intersection frame read from research demo."],
          verdict: "ok",
          tokens: 0,
          ms: 15,
          caption: "Step 1 Perception spots perpendicular vehicle 22 m ahead.",
        },
        {
          part: "rag",
          action: ragOn ? "lookup-rules" : "skip-rules",
          cards: [ragOn ? "rule:yield-right" : "rule:none"],
          evidence: [
            ragOn
              ? "Retrieved 3 scenario rules from 10-entry knowledge base (fixed 45 ms)."
              : "Retrieval disabled; default branch used.",
          ],
          verdict: ragOn ? "3-rules" : "bypassed",
          tokens: 0,
          ms: ragOn ? 45 : 2,
          caption: ragOn
            ? "Step 2 Retrieval fetches 3 traffic rules for the 2-car intersection."
            : "Step 2 Retrieval disabled; agent falls back to default driving rules.",
        },
        {
          part: "mcp",
          action: "build-resource-view",
          cards: ["mcp:lidar,map,traffic,regs"],
          evidence: ["Scene normalized into four named MCP resource payloads."],
          verdict: "ok",
          tokens: 0,
          ms: 10,
          caption: "Step 3 MCP formats lidar, map, traffic, and regulation views.",
        },
        {
          part: "decision",
          action: a2aOn ? "proactive-yield" : "reactive-faster",
          cards: [a2aOn ? "pick:SLOWER" : "pick:FASTER"],
          evidence: [
            a2aOn
              ? "Rule-based GRASPAgent picks SLOWER with nearest car under 35 m."
              : "Reactive no-A2A branch picks FASTER without proactive yield.",
          ],
          verdict: a2aOn ? "yield" : "aggressive",
          tokens: 0,
          ms: 80,
          caption: a2aOn
            ? "Step 4 Decision engine selects proactive SLOWER for crossing safety."
            : "Step 4 Reactive branch accelerates into the crossing.",
        },
        {
          part: "a2a",
          action: a2aOn ? "broadcast-intent" : "silent",
          cards: [a2aOn ? "cast:SLOWER-0.91" : "cast:disabled"],
          evidence: [
            a2aOn ? "Broadcasts chosen action and reason to nearby car." : "A2A off.",
          ],
          verdict: a2aOn ? "sent" : "off",
          tokens: 0,
          ms: a2aOn ? 25 : 1,
          caption: a2aOn
            ? "Step 5 Intention broadcast sends SLOWER plan to nearby car."
            : "Step 5 Intention broadcast disabled.",
        },
        {
          part: "safety",
          action: "verify-envelope",
          cards: ["threshold:15m", a2aOn ? "status:safe" : "status:risk"],
          evidence: [
            a2aOn
              ? "Safety layer confirms SLOWER is valid inside 15 m envelope."
              : "Without proactive braking, recorded without-AI run hits collision at step 38.",
          ],
          verdict: a2aOn ? "ok" : "crash",
          tokens: 0,
          ms: 15,
          caption: a2aOn
            ? "Step 6 Safety check validates SLOWER inside the safe envelope."
            : "Step 6 Recorded no-AI run collides after reactive acceleration.",
        },
        {
          part: "optimise",
          action: "write-metrics",
          cards: [a2aOn ? "steps:100-safe" : "steps:38-crash"],
          evidence: ["Pipeline latency and outcome written to metrics log."],
          verdict: a2aOn ? "ok" : "crash",
          tokens: 0,
          ms: 8,
          caption: a2aOn
            ? "Step 7 Metrics logs 100 safe intersection steps."
            : "Step 7 Metrics logs collision at step 38 without A2A.",
        },
      ]);
    },
  },
  {
    id: "unifund-cityupstart",
    repoName: "UniFund-Cityupstart",
    title: "The Agent Level-Up Lab",
    summary: "Context-driven agent leveling showing the gap between UI connector counts and DB chunks.",
    analogy: "A game character XP bar where connectors boost the meter but only interview chunks feed simulation.",
    accentColor: "#c084fc",
    stations: UNIFUND_STATIONS,
    edges: chainEdges(UNIFUND_STATIONS),
    switches: [
      {
        id: "interviewChunks",
        label: "Interview Chunks",
        options: ["0", "15"],
        defaultValue: "15",
        fault: false,
        backedBy: "code",
      },
      {
        id: "connectors",
        label: "Connectors On",
        options: [true, false],
        defaultValue: true,
        fault: false,
        backedBy: "code",
      },
    ],
    defaultSwitches: { interviewChunks: "15", connectors: true },
    simulate: (sw = { interviewChunks: "15", connectors: true }, seed = 31) => {
      const dbChunks = sw.interviewChunks === "0" ? 0 : 15;
      const connectors = sw.connectors !== false;
      const uiCount = dbChunks + (connectors ? 20 : 0);
      const level = uiCount >= 31 ? "Max" : uiCount >= 16 ? "High" : uiCount >= 6 ? "Middle" : "Baby";
      const signal = dbChunks >= 15 ? "Strong" : "Minimal";
      return buildLinearFlagshipEvents(
        "unifund-cityupstart",
        { interviewChunks: String(dbChunks), connectors },
        seed,
        [
          {
            part: "onboarding",
            action: "collect-3-answers",
            cards: ["student:Student-A", "goal:first-product"],
            evidence: ["Invented student answers focus, goal, and fear prompts."],
            verdict: "ok",
            tokens: 24,
            ms: 15,
            caption: "Onboarding collects three baseline answers from invented Student A.",
          },
          {
            part: "connectors",
            action: connectors ? "toggle-3-connectors" : "connectors-idle",
            cards: [connectors ? "ui-boost:+20" : "ui-boost:+0"],
            evidence: [
              connectors
                ? "Simulated LinkedIn, GitHub, and Resume connectors add +20 UI counter only."
                : "No connectors enabled.",
            ],
            verdict: "ui-only",
            tokens: 0,
            ms: 10,
            caption: connectors
              ? "Connectors add 20 to the UI counter without writing database chunks."
              : "Connectors stay off; UI counter reflects database chunks only.",
          },
          {
            part: "chunks",
            action: "query-db-chunks",
            cards: [`db-chunks:${dbChunks}`, "limit:15"],
            evidence: [`Simulation endpoint reads ${dbChunks} newest DB rows (LIMIT 15).`],
            verdict: dbChunks > 0 ? "grounded" : "empty-db",
            tokens: 0,
            ms: 18,
            caption: `Chunk store supplies ${dbChunks} interview chunks to the simulator.`,
          },
          {
            part: "chunk_judge",
            action: "score-specificity",
            cards: [dbChunks > 0 ? "quality:8.4/10" : "quality:n/a"],
            evidence: ["Scripted judge scores concrete chunks 7-10 vs vague chunks 1-3."],
            verdict: dbChunks > 0 ? "concrete" : "none",
            tokens: dbChunks > 0 ? 55 : 0,
            ms: dbChunks > 0 ? 42 : 4,
            caption:
              dbChunks > 0
                ? "Chunk judge rates concrete interview facts 8.4/10."
                : "Chunk judge has zero interview chunks to evaluate.",
          },
          {
            part: "level",
            action: "compute-level",
            cards: [`ui-level:${level}`, `db-signal:${signal}`],
            evidence: [`UI shows ${level} (${uiCount}) while backend signal is ${signal}.`],
            verdict: dbChunks === 0 && connectors ? "level-without-data" : "ok",
            tokens: 0,
            ms: 7,
            caption: `Level calculator shows ${level} (${uiCount}) vs backend signal ${signal}.`,
          },
          {
            part: "timeline",
            action: "render-3-paths",
            cards: ["paths:3", "prob-sum:100"],
            evidence: [
              dbChunks > 0
                ? "Three grounded 6-month paths summing to 100%."
                : "Generic paths emitted because database holds 0 interview chunks.",
            ],
            verdict: dbChunks > 0 ? "ok" : "ok-generic",
            tokens: 130,
            ms: 190,
            caption:
              dbChunks > 0
                ? "Timeline renders three personalized paths with Strong signal banner."
                : "Timeline falls back to generic paths with Minimal signal banner.",
          },
        ],
      );
    },
  },
  {
    id: "accessibility-auditor",
    repoName: "accessibility-auditor",
    title: "The Two-Auditor Audit",
    summary: "Deterministic axe-core checks paired with an optional semantic LLM reader and WCAG penalty score.",
    analogy: "A spell-checker and a human editor marking up the same page and stapling both lists.",
    accentColor: "#facc15",
    stations: A11Y_STATIONS,
    edges: chainEdges(A11Y_STATIONS),
    switches: [
      {
        id: "semanticLayer",
        label: "Semantic Reader",
        options: [true, false],
        defaultValue: true,
        fault: false,
        backedBy: "code",
      },
      {
        id: "overlap",
        label: "Duplicate Finding",
        options: [false, true],
        defaultValue: false,
        fault: true,
        backedBy: "counterfactual",
      },
    ],
    defaultSwitches: { semanticLayer: true, overlap: false },
    simulate: (sw = { semanticLayer: true, overlap: false }, seed = 37) => {
      const semantic = sw.semanticLayer !== false;
      const overlap = sw.overlap === true;
      const axePenalties = 10 + 5 + 5; // missing alt (critical 10), unlabeled input (5), low contrast (5)
      const semanticPenalties = semantic ? 2 + 2 + (overlap ? 10 : 0) : 0;
      const score = Math.max(0, 100 - axePenalties - semanticPenalties);
      return buildLinearFlagshipEvents(
        "accessibility-auditor",
        { semanticLayer: semantic, overlap },
        seed,
        [
          {
            part: "url",
            action: "load-fixture-html",
            cards: ["fixture:sample-a11y.html"],
            evidence: ["Offline fixture page with 5 seeded accessibility defects."],
            verdict: "ok",
            tokens: 0,
            ms: 8,
            caption: "Audit job opens saved offline fixture page.",
          },
          {
            part: "scraper",
            action: "render-dom",
            cards: ["timeout:30s", "retries:0/3"],
            evidence: ["Headless browser captures DOM, headings, links, and form fields."],
            verdict: "ok",
            tokens: 0,
            ms: 110,
            caption: "Headless browser loads fixture DOM on attempt 1 of 3.",
          },
          {
            part: "axe",
            action: "run-axe-rules",
            cards: ["image-alt:critical", "label:serious", "contrast:serious"],
            evidence: ["axe-core finds 3 deterministic rule violations (-20 points)."],
            verdict: "3-findings",
            tokens: 0,
            ms: 65,
            caption: "axe-core flags missing alt text, unlabeled input, and low contrast.",
          },
          {
            part: "reader",
            action: semantic ? "semantic-review" : "skip-llm",
            cards: semantic
              ? ["link-text:moderate", "heading-jump:moderate", ...(overlap ? ["image-alt:dup"] : [])]
              : ["skipped:true"],
            evidence: [
              semantic
                ? "Scripted semantic reader catches vague 'click here' and h1->h4 jump."
                : "skipLLM flag bypasses semantic reader.",
            ],
            verdict: semantic ? (overlap ? "overlap-added" : "2-findings") : "skipped",
            tokens: semantic ? 190 : 0,
            ms: semantic ? 240 : 2,
            caption: semantic
              ? overlap
                ? "Semantic reader flags unclear link, heading jump, and repeats missing alt."
                : "Semantic reader catches vague link text and h1-to-h4 jump."
              : "Semantic reader skipped; audit uses deterministic rules only.",
          },
          {
            part: "combiner",
            action: "append-and-sort",
            cards: [`total-findings:${semantic ? (overlap ? 6 : 5) : 3}`],
            evidence: ["Combiner appends lists without deduplication and sorts by severity."],
            verdict: overlap ? "double-counted" : "combined",
            tokens: 0,
            ms: 9,
            caption: overlap
              ? "Combiner appends lists without dedupe, counting missing alt twice."
              : "Combiner tags WCAG criteria and sorts findings by severity.",
          },
          {
            part: "scorer",
            action: "compute-wcag-score",
            cards: [`score:${score}/100`],
            evidence: [`Starts at 100 minus severity penalties = ${score}/100.`],
            verdict: overlap ? "double-counted" : "ok",
            tokens: 0,
            ms: 6,
            caption: `Scorer outputs accessibility score ${score}/100 from penalty weights.`,
          },
        ],
      );
    },
  },
  {
    id: "template-resume-automation",
    repoName: "template-resume-automation",
    title: "The Honest-CV Gate",
    summary: "Evidence-locked career pipeline that checks expiry, sponsorship, rewrite guards, and never auto-submits.",
    analogy: "A captain's pre-flight checklist where ground crew block anything off the manifest.",
    accentColor: "#10b981",
    stations: RESUME_STATIONS,
    edges: chainEdges(RESUME_STATIONS),
    switches: [
      {
        id: "postingOpen",
        label: "Posting Open",
        options: [true, false],
        defaultValue: true,
        fault: true,
        backedBy: "code",
      },
      {
        id: "overreach",
        label: "Tailor Overreach",
        options: [false, true],
        defaultValue: false,
        fault: true,
        backedBy: "injected",
      },
    ],
    defaultSwitches: { postingOpen: true, overreach: false },
    simulate: (sw = { postingOpen: true, overreach: false }, seed = 41) => {
      const open = sw.postingOpen !== false;
      const overreach = sw.overreach === true;
      return buildLinearFlagshipEvents(
        "template-resume-automation",
        { postingOpen: open, overreach },
        seed,
        [
          {
            part: "posting",
            action: "normalize-job",
            cards: ["role:ML-Engineer-Demo", "profile:fictional-student"],
            evidence: ["Invented job posting normalized with deduplicated key."],
            verdict: "ok",
            tokens: 0,
            ms: 10,
            caption: "Saved posting normalized for fictional evidence registry.",
          },
          {
            part: "live_check",
            action: "verify-posting-url",
            cards: [open ? "status:open" : "status:closed"],
            evidence: [
              open ? "Posting active within 48-hour check window." : "Detected closed wording.",
            ],
            verdict: open ? "open" : "blocked",
            tokens: 0,
            ms: 45,
            caption: open
              ? "Live-check confirms demo posting is still accepting applications."
              : "Live-check detects closed posting and marks run blocked.",
          },
          {
            part: "permit_gate",
            action: "check-sponsorship",
            cards: ["sponsorship:allowed"],
            evidence: ["No sponsorship refusal phrases detected in posting text."],
            verdict: "ok",
            tokens: 0,
            ms: 8,
            caption: "Work-permit gate passes with no sponsorship exclusion found.",
          },
          {
            part: "fit",
            action: "score-evidence-matrix",
            cards: ["fit:82/100", "threshold:65"],
            evidence: ["Registered evidence clears 65/100 fit threshold and must-have floor."],
            verdict: "strong-fit",
            tokens: 68,
            ms: 54,
            caption: "Fit scorer computes 82/100 backed strictly by registered evidence.",
          },
          {
            part: "guard",
            action: overreach ? "reject-unbacked-skill" : "approve-rewrite",
            cards: [overreach ? "guard:reverted" : "guard:clean"],
            evidence: [
              overreach
                ? "Rewrite guard blocks invented never-claim skill and restores registered bullet."
                : "Reworded bullet preserves metrics and adds <= 5 words.",
            ],
            verdict: overreach ? "ok-guarded" : "ok",
            tokens: 0,
            ms: 11,
            caption: overreach
              ? "Rewrite guard rejects over-claimed skill and keeps verified wording."
              : "Rewrite guard verifies numbers and never-claim constraints.",
          },
          {
            part: "verdict",
            action: "emit-readiness",
            cards: [open ? "verdict:ready" : "verdict:blocked", "auto-submit:never"],
            evidence: ["Pipeline never auto-submits; human reviews and applies."],
            verdict: open ? (overreach ? "ok-guarded" : "ready") : "blocked",
            tokens: 0,
            ms: 9,
            caption: open
              ? "Verdict is Ready; nothing is auto-submitted without human action."
              : "Verdict is Blocked because the posting is expired.",
          },
        ],
      );
    },
  },
  {
    id: "dsa",
    repoName: "DSA",
    title: "The Lesson Recorder",
    summary: "Traces real Python NeetCode 150 solutions into verified 3D walkthrough event files.",
    analogy: "A cooking show filmed in the real kitchen with a second chef double-checking the recipe.",
    accentColor: "#22d3ee",
    stations: DSA_STATIONS,
    edges: chainEdges(DSA_STATIONS),
    switches: [
      {
        id: "problem",
        label: "Problem",
        options: ["two-sum", "valid-anagram"],
        defaultValue: "two-sum",
        fault: false,
        backedBy: "code",
      },
      {
        id: "wrongAnswer",
        label: "Inject Bug",
        options: [false, true],
        defaultValue: false,
        fault: true,
        backedBy: "injected",
      },
    ],
    defaultSwitches: { problem: "two-sum", wrongAnswer: false },
    simulate: (sw = { problem: "two-sum", wrongAnswer: false }, seed = 43) => {
      const problem = sw.problem === "valid-anagram" ? "valid-anagram" : "two-sum";
      const buggy = sw.wrongAnswer === true;
      return buildLinearFlagshipEvents("dsa", { problem, wrongAnswer: buggy }, seed, [
        {
          part: "catalog",
          action: "select-problem",
          cards: [`problem:${problem}`, "catalog:150"],
          evidence: [`Selected ${problem} from the 150-problem NeetCode catalog.`],
          verdict: "ok",
          tokens: 0,
          ms: 8,
          caption: `Catalog selects ${problem} from 150 indexed NeetCode lessons.`,
        },
        {
          part: "solution",
          action: "load-python-file",
          cards: [`file:${problem}.py`],
          evidence: ["Loads real solution source unchanged unless fault injected."],
          verdict: buggy ? "mutated" : "ok",
          tokens: 0,
          ms: 7,
          caption: buggy
            ? `Loaded mutated ${problem}.py with an injected bug.`
            : `Loaded verified ${problem}.py solution source.`,
        },
        {
          part: "proof",
          action: "run-worked-tests",
          cards: [problem === "two-sum" ? "input:[3,11,5,6],9" : "input:anagram,nagaram"],
          evidence: [
            buggy
              ? "Proof step halts build on mismatch: expected [0,3], got [1,2]."
              : "Worked example and edge-case assertions pass.",
          ],
          verdict: buggy ? "build-failed" : "passed",
          tokens: 0,
          ms: 24,
          caption: buggy
            ? "Proof step catches wrong answer and blocks lesson emission."
            : "Proof step confirms worked example passes all assertions.",
        },
        {
          part: "tracer",
          action: buggy ? "skip-trace" : "record-snapshots",
          cards: [buggy ? "snapshots:0" : "snapshots:15"],
          evidence: [
            buggy ? "Tracer skipped after proof failure." : "Captured 15 line-aligned snapshots.",
          ],
          verdict: buggy ? "aborted" : "recorded",
          tokens: 0,
          ms: buggy ? 2 : 36,
          caption: buggy
            ? "Line tracer aborted because proof tests failed."
            : "Line tracer records 15 synchronized variable snapshots.",
        },
        {
          part: "verifier",
          action: buggy ? "skip-crosscheck" : "brute-force-fuzz",
          cards: [buggy ? "fuzz:skipped" : "fuzz:1000-cases"],
          evidence: ["Cross-check compares solution against slow reference under 10s cap."],
          verdict: buggy ? "failed" : "verified",
          tokens: 0,
          ms: buggy ? 2 : 95,
          caption: buggy
            ? "Brute-force cross-check skipped until proof passes."
            : "Brute-force cross-check verifies 1,000 random inputs cleanly.",
        },
        {
          part: "stage",
          action: buggy ? "hold-stage" : "play-code-realm",
          cards: [buggy ? "lesson:not-written" : `lesson:${problem}.json`],
          evidence: [
            buggy
              ? "Broken lesson never reaches the 3D Code Realm player."
              : "Validated lesson file drives 3D stage and Code Realm portal.",
          ],
          verdict: buggy ? "build-failed" : "ok",
          tokens: 0,
          ms: 10,
          caption: buggy
            ? "Stage refuses build: no broken lesson file written."
            : "3D stage replays verified lesson in the Code Realm portal.",
        },
      ]);
    },
  },
  {
    id: "ai-academy",
    repoName: "AI_Academy",
    title: "The Academy Request Path",
    summary: "SPA client bundle copied into FastAPI static directory with deep-link reload behavior.",
    analogy: "A shop window display printed elsewhere and carried in by hand.",
    accentColor: "#60a5fa",
    stations: ACADEMY_STATIONS,
    edges: chainEdges(ACADEMY_STATIONS),
    switches: [
      {
        id: "route",
        label: "Request Path",
        options: ["/", "/ai-hub/basics"],
        defaultValue: "/",
        fault: false,
        backedBy: "code",
      },
      {
        id: "staleBundle",
        label: "Stale Bundle",
        options: [false, true],
        defaultValue: false,
        fault: true,
        backedBy: "counterfactual",
      },
    ],
    defaultSwitches: { route: "/", staleBundle: false },
    simulate: (sw = { route: "/", staleBundle: false }, seed = 47) => {
      const route = sw.route === "/ai-hub/basics" ? "/ai-hub/basics" : "/";
      const stale = sw.staleBundle === true;
      const notFound = route === "/ai-hub/basics";
      return buildLinearFlagshipEvents("ai-academy", { route, staleBundle: stale }, seed, [
        {
          part: "browser",
          action: "send-http-get",
          cards: [`GET ${route}`],
          evidence: [`Learner browser requests ${route} directly from FastAPI.`],
          verdict: "ok",
          tokens: 0,
          ms: 8,
          caption: `Browser sends GET ${route} to the FastAPI server.`,
        },
        {
          part: "build",
          action: stale ? "copy-skipped" : "copy-static",
          cards: [stale ? "bundle:yesterday" : "bundle:fresh"],
          evidence: [
            stale
              ? "Build finished but static transfer script did not copy assets."
              : "Client bundle copied into Server/static/.",
          ],
          verdict: stale ? "stale" : "fresh",
          tokens: 0,
          ms: stale ? 4 : 32,
          caption: stale
            ? "Copy step skipped; server still holds yesterday's static bundle."
            : "Build step copies fresh client bundle into /static/.",
        },
        {
          part: "bundle",
          action: "resolve-static-assets",
          cards: ["index.html", "/static/assets/app.js"],
          evidence: ["Static folder contains index.html and hashed assets."],
          verdict: stale ? "old-assets" : "ready",
          tokens: 0,
          ms: 6,
          caption: stale
            ? "Static bundle serves previous asset hashes."
            : "Static bundle exposes current index.html and scripts.",
        },
        {
          part: "server",
          action: notFound ? "return-404" : "serve-index",
          cards: [notFound ? "http:404" : "http:200"],
          evidence: [
            notFound
              ? "Server only mounts /, /index.html, /status, and /static; deep link returns 404."
              : "GET / serves index.html with 200 OK.",
          ],
          verdict: notFound ? "not-found" : stale ? "old-site" : "ok",
          tokens: 0,
          ms: 14,
          caption: notFound
            ? "FastAPI has no SPA fallback for /ai-hub/basics and returns 404."
            : stale
              ? "FastAPI returns 200 OK with yesterday's uncopied bundle."
              : "FastAPI serves index.html and /static assets cleanly.",
        },
        {
          part: "cron",
          action: "scheduled-ping",
          cards: ["cadence:25m", "path:/status"],
          evidence: ["GitHub Actions pings /status every 25 minutes."],
          verdict: notFound ? "not-found" : stale ? "old-site" : "ok",
          tokens: 0,
          ms: 10,
          caption: "Scheduled ping checks /status every 25 minutes.",
        },
      ]);
    },
  },
];

export const FLAGSHIP_MACHINE_BY_REPO: Readonly<Record<string, MachineProfile>> = Object.fromEntries(
  FLAGSHIP_MACHINE_PROFILES.map((p) => [p.repoName, p]),
);

export const FLAGSHIP_MACHINE_BY_ID: Readonly<Record<string, MachineProfile>> = Object.fromEntries(
  FLAGSHIP_MACHINE_PROFILES.map((p) => [p.id, p]),
);

export function getFlagshipMachine(idOrRepo: string): MachineProfile {
  const found = FLAGSHIP_MACHINE_BY_ID[idOrRepo] ?? FLAGSHIP_MACHINE_BY_REPO[idOrRepo];
  if (!found) {
    throw new Error(`Unknown flagship machine profile: ${idOrRepo}`);
  }
  return found;
}

export const CODE_REALM_MACHINE_PROFILE: MachineProfile = {
  id: "dsa-code-realm",
  repoName: "DSA",
  title: "Code Realm — Algorithm Visualizer",
  summary: "Interactive 3D step replay for BFS, DFS, DP, and Dijkstra from the DSA repository.",
  analogy: "A living blueprint where queues, stacks, DP tables, and heaps glow step by step.",
  accentColor: "#22d3ee",
  stations: CODE_REALM_STATIONS,
  edges: CODE_REALM_EDGES,
  switches: [
    {
      id: "algorithm",
      label: "Algorithm",
      options: ["bfs", "dfs", "dp", "dijkstra"],
      defaultValue: "bfs",
      fault: false,
      backedBy: "code",
    },
  ],
  defaultSwitches: { algorithm: "bfs" },
  simulate: (sw = { algorithm: "bfs" }, seed = 150) => {
    const raw = sw.algorithm;
    const alg: CodeRealmAlgorithmId =
      raw === "dfs" || raw === "dp" || raw === "dijkstra" ? raw : "bfs";
    return buildCodeRealmEvents(alg, seed);
  },
};
