/**
 * Capacitor 7 Native Bridge for Sudeep's Digital World (SDT-MOB-003).
 *
 * Pure TypeScript / ESM module with graceful Web fallbacks:
 * - Haptics (jump, lane switch, airlock seal/unlock)
 * - Immersive StatusBar & Safe-Area chrome
 * - Fail-closed Native Passkey / WebAuthn bridge (Associated Domains + Android Credential Manager)
 * - Lock-screen-redacted Morning Briefing Local Notifications (NEVER exposes private vault text)
 *
 * Security invariants (AGENTS.md R16/R21/R22):
 * - Passkey authentication is strictly fail-closed on missing challenge, invalid RP ID, or error.
 * - Lock-screen notifications always redact private/vault content and show a generic teaser only.
 */

export type HapticStyle = "light" | "medium" | "heavy" | "success" | "warning";

export interface VaultPasskeyChallenge {
  readonly challengeId: string;
  readonly challenge: string;
  readonly rpId: string;
  readonly allowCredentialIds?: readonly string[];
  readonly timeoutMs?: number;
}

export interface VaultPasskeyResult {
  readonly ok: boolean;
  readonly transport: "capacitor-passkeys" | "webauthn" | "none";
  readonly credentialId?: string;
  readonly authenticatorData?: string;
  readonly clientDataJSON?: string;
  readonly signature?: string;
  readonly errorCode?:
    | "INVALID_CHALLENGE"
    | "INVALID_RP_ID"
    | "UNSUPPORTED"
    | "USER_CANCELLED"
    | "FAILED";
}

export interface RedactedBriefingNotification {
  readonly id: number;
  readonly title: string;
  readonly body: string;
  readonly lockScreenVisibility: "private";
  readonly schedule: {
    readonly hour: number;
    readonly minute: number;
    readonly repeats: true;
  };
  readonly redacted: true;
}

interface CapacitorPluginsLike {
  readonly Haptics?: {
    impact?: (opts: { style: "LIGHT" | "MEDIUM" | "HEAVY" }) => Promise<void>;
    notification?: (opts: { type: "SUCCESS" | "WARNING" | "ERROR" }) => Promise<void>;
  };
  readonly StatusBar?: {
    setOverlaysWebView?: (opts: { overlay: boolean }) => Promise<void>;
    setStyle?: (opts: { style: "DARK" | "LIGHT" }) => Promise<void>;
    setBackgroundColor?: (opts: { color: string }) => Promise<void>;
  };
  readonly LocalNotifications?: {
    requestPermissions?: () => Promise<{ display: string }>;
    schedule?: (opts: { notifications: readonly Record<string, unknown>[] }) => Promise<void>;
  };
  readonly Passkeys?: {
    authenticate?: (opts: {
      challenge: string;
      rpId: string;
      allowCredentials?: readonly string[];
      userVerification: "required";
    }) => Promise<{
      id: string;
      authenticatorData: string;
      clientDataJSON: string;
      signature: string;
    }>;
  };
}

interface GlobalWithCapacitor {
  readonly Capacitor?: {
    readonly isNativePlatform?: () => boolean;
    readonly Plugins?: CapacitorPluginsLike;
  };
  readonly navigator?: {
    readonly vibrate?: (pattern: number | number[]) => boolean;
    readonly credentials?: {
      readonly get?: (options: Record<string, unknown>) => Promise<{
        id?: string;
        response?: {
          authenticatorData?: ArrayBuffer | string;
          clientDataJSON?: ArrayBuffer | string;
          signature?: ArrayBuffer | string;
        };
      } | null>;
    };
  };
  readonly document?: {
    readonly documentElement?: {
      readonly style?: {
        setProperty?: (name: string, value: string) => void;
      };
    };
  };
}

const ALLOWED_RP_IDS = new Set(["sudeeparyan.github.io", "localhost", "127.0.0.1"]);

const HAPTIC_VIBRATE_MS: Record<HapticStyle, number | number[]> = {
  light: 12,
  medium: 24,
  heavy: 40,
  success: [14, 30, 18],
  warning: [28, 35, 28],
};

function getGlobalHost(host?: GlobalWithCapacitor): GlobalWithCapacitor {
  return host ?? (globalThis as unknown as GlobalWithCapacitor);
}

function getPlugins(host?: GlobalWithCapacitor): CapacitorPluginsLike | undefined {
  return getGlobalHost(host).Capacitor?.Plugins;
}

export function isNativeCapacitorShell(host?: GlobalWithCapacitor): boolean {
  try {
    return Boolean(getGlobalHost(host).Capacitor?.isNativePlatform?.());
  } catch {
    return false;
  }
}

/**
 * Triggers tactile feedback for jump, lane switch, and vault airlock transitions.
 * Gracefully degrades to `navigator.vibrate` on web and never throws.
 */
export async function triggerHaptic(
  style: HapticStyle,
  host?: GlobalWithCapacitor,
): Promise<{ triggered: boolean; transport: "capacitor" | "vibrate" | "noop" }> {
  const plugins = getPlugins(host);
  try {
    if (plugins?.Haptics) {
      if (style === "success" || style === "warning") {
        await plugins.Haptics.notification?.({
          type: style === "success" ? "SUCCESS" : "WARNING",
        });
      } else {
        const mapped = style === "light" ? "LIGHT" : style === "medium" ? "MEDIUM" : "HEAVY";
        await plugins.Haptics.impact?.({ style: mapped });
      }
      return { triggered: true, transport: "capacitor" };
    }
    const vibrate = getGlobalHost(host).navigator?.vibrate;
    if (typeof vibrate === "function") {
      vibrate(HAPTIC_VIBRATE_MS[style]);
      return { triggered: true, transport: "vibrate" };
    }
  } catch {
    // Non-fatal: haptics must never interrupt movement or gameplay.
  }
  return { triggered: false, transport: "noop" };
}

/**
 * Configures dark immersive status bar chrome and ensures CSS safe-area fallback variables exist.
 */
export async function configureImmersiveChrome(
  host?: GlobalWithCapacitor,
): Promise<{ configured: boolean; native: boolean }> {
  const g = getGlobalHost(host);
  const plugins = getPlugins(host);
  let nativeApplied = false;

  try {
    if (plugins?.StatusBar) {
      await plugins.StatusBar.setOverlaysWebView?.({ overlay: true });
      await plugins.StatusBar.setStyle?.({ style: "DARK" });
      await plugins.StatusBar.setBackgroundColor?.({ color: "#080d1a" });
      nativeApplied = true;
    }
  } catch {
    nativeApplied = false;
  }

  try {
    const style = g.document?.documentElement?.style;
    style?.setProperty?.("--sdt-mobile-chrome", "#080d1a");
    style?.setProperty?.("--sdt-mobile-native", nativeApplied ? "1" : "0");
  } catch {
    // Ignore when running outside DOM.
  }

  return { configured: true, native: nativeApplied };
}

function encodeBase64Url(input: ArrayBuffer | string | undefined): string {
  if (!input) return "";
  if (typeof input === "string") return input;
  const bytes = new Uint8Array(input);
  let binary = "";
  for (let i = 0; i < bytes.length; i++) {
    binary += String.fromCharCode(bytes[i]);
  }
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
}

function decodeBase64Url(str: string): Uint8Array {
  const padded = str.replace(/-/g, "+").replace(/_/g, "/") + "=".repeat((4 - (str.length % 4)) % 4);
  const bin = atob(padded);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) {
    out[i] = bin.charCodeAt(i);
  }
  return out;
}

/**
 * Fail-closed Native Passkey / WebAuthn assertion bridge for Zone 6 Privacy Vaults.
 * Validates challenge & RP ID allowlist before calling native Credential Manager / ASAuthorization
 * or browser WebAuthn API. Returns `{ ok: false }` on any error, cancellation, or unsupported runtime.
 */
export async function authenticateVaultPasskey(
  challenge: VaultPasskeyChallenge,
  host?: GlobalWithCapacitor,
): Promise<VaultPasskeyResult> {
  if (!challenge || !challenge.challengeId?.trim() || !challenge.challenge?.trim()) {
    return { ok: false, transport: "none", errorCode: "INVALID_CHALLENGE" };
  }
  if (!challenge.rpId || !ALLOWED_RP_IDS.has(challenge.rpId)) {
    return { ok: false, transport: "none", errorCode: "INVALID_RP_ID" };
  }

  const plugins = getPlugins(host);
  if (plugins?.Passkeys?.authenticate) {
    try {
      const assertion = await plugins.Passkeys.authenticate({
        challenge: challenge.challenge,
        rpId: challenge.rpId,
        allowCredentials: challenge.allowCredentialIds,
        userVerification: "required",
      });
      if (!assertion?.id || !assertion.signature) {
        return { ok: false, transport: "capacitor-passkeys", errorCode: "FAILED" };
      }
      return {
        ok: true,
        transport: "capacitor-passkeys",
        credentialId: assertion.id,
        authenticatorData: assertion.authenticatorData,
        clientDataJSON: assertion.clientDataJSON,
        signature: assertion.signature,
      };
    } catch (err) {
      const name = err instanceof Error ? err.name : "";
      return {
        ok: false,
        transport: "capacitor-passkeys",
        errorCode: name === "AbortError" || name === "NotAllowedError" ? "USER_CANCELLED" : "FAILED",
      };
    }
  }

  const credGet = getGlobalHost(host).navigator?.credentials?.get;
  if (typeof credGet !== "function") {
    return { ok: false, transport: "none", errorCode: "UNSUPPORTED" };
  }

  try {
    const publicKey: Record<string, unknown> = {
      challenge: decodeBase64Url(challenge.challenge),
      rpId: challenge.rpId,
      timeout: challenge.timeoutMs ?? 60_000,
      userVerification: "required",
    };
    if (challenge.allowCredentialIds?.length) {
      publicKey.allowCredentials = challenge.allowCredentialIds.map((id) => ({
        type: "public-key",
        id: decodeBase64Url(id),
      }));
    }
    const assertion = await credGet({ publicKey });
    if (!assertion?.id || !assertion.response?.signature) {
      return { ok: false, transport: "webauthn", errorCode: "FAILED" };
    }
    return {
      ok: true,
      transport: "webauthn",
      credentialId: assertion.id,
      authenticatorData: encodeBase64Url(assertion.response.authenticatorData),
      clientDataJSON: encodeBase64Url(assertion.response.clientDataJSON),
      signature: encodeBase64Url(assertion.response.signature),
    };
  } catch (err) {
    const name = err instanceof Error ? err.name : "";
    return {
      ok: false,
      transport: "webauthn",
      errorCode: name === "AbortError" || name === "NotAllowedError" ? "USER_CANCELLED" : "FAILED",
    };
  }
}

/**
 * Builds a strictly lock-screen-safe Morning Briefing notification payload.
 * Intentionally ignores/drops any raw private diary, vault, or personal note summary so sensitive
 * text can NEVER appear on a locked phone screen (AGENTS.md R16).
 */
export function buildRedactedBriefingPayload(
  hour: number,
  minute: number,
  _untrustedPrivateSummary?: string,
): RedactedBriefingNotification {
  const safeHour = Math.max(0, Math.min(23, Math.floor(Number.isFinite(hour) ? hour : 8)));
  const safeMinute = Math.max(0, Math.min(59, Math.floor(Number.isFinite(minute) ? minute : 0)));
  return {
    id: 1001,
    title: "Sudeep's Digital World",
    body: "Your daily Command Nexus briefing is ready. Open and authenticate to view.",
    lockScreenVisibility: "private",
    schedule: {
      hour: safeHour,
      minute: safeMinute,
      repeats: true,
    },
    redacted: true,
  };
}

/**
 * Schedules the daily Morning Briefing notification using Capacitor LocalNotifications.
 * Always passes through `buildRedactedBriefingPayload` so raw private text is never scheduled.
 */
export async function scheduleBriefingNotification(
  hour: number,
  minute: number,
  untrustedPrivateSummary?: string,
  host?: GlobalWithCapacitor,
): Promise<{ scheduled: boolean; payload: RedactedBriefingNotification }> {
  const payload = buildRedactedBriefingPayload(hour, minute, untrustedPrivateSummary);
  const plugins = getPlugins(host);
  if (!plugins?.LocalNotifications?.schedule) {
    return { scheduled: false, payload };
  }
  try {
    const perms = await plugins.LocalNotifications.requestPermissions?.();
    if (perms && perms.display !== "granted") {
      return { scheduled: false, payload };
    }
    await plugins.LocalNotifications.schedule({
      notifications: [
        {
          id: payload.id,
          title: payload.title,
          body: payload.body,
          schedule: {
            on: { hour: payload.schedule.hour, minute: payload.schedule.minute },
            repeats: true,
          },
          extra: { redacted: true, route: "/#nexus-briefing" },
        },
      ],
    });
    return { scheduled: true, payload };
  } catch {
    return { scheduled: false, payload };
  }
}
