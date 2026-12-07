/**
 * Twin Chat, Self-Simulation & Quick-Capture HUD Panel (SDT-UI-001).
 *
 * Designed for both the 3D HUD overlay (`variant="drawer"`) and 2D routes (`variant="embedded"`).
 * All business rules, parsers, formatters, and credential sanitization live in `./state` and `./api`
 * (AGENTS.md R13, R16).
 */

import { useEffect, useId, useMemo, useReducer, useRef, type FormEvent, type KeyboardEvent } from "react";
import {
  createTwinClient,
  sanitizeCapturePayload,
  type CallerScope,
  type LedgerDomain,
  type PersonaMode,
  type PreMortemReport,
  type SimulationMode,
  type SimulationResult,
  type TwinApiClient,
  type TwinClientOptions,
} from "./api";
import {
  createInitialTwinState,
  formatShieldWarnings,
  formatSimulationBranches,
  getActiveThread,
  getCallerBadge,
  getModeBadge,
  LEDGER_DOMAIN_OPTIONS,
  parseTagInput,
  SIMULATION_MODE_OPTIONS,
  TWIN_TABS,
  twinReducer,
  type FormattedBranchCard,
  type FormattedShieldSummary,
  type TwinTab,
} from "./state";
import "./twin.css";

export interface TwinPanelProps {
  open?: boolean;
  defaultOpen?: boolean;
  onOpenChange?: (open: boolean) => void;
  initialTab?: TwinTab;
  initialMode?: PersonaMode;
  callerScope?: CallerScope;
  client?: TwinApiClient;
  clientOptions?: TwinClientOptions;
  variant?: "drawer" | "embedded";
  showLauncher?: boolean;
  initialSimulation?: SimulationResult | null;
  initialPreMortem?: PreMortemReport | null;
}

const STARTER_PROMPTS: Record<PersonaMode, readonly string[]> = {
  twin: [
    "Walk me through your Forward-Deployed AI architecture playbook.",
    "What did you build across Soliton Technologies and NCI MSc AI?",
  ],
  copilot: [
    "Outline a 30-day RAG + MCP execution checklist with guardrails.",
    "Summarize Sudeep's core engineering pillars for a technical review.",
  ],
};

let seqCounter = 0;
function nextId(prefix: string): string {
  seqCounter += 1;
  return `${prefix}-${Date.now()}-${seqCounter}`;
}

export function TwinPanel({
  open: controlledOpen,
  defaultOpen = false,
  onOpenChange,
  initialTab = "chat",
  initialMode = "twin",
  callerScope: initialScope = "visitor",
  client: providedClient,
  clientOptions,
  variant = "drawer",
  showLauncher = true,
  initialSimulation = null,
  initialPreMortem = null,
}: TwinPanelProps) {
  const uid = useId();
  const tabRefs = useRef<Partial<Record<TwinTab, HTMLButtonElement | null>>>({});
  const launcherRef = useRef<HTMLButtonElement | null>(null);

  const client = useMemo(
    () => providedClient ?? createTwinClient(clientOptions),
    [providedClient, clientOptions],
  );

  const [state, dispatch] = useReducer(twinReducer, undefined, () => {
    const base = createInitialTwinState({
      open: variant === "embedded" ? true : (controlledOpen ?? defaultOpen),
      activeTab: initialTab,
      mode: initialMode,
      callerScope: initialScope,
    });
    if (initialSimulation) {
      return {
        ...base,
        simulationResult: initialSimulation,
        premortemReport: initialPreMortem ?? initialSimulation.premortem_shield,
      };
    }
    if (initialPreMortem) {
      return { ...base, premortemReport: initialPreMortem };
    }
    return base;
  });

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

  const activeThread = getActiveThread(state);
  const callerBadge = getCallerBadge(state.callerScope);
  const modeBadge = getModeBadge(state.mode);
  const formattedBranches = useMemo(
    () => formatSimulationBranches(state.simulationResult),
    [state.simulationResult],
  );
  const formattedShield = useMemo(
    () => formatShieldWarnings(state.premortemReport),
    [state.premortemReport],
  );

  const capturePreview = useMemo(() => {
    if (!state.captureDraft.text.trim() && !state.captureDraft.title.trim()) {
      return { redactions: 0, redactedKinds: [] as string[] };
    }
    const res = sanitizeCapturePayload({
      text: state.captureDraft.text,
      title: state.captureDraft.title || null,
      tags: parseTagInput(state.captureDraft.tagsInput),
    });
    return { redactions: res.redactions, redactedKinds: res.redactedKinds };
  }, [state.captureDraft]);

  const handleTabKeyDown = (e: KeyboardEvent<HTMLButtonElement>, currentIdx: number) => {
    let targetIdx: number | null = null;
    if (e.key === "ArrowRight") targetIdx = (currentIdx + 1) % TWIN_TABS.length;
    else if (e.key === "ArrowLeft") targetIdx = (currentIdx - 1 + TWIN_TABS.length) % TWIN_TABS.length;
    else if (e.key === "Home") targetIdx = 0;
    else if (e.key === "End") targetIdx = TWIN_TABS.length - 1;

    if (targetIdx !== null) {
      e.preventDefault();
      const targetTab = TWIN_TABS[targetIdx].id;
      dispatch({ type: "SET_TAB", tab: targetTab });
      tabRefs.current[targetTab]?.focus();
    }
  };

  const stopWorldKeyLeak = (e: KeyboardEvent<HTMLElement>) => {
    if (e.key !== "Escape") {
      e.stopPropagation();
    }
  };

  const submitChatPrompt = async (promptText: string) => {
    const trimmed = promptText.trim();
    if (!trimmed || state.chatPending) return;
    const now = new Date().toISOString();
    dispatch({ type: "CHAT_SUBMIT_START", id: nextId("usr"), prompt: trimmed, timestamp: now });
    const response = await client.askPersona({
      mode: state.mode,
      prompt: trimmed,
      as_visitor: state.callerScope === "visitor",
    });
    dispatch({
      type: "CHAT_SUBMIT_SUCCESS",
      id: nextId("ast"),
      response,
      timestamp: new Date().toISOString(),
    });
  };

  const handleChatSubmit = (e: FormEvent) => {
    e.preventDefault();
    void submitChatPrompt(state.chatDraft);
  };

  const handleSimulationSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const question = state.simulationForm.question.trim();
    if (!question || state.simulationPending) return;
    dispatch({ type: "SIM_RUN_START" });
    const result = await client.runSimulation({
      question,
      mode: state.simulationForm.mode,
      horizon_days: state.simulationForm.horizonDays,
      weekly_hours: state.simulationForm.weeklyHours,
      domain: state.simulationForm.domain || null,
      as_visitor: state.callerScope === "visitor",
    });
    dispatch({ type: "SIM_RUN_SUCCESS", result });
  };

  const handlePreMortemCheck = async () => {
    const proposal = state.simulationForm.question.trim();
    if (!proposal || state.premortemPending) return;
    dispatch({ type: "PREMORTEM_START" });
    const report = await client.runPreMortem({
      proposal,
      domain: state.simulationForm.domain || null,
      k: 5,
    });
    dispatch({ type: "PREMORTEM_SUCCESS", report });
  };

  const handleCaptureSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const rawText = state.captureDraft.text.trim();
    if (!rawText || state.capturePending) return;
    const tags = parseTagInput(state.captureDraft.tagsInput);
    const sanitized = sanitizeCapturePayload({
      text: rawText,
      title: state.captureDraft.title.trim() || null,
      tags,
    });
    if (!sanitized.payload.text) return;

    const itemId = nextId("cap");
    dispatch({
      type: "CAPTURE_START",
      item: {
        id: itemId,
        title: sanitized.payload.title || sanitized.payload.text.slice(0, 48),
        text: sanitized.payload.text,
        tags: sanitized.payload.tags,
        status: "pending",
        createdAt: new Date().toISOString(),
        path: "",
        offlineDemo: state.connection === "offline_demo",
        redactionCount: sanitized.redactions,
        redactedKinds: sanitized.redactedKinds,
      },
    });

    const response = await client.captureMemory({
      text: sanitized.payload.text,
      title: sanitized.payload.title,
      tags: sanitized.payload.tags,
    });
    dispatch({
      type: "CAPTURE_COMPLETE",
      id: itemId,
      response: {
        ...response,
        sanitized_redactions: Math.max(response.sanitized_redactions, sanitized.redactions),
        redacted_kinds: response.redacted_kinds.length > 0 ? response.redacted_kinds : sanitized.redactedKinds,
      },
    });
  };

  const connectionBadge =
    state.connection === "online"
      ? { label: "Live Jarvis", className: "conn-online" }
      : state.connection === "offline_demo"
        ? { label: "Offline Demo", className: "conn-offline" }
        : { label: "Auto-Connect", className: "" };

  const titleId = `${uid}-title`;
  const panelBody = (
    <section
      className={`twin-panel ${variant === "embedded" ? "twin-embedded" : ""}`}
      role={variant === "drawer" ? "dialog" : "region"}
      aria-modal={variant === "drawer" ? true : undefined}
      aria-labelledby={titleId}
      onKeyDown={stopWorldKeyLeak}
    >
      <header className="twin-header">
        <div className="twin-header-row">
          <div className="twin-title-group">
            <h2 id={titleId} className="twin-title">
              Digital Twin &amp; Jarvis
            </h2>
            <p className="twin-subtitle">{modeBadge.summary}</p>
          </div>
          {variant === "drawer" && (
            <button
              type="button"
              className="twin-close"
              onClick={() => {
                setOpen(false);
                launcherRef.current?.focus();
              }}
              aria-label="Close Digital Twin panel"
            >
              ✕
            </button>
          )}
        </div>
        <div className="twin-badges" aria-label="Session status">
          <span className={`twin-badge scope-${callerBadge.tone}`} title={callerBadge.title}>
            {callerBadge.label}
          </span>
          <span className={`twin-badge ${connectionBadge.className}`}>{connectionBadge.label}</span>
          <span className="twin-badge">{modeBadge.label}</span>
        </div>
      </header>

      <div className="twin-tablist" role="tablist" aria-label="Digital Twin views">
        {TWIN_TABS.map((tab, idx) => {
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
              className="twin-tab"
              aria-selected={selected}
              aria-controls={`${uid}-panel-${tab.id}`}
              tabIndex={selected ? 0 : -1}
              onClick={() => dispatch({ type: "SET_TAB", tab: tab.id })}
              onKeyDown={(e) => handleTabKeyDown(e, idx)}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      <div className="twin-body">
        {state.activeTab === "chat" && (
          <div
            id={`${uid}-panel-chat`}
            role="tabpanel"
            aria-labelledby={`${uid}-tab-chat`}
            className="twin-form"
          >
            <div className="twin-mode-bar" role="group" aria-label="Persona mode">
              <button
                type="button"
                className="twin-mode-btn"
                aria-pressed={state.mode === "twin"}
                aria-label="Switch to first-person Sudeep Digital Twin mode"
                onClick={() => dispatch({ type: "SET_MODE", mode: "twin" })}
              >
                <strong>Sudeep Twin</strong>
                <small>1st-person cognitive twin</small>
              </button>
              <button
                type="button"
                className="twin-mode-btn"
                aria-pressed={state.mode === "copilot"}
                aria-label="Switch to third-person Jarvis Strategic Co-Pilot mode"
                onClick={() => dispatch({ type: "SET_MODE", mode: "copilot" })}
              >
                <strong>Jarvis Co-Pilot</strong>
                <small>3rd-person strategist</small>
              </button>
            </div>

            <div className="twin-chips" role="group" aria-label="Suggested prompts">
              {STARTER_PROMPTS[state.mode].map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  className="twin-chip"
                  disabled={state.chatPending}
                  onClick={() => void submitChatPrompt(prompt)}
                >
                  {prompt}
                </button>
              ))}
            </div>

            <div className="twin-thread" role="log" aria-live="polite" aria-label="Conversation thread">
              {activeThread.length === 0 ? (
                <p className="twin-empty">
                  Ask {modeBadge.label} about Sudeep&rsquo;s engineering background, RAG/MCP architecture, or
                  trade-offs. Connects to local Jarvis when running, or falls back to offline demo responses.
                </p>
              ) : (
                activeThread.map((msg) => (
                  <article key={msg.id} className={`twin-msg role-${msg.role}`}>
                    <div className="twin-msg-meta">
                      <strong>{msg.role === "user" ? "You" : msg.mode === "twin" ? "Sudeep Twin" : "Jarvis Co-Pilot"}</strong>
                      {msg.offlineDemo && <span className="twin-pill tone-offline">offline demo</span>}
                      {msg.guardrailTriggered && <span className="twin-pill tone-warn">guardrail</span>}
                      {msg.tier && !msg.offlineDemo && <span className="twin-pill">{msg.tier}</span>}
                    </div>
                    <p className="twin-msg-content">{msg.content}</p>
                    {msg.ledgerWarnings && msg.ledgerWarnings.length > 0 && (
                      <ul className="twin-ledger-notes" aria-label="Ledger warnings">
                        {msg.ledgerWarnings.map((w) => (
                          <li key={w}>{w}</li>
                        ))}
                      </ul>
                    )}
                    {msg.sources && msg.sources.length > 0 && (
                      <ul className="twin-sources" aria-label="Cited sources">
                        {msg.sources.map((src) => (
                          <li key={`${src.n}-${src.path}`}>
                            [{src.n}] {src.title}
                          </li>
                        ))}
                      </ul>
                    )}
                  </article>
                ))
              )}
              {state.chatPending && (
                <p className="twin-empty" role="status">
                  Thinking as {modeBadge.label}…
                </p>
              )}
            </div>

            <form className="twin-form" onSubmit={handleChatSubmit}>
              <div className="twin-field">
                <label htmlFor={`${uid}-chat-input`}>Message {modeBadge.label}</label>
                <textarea
                  id={`${uid}-chat-input`}
                  className="twin-textarea"
                  value={state.chatDraft}
                  onChange={(e) => dispatch({ type: "SET_CHAT_DRAFT", text: e.target.value })}
                  placeholder={
                    state.mode === "twin"
                      ? "Ask Sudeep's Twin about architecture, repos, or experience…"
                      : "Ask Jarvis Co-Pilot for a strategic checklist or briefing…"
                  }
                  aria-label="Chat message"
                />
              </div>
              <div className="twin-actions">
                <button
                  type="submit"
                  className="twin-btn primary"
                  disabled={state.chatPending || !state.chatDraft.trim()}
                >
                  {state.chatPending ? "Sending…" : "Send"}
                </button>
                {activeThread.length > 0 && (
                  <button
                    type="button"
                    className="twin-btn"
                    onClick={() => dispatch({ type: "CHAT_CLEAR_THREAD" })}
                    aria-label="Clear current chat thread"
                  >
                    Clear
                  </button>
                )}
              </div>
            </form>
          </div>
        )}

        {state.activeTab === "simulate" && (
          <div
            id={`${uid}-panel-simulate`}
            role="tabpanel"
            aria-labelledby={`${uid}-tab-simulate`}
            className="twin-form"
          >
            <form className="twin-form" onSubmit={handleSimulationSubmit}>
              <div className="twin-field">
                <label htmlFor={`${uid}-sim-question`}>Decision or Plan to Simulate</label>
                <textarea
                  id={`${uid}-sim-question`}
                  className="twin-textarea"
                  value={state.simulationForm.question}
                  onChange={(e) =>
                    dispatch({ type: "SIM_UPDATE_FORM", patch: { question: e.target.value } })
                  }
                  placeholder="e.g. Ship a vertical RAG + MCP slice in 30 days vs building two parallel apps at once…"
                  aria-label="Simulation decision question"
                />
              </div>

              <div className="twin-field-grid">
                <div className="twin-field">
                  <label htmlFor={`${uid}-sim-mode`}>Simulation Mode</label>
                  <select
                    id={`${uid}-sim-mode`}
                    className="twin-select"
                    value={state.simulationForm.mode}
                    onChange={(e) =>
                      dispatch({
                        type: "SIM_UPDATE_FORM",
                        patch: { mode: e.target.value as SimulationMode },
                      })
                    }
                  >
                    {SIMULATION_MODE_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="twin-field">
                  <label htmlFor={`${uid}-sim-domain`}>Domain</label>
                  <select
                    id={`${uid}-sim-domain`}
                    className="twin-select"
                    value={state.simulationForm.domain}
                    onChange={(e) =>
                      dispatch({
                        type: "SIM_UPDATE_FORM",
                        patch: { domain: e.target.value as LedgerDomain | "" },
                      })
                    }
                  >
                    {LEDGER_DOMAIN_OPTIONS.map((opt) => (
                      <option key={opt.label} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="twin-field">
                  <label htmlFor={`${uid}-sim-horizon`}>Horizon (days)</label>
                  <input
                    id={`${uid}-sim-horizon`}
                    type="number"
                    min={7}
                    max={365}
                    className="twin-input"
                    value={state.simulationForm.horizonDays}
                    onChange={(e) =>
                      dispatch({
                        type: "SIM_UPDATE_FORM",
                        patch: { horizonDays: Math.max(7, Math.min(365, Number(e.target.value) || 30)) },
                      })
                    }
                  />
                </div>

                <div className="twin-field">
                  <label htmlFor={`${uid}-sim-hours`}>Weekly hours</label>
                  <input
                    id={`${uid}-sim-hours`}
                    type="number"
                    min={1}
                    max={80}
                    className="twin-input"
                    value={state.simulationForm.weeklyHours}
                    onChange={(e) =>
                      dispatch({
                        type: "SIM_UPDATE_FORM",
                        patch: { weeklyHours: Math.max(1, Math.min(80, Number(e.target.value) || 20)) },
                      })
                    }
                  />
                </div>
              </div>

              <div className="twin-actions">
                <button
                  type="submit"
                  className="twin-btn primary"
                  disabled={state.simulationPending || !state.simulationForm.question.trim()}
                >
                  {state.simulationPending ? "Simulating…" : "Run 3-Branch Simulation"}
                </button>
                <button
                  type="button"
                  className="twin-btn"
                  disabled={state.premortemPending || !state.simulationForm.question.trim()}
                  onClick={() => void handlePreMortemCheck()}
                >
                  {state.premortemPending ? "Scanning…" : "Pre-Mortem Shield"}
                </button>
              </div>
            </form>

            {formattedShield && <ShieldCard shield={formattedShield} />}

            {state.simulationResult && (
              <>
                {state.simulationResult.disclaimer && (
                  <p className="twin-disclaimer" role="note">
                    {state.simulationResult.offline_demo && <strong>[Offline Demo] </strong>}
                    {state.simulationResult.disclaimer}
                  </p>
                )}

                <div className="twin-branches" role="region" aria-label="Three-branch simulation outcomes">
                  {formattedBranches.map((branch) => (
                    <BranchCardView
                      key={branch.name}
                      branch={branch}
                      expanded={state.selectedBranch === branch.name}
                      onSelect={() => dispatch({ type: "SIM_SELECT_BRANCH", branch: branch.name })}
                    />
                  ))}
                </div>

                <div className="twin-synthesis" role="region" aria-label="Simulation synthesis">
                  <p>
                    <strong>Synthesis:</strong> {state.simulationResult.synthesis}
                  </p>
                  {state.simulationResult.week1_experiment && (
                    <p>
                      <strong>Week-1 Experiment:</strong> {state.simulationResult.week1_experiment}
                    </p>
                  )}
                  <p className="twin-subtitle">
                    Receipt {state.simulationResult.receipt_id} · Seed {state.simulationResult.seed}
                  </p>
                </div>
              </>
            )}
          </div>
        )}

        {state.activeTab === "capture" && (
          <div
            id={`${uid}-panel-capture`}
            role="tabpanel"
            aria-labelledby={`${uid}-tab-capture`}
            className="twin-form"
          >
            <p className={`twin-privacy-notice ${capturePreview.redactions > 0 ? "has-redactions" : ""}`} role="status">
              {capturePreview.redactions > 0
                ? `${capturePreview.redactions} sensitive pattern(s) (${capturePreview.redactedKinds.join(", ")}) will be redacted before capture.`
                : "Automatic client-side redaction strips API keys, tokens, PEM blocks, emails, phones, and local paths before capture."}
            </p>

            <form className="twin-form" onSubmit={handleCaptureSubmit}>
              <div className="twin-field">
                <label htmlFor={`${uid}-cap-title`}>Title (optional)</label>
                <input
                  id={`${uid}-cap-title`}
                  type="text"
                  maxLength={120}
                  className="twin-input"
                  value={state.captureDraft.title}
                  onChange={(e) =>
                    dispatch({ type: "CAPTURE_UPDATE_DRAFT", patch: { title: e.target.value } })
                  }
                  placeholder="Short note title"
                />
              </div>

              <div className="twin-field">
                <label htmlFor={`${uid}-cap-text`}>Quick Note</label>
                <textarea
                  id={`${uid}-cap-text`}
                  className="twin-textarea"
                  value={state.captureDraft.text}
                  onChange={(e) =>
                    dispatch({ type: "CAPTURE_UPDATE_DRAFT", patch: { text: e.target.value } })
                  }
                  placeholder="Capture an engineering insight, idea, or decision lesson…"
                  aria-label="Quick capture note text"
                />
              </div>

              <div className="twin-field">
                <label htmlFor={`${uid}-cap-tags`}>Tags (comma or space separated)</label>
                <input
                  id={`${uid}-cap-tags`}
                  type="text"
                  className="twin-input"
                  value={state.captureDraft.tagsInput}
                  onChange={(e) =>
                    dispatch({ type: "CAPTURE_UPDATE_DRAFT", patch: { tagsInput: e.target.value } })
                  }
                  placeholder="rag, architecture, evals"
                />
              </div>

              <div className="twin-actions">
                <button
                  type="submit"
                  className="twin-btn primary"
                  disabled={state.capturePending || !state.captureDraft.text.trim()}
                >
                  {state.capturePending ? "Capturing…" : "Capture Note"}
                </button>
              </div>
            </form>

            <section aria-label="Capture queue">
              {state.captureQueue.length === 0 ? (
                <p className="twin-empty">
                  Recent captures appear here. Without a live owner daemon, notes are saved to this session&rsquo;s
                  offline demo queue.
                </p>
              ) : (
                <ul className="twin-queue">
                  {state.captureQueue.map((item) => (
                    <li key={item.id} className="twin-queue-item">
                      <div className="twin-queue-top">
                        <strong>{item.title}</strong>
                        <span
                          className={`twin-pill ${
                            item.status === "synced"
                              ? "tone-ok"
                              : item.status === "offline_demo"
                                ? "tone-offline"
                                : item.status === "rejected"
                                  ? "tone-danger"
                                  : "tone-info"
                          }`}
                        >
                          {item.status === "synced"
                            ? "synced"
                            : item.status === "offline_demo"
                              ? "offline demo"
                              : item.status}
                        </span>
                      </div>
                      <p className="twin-msg-content">{item.text}</p>
                      <div className="twin-badges">
                        {item.tags.map((t) => (
                          <span key={t} className="twin-pill">
                            #{t}
                          </span>
                        ))}
                        {item.redactionCount > 0 && (
                          <span className="twin-pill tone-warn">
                            {item.redactionCount} redacted
                          </span>
                        )}
                      </div>
                      {item.path && <span className="twin-queue-path">{item.path}</span>}
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>
        )}
      </div>
    </section>
  );

  return (
    <div className="twin-root">
      {variant === "drawer" && showLauncher && !isOpen && (
        <button
          ref={launcherRef}
          type="button"
          className="twin-launcher"
          onClick={() => setOpen(true)}
          aria-label="Open Digital Twin and Jarvis panel"
          aria-haspopup="dialog"
        >
          <span className="twin-launcher-dot" aria-hidden="true" />
          <span>Twin &amp; Jarvis</span>
        </button>
      )}
      {variant === "drawer" ? (
        isOpen ? (
          <div
            className="twin-backdrop"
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

function ShieldCard({ shield }: { shield: FormattedShieldSummary }) {
  return (
    <section className="twin-shield-card" aria-label="Pre-Mortem Mistake Shield">
      <div className="twin-shield-head">
        <h3>Pre-Mortem Mistake Shield</h3>
        <div className="twin-badges">
          {shield.offlineDemo && <span className="twin-pill tone-offline">offline demo</span>}
          <span className={`twin-pill tone-${shield.badgeTone}`}>{shield.badgeLabel}</span>
        </div>
      </div>

      {shield.warnings.length === 0 ? (
        <p className="twin-subtitle">
          No repeat-mistake triggers flagged across {shield.checkedEntries} checked rule(s).
        </p>
      ) : (
        <ul className="twin-warning-list">
          {shield.warnings.map((w) => (
            <li key={`${w.decisionId}-${w.title}`} className={`twin-warning-item sev-${w.severity}`}>
              <div className="twin-warning-top">
                <strong>
                  [{w.decisionId}] {w.title}
                </strong>
                <span className={`twin-pill tone-${w.badgeTone}`}>
                  {w.severityLabel} · {w.scorePct}
                </span>
              </div>
              {w.rootCause && <span>Root cause: {w.rootCause}</span>}
              {w.ruleForNextTime && <span className="twin-warning-rule">Rule: {w.ruleForNextTime}</span>}
              <span className="twin-subtitle">{w.mandatoryCheck}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function BranchCardView({
  branch,
  expanded,
  onSelect,
}: {
  branch: FormattedBranchCard;
  expanded: boolean;
  onSelect: () => void;
}) {
  return (
    <button
      type="button"
      className={`twin-branch-card tone-${branch.tone}`}
      aria-expanded={expanded}
      onClick={onSelect}
    >
      <div className="twin-branch-head">
        <strong>{branch.label}</strong>
        <span className="twin-branch-prob">{branch.probabilityPct}</span>
      </div>
      <div className="twin-branch-meta">
        <span>{branch.agentLabel}</span>
        <span>·</span>
        <span>{branch.effortLabel}</span>
        <span className={`twin-pill tone-${branch.burnoutTone}`}>{branch.burnoutLabel}</span>
        <span className="twin-pill">{branch.reversibilityLabel}</span>
      </div>
      <p className="twin-branch-summary">{branch.summary}</p>
      {expanded && (
        <div className="twin-branch-details">
          {branch.assumptions.length > 0 && (
            <div>
              <strong>Assumptions</strong>
              <ul>
                {branch.assumptions.map((a) => (
                  <li key={a}>{a}</li>
                ))}
              </ul>
            </div>
          )}
          {branch.risks.length > 0 && (
            <div>
              <strong>Risks</strong>
              <ul>
                {branch.risks.map((r) => (
                  <li key={r}>{r}</li>
                ))}
              </ul>
            </div>
          )}
          {branch.guardrails.length > 0 && (
            <div>
              <strong>Guardrails</strong>
              <ul>
                {branch.guardrails.map((g) => (
                  <li key={g}>{g}</li>
                ))}
              </ul>
            </div>
          )}
          {branch.milestones.length > 0 && (
            <div>
              <strong>Milestones</strong>
              <ul>
                {branch.milestones.map((m) => (
                  <li key={`${m.step}-${m.week}`}>
                    Week {m.week} ({m.target_date}): {m.deliverable} — {m.success_metric}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </button>
  );
}
