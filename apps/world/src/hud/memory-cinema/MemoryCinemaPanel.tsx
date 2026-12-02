/**
 * Owner Memory Cinema & Public Learning Log HUD Panel (SDT-UI-007; doc 14 §4.5, AGENTS.md R13/R16/R25).
 *
 * Designed for both the 3D HUD overlay (`variant="drawer"`) and 2D routes (`variant="embedded"`).
 * Strict privacy boundary:
 * - Visitors see ONLY sanitized, opt-in Public Learning Log cards and a locked Vault screen on
 *   Owner Cinema — private WatchNotes, transcripts, keyframes, and recall hits are NEVER rendered.
 * - Authenticated owner sessions unlock WatchNotes, `?t=<sec>` timestamp jump playback, keyframe
 *   galleries, semantic recall (`/v1/jarvis/video/recall`), and queue ingest (`/v1/jarvis/video/ingest`).
 */

import { useEffect, useId, useMemo, useReducer, useRef, type FormEvent, type KeyboardEvent } from "react";
import {
  createMemoryCinemaClient,
  type MemoryCinemaApiClient,
  type MemoryCinemaClientOptions,
} from "./api";
import {
  buildTimestampJumpUrl,
  canAccessOwnerCinema,
  CINEMA_TABS,
  createInitialMemoryCinemaState,
  filterOwnerWatchNotes,
  filterPublicLearningCards,
  formatTimestamp,
  formatTimestampParam,
  getLearningLogTopics,
  getPrivacyBoundaryBadge,
  memoryCinemaReducer,
  resolveVisibleOwnerNotes,
  resolveVisibleRecallMoments,
  WATCH_DEPTH_OPTIONS,
  type CinemaCallerScope,
  type CinemaTab,
  type OwnerWatchNote,
  type PublicLearningCard,
  type SelectedPlaybackTarget,
  type VideoRecallMoment,
  type WatchDepth,
} from "./model";
import "./memory-cinema.css";

export interface MemoryCinemaPanelProps {
  open?: boolean;
  defaultOpen?: boolean;
  onOpenChange?: (open: boolean) => void;
  initialTab?: CinemaTab;
  callerScope?: CinemaCallerScope;
  ownerAuthenticated?: boolean;
  client?: MemoryCinemaApiClient;
  clientOptions?: MemoryCinemaClientOptions;
  variant?: "drawer" | "embedded";
  showLauncher?: boolean;
  publicCards?: readonly PublicLearningCard[];
  initialNotes?: readonly OwnerWatchNote[];
  initialRecallMoments?: readonly VideoRecallMoment[];
  autoFetchOwnerNotes?: boolean;
  onJumpToTimestamp?: (target: SelectedPlaybackTarget) => void;
  onRequestOwnerUnlock?: () => void;
}

export function MemoryCinemaPanel({
  open: controlledOpen,
  defaultOpen = false,
  onOpenChange,
  initialTab = "learning-log",
  callerScope = "visitor",
  ownerAuthenticated = false,
  client: providedClient,
  clientOptions,
  variant = "drawer",
  showLauncher = true,
  publicCards,
  initialNotes,
  initialRecallMoments,
  autoFetchOwnerNotes = false,
  onJumpToTimestamp,
  onRequestOwnerUnlock,
}: MemoryCinemaPanelProps) {
  const uid = useId();
  const launcherRef = useRef<HTMLButtonElement | null>(null);
  const tabRefs = useRef<Partial<Record<CinemaTab, HTMLButtonElement | null>>>({});

  const effectiveOwnerUnlocked = canAccessOwnerCinema(callerScope, ownerAuthenticated);

  const client = useMemo(
    () =>
      providedClient ??
      createMemoryCinemaClient({
        ...clientOptions,
        scope: callerScope,
        ownerAuthenticated: effectiveOwnerUnlocked,
        publicCards: publicCards ?? clientOptions?.publicCards,
      }),
    [providedClient, clientOptions, callerScope, effectiveOwnerUnlocked, publicCards],
  );

  const [state, dispatch] = useReducer(memoryCinemaReducer, undefined, () =>
    createInitialMemoryCinemaState({
      open: variant === "embedded" ? true : (controlledOpen ?? defaultOpen),
      activeTab: initialTab,
      callerScope,
      ownerAuthenticated: effectiveOwnerUnlocked,
      publicCards,
      initialNotes,
      initialRecallMoments,
    }),
  );

  // Synchronize prop-driven scope changes and immediately purge private state on downgrade.
  useEffect(() => {
    if (state.callerScope !== callerScope || state.ownerAuthenticated !== effectiveOwnerUnlocked) {
      dispatch({
        type: "SET_SCOPE",
        scope: callerScope,
        ownerAuthenticated: effectiveOwnerUnlocked,
      });
    }
  }, [callerScope, effectiveOwnerUnlocked, state.callerScope, state.ownerAuthenticated]);

  const isOpen = variant === "embedded" ? true : (controlledOpen ?? state.open);

  const setOpen = (next: boolean) => {
    if (controlledOpen === undefined) {
      dispatch({ type: next ? "OPEN" : "CLOSE" });
    }
    onOpenChange?.(next);
  };

  useEffect(() => {
    if (variant !== "drawer" || !isOpen) return;
    const onKeyDown = (e: globalThis.KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        setOpen(false);
        launcherRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [variant, isOpen]);

  const ownerUnlocked = canAccessOwnerCinema(state.callerScope, state.ownerAuthenticated);
  const privacyBadge = getPrivacyBoundaryBadge(state.callerScope, state.ownerAuthenticated);

  // Defense-in-depth: visitor scope can NEVER materialize owner notes or recall hits.
  const visibleOwnerNotes = useMemo(
    () => resolveVisibleOwnerNotes(state.callerScope, state.ownerAuthenticated, state.ownerNotes),
    [state.callerScope, state.ownerAuthenticated, state.ownerNotes],
  );

  const visibleRecallMoments = useMemo(
    () => resolveVisibleRecallMoments(state.callerScope, state.ownerAuthenticated, state.recallMoments),
    [state.callerScope, state.ownerAuthenticated, state.recallMoments],
  );

  const filteredPublicCards = useMemo(
    () => filterPublicLearningCards(state.publicCards, state.publicQuery, state.publicTopic),
    [state.publicCards, state.publicQuery, state.publicTopic],
  );

  const publicTopics = useMemo(() => getLearningLogTopics(state.publicCards), [state.publicCards]);

  const filteredOwnerNotes = useMemo(
    () => filterOwnerWatchNotes(visibleOwnerNotes, state.cinemaQuery, state.depthFilter),
    [visibleOwnerNotes, state.cinemaQuery, state.depthFilter],
  );

  const loadOwnerNotes = async () => {
    if (!ownerUnlocked || state.ownerNotesLoading) return;
    dispatch({ type: "OWNER_NOTES_LOAD_START" });
    const res = await client.listNotes({
      q: state.cinemaQuery || undefined,
      depth: state.depthFilter,
    });
    if (res.locked) {
      dispatch({ type: "SET_SCOPE", scope: "visitor", ownerAuthenticated: false });
      return;
    }
    dispatch({
      type: "OWNER_NOTES_LOAD_DONE",
      notes: res.notes,
      connection: res.ok ? "online" : res.offline ? "offline" : "idle",
      error: res.error,
    });
  };

  useEffect(() => {
    if (
      autoFetchOwnerNotes &&
      isOpen &&
      ownerUnlocked &&
      state.activeTab === "owner-cinema" &&
      state.connection === "idle" &&
      state.ownerNotes.length === 0
    ) {
      void loadOwnerNotes();
    }
  }, [autoFetchOwnerNotes, isOpen, ownerUnlocked, state.activeTab, state.connection]);

  const handleRecallSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!ownerUnlocked || state.recallPending) return;
    const query = state.cinemaQuery.trim();
    if (!query) return;
    dispatch({ type: "RECALL_START" });
    const res = await client.recallMoments({ query, k: 6 });
    if (res.locked) {
      dispatch({ type: "SET_SCOPE", scope: "visitor", ownerAuthenticated: false });
      return;
    }
    dispatch({
      type: "RECALL_DONE",
      moments: res.moments,
      connection: res.ok ? "online" : res.offline ? "offline" : "idle",
      error: res.error,
    });
  };

  const handleIngestSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!ownerUnlocked || state.ingestPending) return;
    const url = state.ingestDraft.url.trim();
    if (!url) return;
    dispatch({ type: "INGEST_START" });
    const res = await client.ingestVideo({
      url,
      intent: state.ingestDraft.intent.trim() || undefined,
      depth: state.ingestDraft.depth,
    });
    if (res.locked) {
      dispatch({ type: "SET_SCOPE", scope: "visitor", ownerAuthenticated: false });
      return;
    }
    dispatch({
      type: "INGEST_DONE",
      message: res.ok ? res.message : null,
      error: res.ok ? null : res.error ?? res.message,
      connection: res.ok ? "online" : res.offline ? "offline" : "idle",
      resetDraft: res.ok,
    });
  };

  const triggerTimestampJump = (target: SelectedPlaybackTarget) => {
    dispatch({ type: "SELECT_PLAYBACK", target });
    onJumpToTimestamp?.(target);
  };

  const handleTabKeyDown = (e: KeyboardEvent<HTMLButtonElement>, currentIdx: number) => {
    let targetIdx: number | null = null;
    if (e.key === "ArrowRight") targetIdx = (currentIdx + 1) % CINEMA_TABS.length;
    else if (e.key === "ArrowLeft") targetIdx = (currentIdx - 1 + CINEMA_TABS.length) % CINEMA_TABS.length;
    else if (e.key === "Home") targetIdx = 0;
    else if (e.key === "End") targetIdx = CINEMA_TABS.length - 1;

    if (targetIdx !== null) {
      e.preventDefault();
      const nextTab = CINEMA_TABS[targetIdx].id;
      dispatch({ type: "SET_TAB", tab: nextTab });
      tabRefs.current[nextTab]?.focus();
    }
  };

  const stopWorldKeyLeak = (e: KeyboardEvent<HTMLElement>) => {
    if (e.key !== "Escape") {
      e.stopPropagation();
    }
  };

  const titleId = `${uid}-title`;
  const panelBody = (
    <section
      className={`mc-panel ${variant === "embedded" ? "mc-embedded" : ""}`}
      role={variant === "drawer" ? "dialog" : "region"}
      aria-modal={variant === "drawer" ? true : undefined}
      aria-labelledby={titleId}
      onKeyDown={stopWorldKeyLeak}
    >
      <header className="mc-header">
        <div className="mc-header-row">
          <div className="mc-title-group">
            <h2 id={titleId} className="mc-title">
              Memory Cinema &amp; Learning Log
            </h2>
            <p className="mc-subtitle">{privacyBadge.summary}</p>
          </div>
          {variant === "drawer" && (
            <button
              type="button"
              className="mc-close"
              onClick={() => {
                setOpen(false);
                launcherRef.current?.focus();
              }}
              aria-label="Close Memory Cinema panel"
            >
              ✕
            </button>
          )}
        </div>

        <div className="mc-badges" aria-label="Privacy boundary status">
          <span
            className={`mc-badge tone-${privacyBadge.tone}`}
            title={privacyBadge.title}
            data-testid="privacy-boundary-badge"
          >
            {privacyBadge.label}
          </span>
          <span className="mc-badge">{state.publicCards.length} Public Cards</span>
          {ownerUnlocked ? (
            <span className="mc-badge tone-coral">{visibleOwnerNotes.length} WatchNotes</span>
          ) : (
            <span className="mc-badge">Owner Cinema Locked</span>
          )}
        </div>
      </header>

      <div className="mc-tablist" role="tablist" aria-label="Memory Cinema views">
        {CINEMA_TABS.map((tab, idx) => {
          const selected = state.activeTab === tab.id;
          return (
            <button
              key={tab.id}
              ref={(el) => {
                tabRefs.current[tab.id] = el;
              }}
              id={`${uid}-tab-${tab.id}`}
              type="button"
              role="tab"
              className="mc-tab"
              aria-selected={selected}
              aria-controls={`${uid}-panel-${tab.id}`}
              tabIndex={selected ? 0 : -1}
              onClick={() => dispatch({ type: "SET_TAB", tab: tab.id })}
              onKeyDown={(e) => handleTabKeyDown(e, idx)}
            >
              <span>{tab.label}</span>
              <span className="mc-tab-pill">
                {tab.id === "learning-log"
                  ? "Public"
                  : ownerUnlocked
                    ? "Owner"
                    : "Vault Locked"}
              </span>
            </button>
          );
        })}
      </div>

      <div className="mc-body">
        {state.activeTab === "learning-log" && (
          <div
            id={`${uid}-panel-learning-log`}
            role="tabpanel"
            aria-labelledby={`${uid}-tab-learning-log`}
            className="mc-section"
          >
            <p className="mc-notice" role="note">
              <strong>Public Learning Log:</strong> Curated opt-in engineering takeaways written in Sudeep&rsquo;s own
              words. Private watch history, transcripts, vault links, and third-party video frames are never published.
            </p>

            <div className="mc-search-bar">
              <input
                id={`${uid}-public-search`}
                type="search"
                className="mc-input"
                value={state.publicQuery}
                onChange={(e) => dispatch({ type: "SET_PUBLIC_QUERY", query: e.target.value })}
                placeholder="Search public study cards, topics, or tags…"
                aria-label="Search public learning log"
              />
            </div>

            <div className="mc-chips" role="group" aria-label="Filter learning log by topic">
              <button
                type="button"
                className="mc-chip"
                aria-pressed={state.publicTopic === "all"}
                onClick={() => dispatch({ type: "SET_PUBLIC_TOPIC", topic: "all" })}
              >
                All topics
              </button>
              {publicTopics.map((topic) => (
                <button
                  key={topic}
                  type="button"
                  className="mc-chip"
                  aria-pressed={state.publicTopic === topic}
                  onClick={() => dispatch({ type: "SET_PUBLIC_TOPIC", topic })}
                >
                  {topic}
                </button>
              ))}
            </div>

            {filteredPublicCards.length === 0 ? (
              <p className="mc-empty">No public study cards match your current search filter.</p>
            ) : (
              <div className="mc-card-grid" role="list" aria-label="Public Learning Log cards">
                {filteredPublicCards.map((card) => (
                  <article key={card.id} className="mc-public-card" role="listitem">
                    <div className="mc-card-head">
                      <h3 className="mc-card-title">{card.title}</h3>
                      <span className="mc-pill">{card.topic}</span>
                    </div>
                    <div className="mc-card-meta">
                      <span>{card.creator}</span>
                      <span aria-hidden="true">·</span>
                      <time dateTime={card.studyDate}>{card.studyDate}</time>
                    </div>
                    <p className="mc-takeaway">{card.takeaway}</p>
                    <p className="mc-applied">
                      <strong>Applied in:</strong> {card.appliedIn}
                    </p>
                    <div className="mc-tags">
                      {card.tags.map((tag) => (
                        <span key={tag} className="mc-pill">
                          #{tag}
                        </span>
                      ))}
                    </div>
                    {card.referenceUrl && (
                      <a
                        className="mc-link"
                        href={card.referenceUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        Open public reference ↗
                      </a>
                    )}
                  </article>
                ))}
              </div>
            )}
          </div>
        )}

        {state.activeTab === "owner-cinema" && (
          <div
            id={`${uid}-panel-owner-cinema`}
            role="tabpanel"
            aria-labelledby={`${uid}-tab-owner-cinema`}
            className="mc-section"
          >
            {!ownerUnlocked ? (
              <section
                className="mc-lock-card"
                aria-label="Owner Memory Cinema locked"
                data-testid="owner-cinema-locked"
              >
                <div className="mc-lock-icon" aria-hidden="true">
                  🔒
                </div>
                <h3>Owner Memory Cinema is Locked</h3>
                <p>
                  Private WatchNotes, timestamped transcript recall, and hero keyframe strips live exclusively inside
                  the owner&rsquo;s local encrypted vault. Visitor sessions can browse the sanitized{" "}
                  <strong>Public Learning Log</strong> only.
                </p>
                <div className="mc-lock-actions">
                  <button
                    type="button"
                    className="mc-btn primary"
                    onClick={() => dispatch({ type: "SET_TAB", tab: "learning-log" })}
                  >
                    Browse Public Learning Log
                  </button>
                  {onRequestOwnerUnlock && (
                    <button type="button" className="mc-btn" onClick={onRequestOwnerUnlock}>
                      Sign in as Owner
                    </button>
                  )}
                </div>
              </section>
            ) : (
              <>
                <form className="mc-search-bar" onSubmit={handleRecallSubmit}>
                  <input
                    id={`${uid}-cinema-search`}
                    type="search"
                    className="mc-input"
                    value={state.cinemaQuery}
                    onChange={(e) => dispatch({ type: "SET_CINEMA_QUERY", query: e.target.value })}
                    placeholder="Filter WatchNotes or ask semantic recall…"
                    aria-label="Search owner memory cinema"
                  />
                  <button
                    type="submit"
                    className="mc-btn primary"
                    disabled={state.recallPending || !state.cinemaQuery.trim()}
                  >
                    {state.recallPending ? "Recalling…" : "Recall"}
                  </button>
                  <button
                    type="button"
                    className="mc-btn"
                    disabled={state.ownerNotesLoading}
                    onClick={() => void loadOwnerNotes()}
                  >
                    {state.ownerNotesLoading ? "Syncing…" : "Sync"}
                  </button>
                </form>

                <div className="mc-chips" role="group" aria-label="Filter WatchNotes by watch depth">
                  {WATCH_DEPTH_OPTIONS.map((opt) => (
                    <button
                      key={opt.value}
                      type="button"
                      className="mc-chip"
                      aria-pressed={state.depthFilter === opt.value}
                      onClick={() => dispatch({ type: "SET_DEPTH_FILTER", depth: opt.value })}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>

                {state.ownerError && (
                  <p className="mc-notice tone-warn" role="status">
                    {state.ownerError}
                  </p>
                )}

                {state.activePlayback && (
                  <section className="mc-playback-bar" aria-label="Active timestamp playback target">
                    <div className="mc-card-head">
                      <div>
                        <p className="mc-section-heading">Selected Timestamp Frame</p>
                        <strong>{state.activePlayback.title}</strong>
                      </div>
                      <a
                        className="mc-jump-btn"
                        href={state.activePlayback.jumpUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        Open {formatTimestampParam(state.activePlayback.timestamp_s)} ↗
                      </a>
                    </div>
                    <div className="mc-card-meta">
                      <span>{state.activePlayback.timestamp}</span>
                      <span aria-hidden="true">·</span>
                      <span>{state.activePlayback.label}</span>
                      {state.activePlayback.keyframeFilename && (
                        <>
                          <span aria-hidden="true">·</span>
                          <span>{state.activePlayback.keyframeFilename}</span>
                        </>
                      )}
                    </div>
                  </section>
                )}

                {visibleRecallMoments.length > 0 && (
                  <section className="mc-recall-box" aria-label="Semantic recall moments">
                    <h3 className="mc-section-heading">Timestamped Recall Matches</h3>
                    <ul className="mc-recall-list">
                      {visibleRecallMoments.map((moment) => {
                        const jumpUrl =
                          moment.url || buildTimestampJumpUrl(moment.video_id, moment.timestamp_s);
                        const paramLabel = formatTimestampParam(moment.timestamp_s);
                        return (
                          <li
                            key={`${moment.video_id}-${moment.timestamp_s}`}
                            className="mc-recall-item"
                          >
                            <div className="mc-moment-body">
                              <strong>
                                {moment.title} ({moment.timestamp})
                              </strong>
                              <span>{moment.snippet}</span>
                            </div>
                            <button
                              type="button"
                              className="mc-jump-btn"
                              aria-label={`Jump to ${moment.title} at ${moment.timestamp} (${paramLabel})`}
                              onClick={() =>
                                triggerTimestampJump({
                                  videoId: moment.video_id,
                                  title: moment.title,
                                  timestamp_s: moment.timestamp_s,
                                  timestamp: moment.timestamp,
                                  jumpUrl,
                                  label: moment.snippet || `Recall @ ${moment.timestamp}`,
                                })
                              }
                            >
                              {paramLabel}
                            </button>
                          </li>
                        );
                      })}
                    </ul>
                  </section>
                )}

                {filteredOwnerNotes.length === 0 ? (
                  <p className="mc-empty">
                    {visibleOwnerNotes.length === 0
                      ? "No private WatchNotes loaded yet. Click Sync to fetch from your local Jarvis Video Memory service or queue a video below."
                      : "No WatchNotes match your current query and depth filter."}
                  </p>
                ) : (
                  <div className="mc-card-grid" role="list" aria-label="Owner WatchNotes">
                    {filteredOwnerNotes.map((note) => {
                      const fm = note.frontmatter;
                      const selected = state.selectedVideoId === fm.video_id;
                      return (
                        <article
                          key={fm.video_id}
                          className={`mc-note-card ${selected ? "is-selected" : ""}`}
                          role="listitem"
                        >
                          <div className="mc-card-head">
                            <button
                              type="button"
                              className="mc-note-select"
                              aria-expanded={selected}
                              onClick={() =>
                                dispatch({
                                  type: "SELECT_NOTE",
                                  videoId: selected ? null : fm.video_id,
                                })
                              }
                            >
                              <h3 className="mc-card-title">{fm.title}</h3>
                              <div className="mc-card-meta">
                                <span>{fm.channel || "Local recording"}</span>
                                <span aria-hidden="true">·</span>
                                <span>{fm.duration}</span>
                                <span aria-hidden="true">·</span>
                                <span>{fm.created}</span>
                              </div>
                            </button>
                            <span className={`mc-pill depth-${fm.depth}`}>{fm.depth}</span>
                          </div>

                          {fm.intent && fm.intent !== "(none)" && (
                            <p className="mc-takeaway">
                              <strong>Intent:</strong> {fm.intent}
                            </p>
                          )}

                          {note.tldr.length > 0 && (
                            <ul className="mc-tldr-list" aria-label="TL;DR summary">
                              {note.tldr.map((bullet, idx) => (
                                <li key={`${fm.video_id}-tldr-${idx}`}>{bullet}</li>
                              ))}
                            </ul>
                          )}

                          {note.key_moments.length > 0 && (
                            <div>
                              <p className="mc-section-heading">Key Moments (?t= jump links)</p>
                              <ul className="mc-moment-list">
                                {note.key_moments.map((moment) => {
                                  const jumpUrl =
                                    moment.jump_url ||
                                    buildTimestampJumpUrl(fm.video_id, moment.timestamp_s, fm.source_url);
                                  const paramLabel = formatTimestampParam(moment.timestamp_s);
                                  return (
                                    <li key={moment.id} className="mc-moment-item">
                                      <div className="mc-moment-body">
                                        <strong>
                                          [{moment.timestamp}] {moment.label}
                                        </strong>
                                        {moment.summary && <span>{moment.summary}</span>}
                                      </div>
                                      <button
                                        type="button"
                                        className="mc-jump-btn"
                                        data-jump-url={jumpUrl}
                                        aria-label={`Jump to ${moment.label} at ${moment.timestamp} (${paramLabel})`}
                                        onClick={() =>
                                          triggerTimestampJump({
                                            videoId: fm.video_id,
                                            title: fm.title,
                                            timestamp_s: moment.timestamp_s,
                                            timestamp: moment.timestamp,
                                            jumpUrl,
                                            label: moment.label,
                                          })
                                        }
                                      >
                                        {paramLabel}
                                      </button>
                                    </li>
                                  );
                                })}
                              </ul>
                            </div>
                          )}

                          {note.keyframes.length > 0 && (
                            <div>
                              <p className="mc-section-heading">Keyframe Strip</p>
                              <div className="mc-keyframe-strip" role="group" aria-label={`Keyframes for ${fm.title}`}>
                                {note.keyframes.map((kf) => {
                                  const jumpUrl = buildTimestampJumpUrl(
                                    fm.video_id,
                                    kf.timestamp_s,
                                    fm.source_url,
                                  );
                                  const isActive =
                                    state.activePlayback?.videoId === fm.video_id &&
                                    state.activePlayback?.keyframeFilename === kf.filename;
                                  return (
                                    <button
                                      key={kf.filename}
                                      type="button"
                                      className={`mc-frame-card ${isActive ? "is-active" : ""}`}
                                      aria-label={`Inspect ${kf.filename} at ${kf.timestamp} (${formatTimestampParam(kf.timestamp_s)})`}
                                      onClick={() =>
                                        triggerTimestampJump({
                                          videoId: fm.video_id,
                                          title: fm.title,
                                          timestamp_s: kf.timestamp_s,
                                          timestamp: kf.timestamp || formatTimestamp(kf.timestamp_s),
                                          jumpUrl,
                                          label: kf.caption,
                                          keyframeFilename: kf.filename,
                                        })
                                      }
                                    >
                                      <div className="mc-frame-thumb">
                                        {kf.src ? (
                                          <img src={kf.src} alt={kf.caption} loading="lazy" />
                                        ) : (
                                          <span>{kf.filename}</span>
                                        )}
                                        <span className="mc-frame-stamp">{kf.timestamp}</span>
                                      </div>
                                      <span className="mc-frame-caption">{kf.caption}</span>
                                    </button>
                                  );
                                })}
                              </div>
                            </div>
                          )}

                          <div className="mc-tags">
                            {fm.tags.map((tag) => (
                              <span key={tag} className="mc-pill">
                                #{tag}
                              </span>
                            ))}
                            {note.concepts.map((concept) => (
                              <span key={concept} className="mc-pill">
                                [[{concept}]]
                              </span>
                            ))}
                          </div>
                        </article>
                      );
                    })}
                  </div>
                )}

                <form className="mc-ingest-form" onSubmit={handleIngestSubmit} aria-label="Queue video for Watch-Memory">
                  <p className="mc-section-heading">Queue Video to Owner Vault</p>
                  <input
                    id={`${uid}-ingest-url`}
                    type="url"
                    className="mc-input"
                    value={state.ingestDraft.url}
                    onChange={(e) =>
                      dispatch({ type: "INGEST_UPDATE_DRAFT", patch: { url: e.target.value } })
                    }
                    placeholder="https://youtu.be/... or video URL"
                    aria-label="Video URL to ingest"
                  />
                  <div className="mc-ingest-row">
                    <input
                      id={`${uid}-ingest-intent`}
                      type="text"
                      className="mc-input"
                      value={state.ingestDraft.intent}
                      onChange={(e) =>
                        dispatch({ type: "INGEST_UPDATE_DRAFT", patch: { intent: e.target.value } })
                      }
                      placeholder="Why are you watching this? (optional)"
                      aria-label="Watch intent"
                    />
                    <select
                      id={`${uid}-ingest-depth`}
                      className="mc-select"
                      value={state.ingestDraft.depth}
                      onChange={(e) =>
                        dispatch({
                          type: "INGEST_UPDATE_DRAFT",
                          patch: { depth: e.target.value as WatchDepth },
                        })
                      }
                      aria-label="Watch depth"
                    >
                      <option value="skim">Skim (captions)</option>
                      <option value="watch">Watch (+ frames)</option>
                      <option value="deep">Deep (+ hook)</option>
                    </select>
                    <button
                      type="submit"
                      className="mc-btn primary"
                      disabled={state.ingestPending || !state.ingestDraft.url.trim()}
                    >
                      {state.ingestPending ? "Queuing…" : "Queue"}
                    </button>
                  </div>
                  {state.ingestMessage && (
                    <p className="mc-notice" role="status">
                      {state.ingestMessage}
                    </p>
                  )}
                </form>
              </>
            )}
          </div>
        )}
      </div>
    </section>
  );

  return (
    <div className="mc-root">
      {variant === "drawer" && showLauncher && !isOpen && (
        <button
          ref={launcherRef}
          type="button"
          className="mc-launcher"
          onClick={() => setOpen(true)}
          aria-label="Open Memory Cinema and Learning Log panel"
          aria-haspopup="dialog"
        >
          <span className="mc-launcher-dot" aria-hidden="true" />
          <span>{ownerUnlocked ? "Memory Cinema" : "Learning Log"}</span>
        </button>
      )}
      {variant === "drawer" ? (
        isOpen ? (
          <div
            className="mc-backdrop"
            onClick={(e) => {
              if (e.target === e.currentTarget) {
                setOpen(false);
                launcherRef.current?.focus();
              }
            }}
          >
            {panelBody}
          </div>
        ) : null
      ) : (
        panelBody
      )}
    </div>
  );
}
