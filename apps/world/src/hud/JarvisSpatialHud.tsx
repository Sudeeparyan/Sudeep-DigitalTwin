/**
 * Jarvis Spatial Voice HUD (SDT-JRV-005; doc 02 §5, RES-008, AGENTS.md R13/R15/R16/R22).
 *
 * Accessible controlled drawer (`variant="drawer"`) and embedded view (`variant="embedded"`)
 * providing:
 *   - Push-to-Talk voice button (>= 48px touch target) + text fallback input
 *   - Live captions banner (`aria-live="polite"`) & caption log
 *   - 5-viseme VRM 1.0 lip-sync meter (`aa`, `ee`, `ih`, `oh`, `ou`)
 *   - Audio-Description Mode (`F-15`) switch + on-demand zone narration
 *   - Explicit `Public Synthetic Voice (Owner Clone Locked)` badge in visitor mode (`Q14`)
 */

import {
  useEffect,
  useId,
  useMemo,
  useReducer,
  useRef,
  type FormEvent,
  type KeyboardEvent,
} from "react";
import {
  createInitialVoiceState,
  createJarvisVoiceClient,
  PUBLIC_RATE_LIMIT_PER_MIN,
  VISEME_NAMES,
  voiceHudReducer,
  type ConnectionState,
  type JarvisVoiceClient,
  type PttState,
  type VisemeWeights,
  type VoiceCallerScope,
} from "./voice/model";
import "./jarvis-spatial-hud.css";

export interface JarvisSpatialHudProps {
  open?: boolean;
  defaultOpen?: boolean;
  onOpenChange?: (open: boolean) => void;
  variant?: "drawer" | "embedded";
  showLauncher?: boolean;
  callerScope?: VoiceCallerScope;
  ownerAuthenticated?: boolean;
  ownerCloneOptIn?: boolean;
  activeZone?: string;
  initialAudioDescription?: boolean;
  wsUrl?: string;
  ownerToken?: string;
  client?: JarvisVoiceClient;
  onVisemeWeightsChange?: (weights: VisemeWeights) => void;
}

const PTT_LABELS: Readonly<Record<PttState, string>> = {
  idle: "Hold to Talk",
  listening: "Listening... Release to Send",
  processing: "Processing Speech...",
  speaking: "Jarvis Speaking",
  rate_limited: "Rate Limit Active",
  error: "Retry Push-to-Talk",
};

const CONNECTION_LABELS: Readonly<Record<ConnectionState, string>> = {
  disconnected: "Standby",
  connecting: "Connecting",
  connected: "Live WebSocket",
  offline_fallback: "Local Offline Fallback",
};

export function JarvisSpatialHud({
  open: controlledOpen,
  defaultOpen = false,
  onOpenChange,
  variant = "drawer",
  showLauncher = true,
  callerScope = "visitor",
  ownerAuthenticated = false,
  ownerCloneOptIn = false,
  activeZone = "command-nexus",
  initialAudioDescription = false,
  wsUrl,
  ownerToken,
  client: providedClient,
  onVisemeWeightsChange,
}: JarvisSpatialHudProps) {
  const uid = useId();
  const titleId = `${uid}-title`;
  const inputId = `${uid}-text-input`;
  const captionsId = `${uid}-captions`;

  const [state, dispatch] = useReducer(
    voiceHudReducer,
    {
      open: controlledOpen ?? defaultOpen,
      callerScope,
      ownerAuthenticated,
      ownerCloneOptIn,
      activeZone,
      audioDescriptionEnabled: initialAudioDescription,
    },
    createInitialVoiceState,
  );

  const isOpen = variant === "embedded" ? true : (controlledOpen ?? state.open);
  const effectiveIsPublic = callerScope !== "owner" || !ownerAuthenticated;

  const client = useMemo(
    () =>
      providedClient ??
      createJarvisVoiceClient({
        wsUrl,
        callerScope,
        ownerAuthenticated,
        ownerCloneOptIn,
        ownerToken,
      }),
    [providedClient, wsUrl, callerScope, ownerAuthenticated, ownerCloneOptIn, ownerToken],
  );

  // Sync controlled props into reducer state
  useEffect(() => {
    dispatch({
      type: "SET_CALLER_SCOPE",
      callerScope,
      ownerAuthenticated,
      ownerCloneOptIn,
    });
  }, [callerScope, ownerAuthenticated, ownerCloneOptIn]);

  useEffect(() => {
    dispatch({ type: "SET_ACTIVE_ZONE", zone: activeZone });
  }, [activeZone]);

  // Connect WebSocket client while drawer/embedded panel is open when a live backend URL or client is configured.
  // In static visitor deploys (Q8 Option A, no VITE_JARVIS_WS_URL), stay cleanly in local offline fallback with zero network errors.
  const hasLiveBackend = Boolean(
    providedClient ||
      wsUrl ||
      (typeof import.meta !== "undefined" && import.meta.env?.VITE_JARVIS_WS_URL),
  );
  useEffect(() => {
    if (!isOpen) return;
    if (!hasLiveBackend) {
      dispatch({ type: "SET_CONNECTION_STATE", connectionState: "offline_fallback" });
      return;
    }
    client.connect(
      (frame) => dispatch({ type: "RECEIVE_WS_FRAME", frame }),
      (connectionState) => dispatch({ type: "SET_CONNECTION_STATE", connectionState }),
    );
    return () => {
      client.disconnect();
    };
  }, [client, isOpen, hasLiveBackend]);

  // 60 Hz viseme playback clock while timeline is active
  const lastFrameRef = useRef<number | null>(null);
  useEffect(() => {
    if (!isOpen || state.visemeTimeline.length === 0 || state.pttState !== "speaking") {
      lastFrameRef.current = null;
      return;
    }
    let rafId = 0;
    const tick = (now: number) => {
      const prev = lastFrameRef.current ?? now;
      lastFrameRef.current = now;
      const dtMs = Math.max(4, Math.min(now - prev, 100));
      dispatch({ type: "STEP_VISEME_CLOCK", dtMs });
      rafId = requestAnimationFrame(tick);
    };
    rafId = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(rafId);
  }, [isOpen, state.visemeTimeline.length, state.pttState]);

  // Forward VRM lip-sync weights upstream whenever they change
  useEffect(() => {
    onVisemeWeightsChange?.(state.currentVisemes);
  }, [onVisemeWeightsChange, state.currentVisemes]);

  const setOpen = (next: boolean) => {
    dispatch({ type: "SET_OPEN", open: next });
    onOpenChange?.(next);
  };

  const handlePanelKeyDown = (ev: KeyboardEvent<HTMLElement>) => {
    if (ev.key === "Escape" && variant === "drawer") {
      ev.stopPropagation();
      setOpen(false);
    }
  };

  const handlePttStart = () => {
    if (state.pttState === "rate_limited") return;
    dispatch({ type: "PTT_START" });
    client.sendPttStart({
      zone: state.activeZone,
      audioDescription: state.audioDescriptionEnabled,
      voiceProfile: state.voicePolicy.effectiveProfile,
    });
  };

  const handlePttEnd = () => {
    if (state.pttState !== "listening") return;
    dispatch({ type: "PTT_RELEASE" });
    client.sendPttEnd({
      zone: state.activeZone,
      audioDescription: state.audioDescriptionEnabled,
      voiceProfile: state.voicePolicy.effectiveProfile,
      transcriptHint: `Summarize ${state.activeZone} status`,
    });
  };

  const handlePttToggleClick = () => {
    if (state.pttState === "listening") {
      handlePttEnd();
    } else if (state.pttState !== "rate_limited") {
      handlePttStart();
    }
  };

  const handleTextSubmit = (ev: FormEvent<HTMLFormElement>) => {
    ev.preventDefault();
    const prompt = state.inputDraft.trim();
    if (!prompt || state.pttState === "rate_limited") return;
    dispatch({ type: "SUBMIT_TEXT", text: prompt });
    client.sendUtterance(prompt, {
      zone: state.activeZone,
      audioDescription: state.audioDescriptionEnabled,
      voiceProfile: state.voicePolicy.effectiveProfile,
    });
  };

  const handleDescribeScene = () => {
    if (state.pttState === "rate_limited") return;
    client.sendAudioDescription(state.activeZone);
  };

  const handleToggleAudioDescription = () => {
    const nextEnabled = !state.audioDescriptionEnabled;
    dispatch({ type: "TOGGLE_AUDIO_DESCRIPTION" });
    if (nextEnabled) {
      client.sendAudioDescription(state.activeZone);
    }
  };

  const panelBody = (
    <section
      className={`jsh-panel ${variant === "embedded" ? "jsh-panel-embedded" : "jsh-panel-drawer"}`}
      role={variant === "drawer" ? "dialog" : "region"}
      aria-modal={variant === "drawer" ? true : undefined}
      aria-labelledby={titleId}
      onKeyDown={handlePanelKeyDown}
    >
      <header className="jsh-header">
        <div className="jsh-title-group">
          <h2 id={titleId} className="jsh-title">
            Jarvis Spatial Voice
          </h2>
          <div className="jsh-badges">
            <span
              className={`jsh-badge ${effectiveIsPublic ? "jsh-badge-locked" : "jsh-badge-owner"}`}
              data-testid="voice-policy-badge"
            >
              {state.voicePolicy.badge}
            </span>
            <span className="jsh-badge jsh-badge-conn" data-testid="voice-conn-badge">
              {CONNECTION_LABELS[state.connectionState]}
            </span>
          </div>
        </div>

        {variant === "drawer" && (
          <button
            type="button"
            className="jsh-close"
            onClick={() => setOpen(false)}
            aria-label="Close"
          >
            Close
          </button>
        )}
      </header>

      {state.errorMessage && (
        <div className="jsh-alert" role="alert" data-testid="voice-alert">
          {state.errorMessage}
        </div>
      )}

      {/* Live Captions Banner (WCAG polite live region) */}
      <div
        id={captionsId}
        className="jsh-captions-banner"
        role="status"
        aria-live="polite"
        aria-atomic="true"
        data-testid="live-captions"
      >
        <span className="jsh-section-label">Live Captions</span>
        <p className="jsh-live-text">{state.liveCaption}</p>
      </div>

      {/* 5-Viseme Lip-Sync Meter (VRM 1.0 aa / ee / ih / oh / ou) */}
      <div className="jsh-viseme-card" data-testid="viseme-meter">
        <div className="jsh-viseme-header">
          <span className="jsh-section-label">VRM 1.0 Lip-Sync Visemes</span>
          <span className="jsh-quota-label">
            {effectiveIsPublic
              ? `Public quota: ${state.rateLimitRemaining}/${PUBLIC_RATE_LIMIT_PER_MIN} per min`
              : "Owner loopback active"}
          </span>
        </div>
        <div className="jsh-viseme-grid">
          {VISEME_NAMES.map((name) => {
            const weight = state.currentVisemes[name];
            const barHeight = Math.max(4, Math.round(weight * 48));
            const barY = 52 - barHeight;
            return (
              <div className="jsh-viseme-col" key={name} data-viseme={name}>
                <svg
                  className="jsh-viseme-svg"
                  viewBox="0 0 28 54"
                  width="28"
                  height="54"
                  role="img"
                  aria-label={`Viseme ${name.toUpperCase()} level ${Math.round(weight * 100)} percent`}
                >
                  <rect x="4" y="2" width="20" height="50" rx="5" className="jsh-viseme-track" />
                  <rect x="4" y={barY} width="20" height={barHeight} rx="5" className="jsh-viseme-fill" />
                </svg>
                <span className="jsh-viseme-name">{name.toUpperCase()}</span>
                <span className="jsh-viseme-val">{weight.toFixed(2)}</span>
              </div>
            );
          })}
        </div>
      </div>

      {/* Push-to-Talk & Audio-Description Controls */}
      <div className="jsh-controls">
        <button
          type="button"
          className={`jsh-ptt-btn jsh-ptt-${state.pttState}`}
          data-testid="ptt-button"
          aria-pressed={state.pttState === "listening"}
          disabled={state.pttState === "rate_limited"}
          onPointerDown={handlePttStart}
          onPointerUp={handlePttEnd}
          onPointerCancel={handlePttEnd}
          onClick={handlePttToggleClick}
        >
          {PTT_LABELS[state.pttState]}
        </button>

        <div className="jsh-ad-row">
          <button
            type="button"
            role="switch"
            aria-checked={state.audioDescriptionEnabled}
            className={`jsh-toggle ${state.audioDescriptionEnabled ? "jsh-toggle-on" : ""}`}
            data-testid="audio-description-toggle"
            onClick={handleToggleAudioDescription}
          >
            Audio-Description (F-15): {state.audioDescriptionEnabled ? "On" : "Off"}
          </button>

          <button
            type="button"
            className="jsh-btn"
            data-testid="describe-scene-btn"
            disabled={state.pttState === "rate_limited"}
            onClick={handleDescribeScene}
          >
            Describe Scene
          </button>
        </div>
      </div>

      {/* Text Fallback Form */}
      <form className="jsh-form" onSubmit={handleTextSubmit}>
        <label htmlFor={inputId} className="jsh-section-label">
          Text Fallback Input
        </label>
        <div className="jsh-input-row">
          <input
            id={inputId}
            type="text"
            className="jsh-input"
            value={state.inputDraft}
            onChange={(ev) => dispatch({ type: "SET_INPUT_DRAFT", text: ev.target.value })}
            placeholder="Ask Jarvis-Prime about this zone..."
            disabled={state.pttState === "rate_limited"}
            maxLength={300}
          />
          <button
            type="submit"
            className="jsh-send-btn"
            disabled={state.pttState === "rate_limited" || state.inputDraft.trim().length === 0}
          >
            Send
          </button>
        </div>
      </form>

      {/* Recent Captions Log */}
      {state.captions.length > 0 && (
        <div className="jsh-log-wrap">
          <div className="jsh-viseme-header">
            <span className="jsh-section-label">Transcript History</span>
            <button
              type="button"
              className="jsh-btn"
              onClick={() => dispatch({ type: "CLEAR_CAPTIONS" })}
            >
              Clear
            </button>
          </div>
          <ol className="jsh-log">
            {state.captions.slice(-5).map((entry) => (
              <li key={entry.id} className="jsh-log-item">
                <strong className="jsh-log-speaker">{entry.speaker}:</strong>{" "}
                <span>{entry.text}</span>
              </li>
            ))}
          </ol>
        </div>
      )}
    </section>
  );

  return (
    <div className="jsh-root">
      {variant === "drawer" && showLauncher && !isOpen && (
        <button
          type="button"
          className="jsh-launcher"
          data-testid="voice-launcher"
          onClick={() => setOpen(true)}
        >
          <span className="jsh-launcher-dot" aria-hidden="true" />
          <span>Jarvis Voice</span>
        </button>
      )}

      {isOpen &&
        (variant === "drawer" ? (
          <div
            className="jsh-backdrop"
            onClick={(ev) => {
              if (ev.target === ev.currentTarget) setOpen(false);
            }}
          >
            {panelBody}
          </div>
        ) : (
          panelBody
        ))}
    </div>
  );
}
