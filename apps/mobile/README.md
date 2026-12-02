# `@sdt/mobile` — Capacitor 7 iOS & Android Shell (`SDT-MOB-003`)

Native mobile wrapper for **Sudeep's Digital World**, packaging the privacy-scanned static build from `apps/world/dist` into an offline-capable Android/iOS WebView with native haptics, immersive status bar chrome, associated-domain Passkey/WebAuthn vault unlock, and lock-screen-redacted morning briefing notifications.

## Security & Privacy Guarantees (`AGENTS.md` R16 / R21 / R22)

- **`android:allowBackup="false"` & `fullBackupContent="false"`**: Android cloud backup never copies local WebView storage.
- **Service Worker (`public/sw.js`)**: Precaches only public static assets (`index.html`, `models/sudeep.vrm`, manifests); hard-bypasses `/v1/jarvis/privacy/*`, `/v1/jarvis/vault/*`, `/v1/auth/*`, and any authenticated or `Cache-Control: no-store` response.
- **Fail-Closed Passkeys (`src/nativeBridge.ts`)**: Rejects empty challenges, non-allowlisted RP IDs, cancellations, and unsupported runtimes with `{ ok: false }`.
- **Lock-Screen Redaction**: `buildRedactedBriefingPayload()` drops untrusted private text and emits a generic public teaser only.

## Local Build & Verification

```bash
# 1. Build & privacy-scan the web world bundle
npm run -w @sdt/world build
npm run privacy:scan

# 2. Run unit, manifest, Service Worker & live 390x844 WebView vault unlock E2E tests
npm run -w @sdt/mobile test:e2e

# 3. Provision Capacitor 7 plugins and sync Android (requires JDK 21 + Android SDK)
cd apps/mobile
npm run cap:install
npx cap sync android
cd android && ./gradlew assembleDebug
```

## Associated Domains Setup (Owner Release Step)

1. Replace the placeholder SHA-256 signing fingerprint in `public/.well-known/assetlinks.json` with your Android release keystore fingerprint.
2. Replace `TEAMID` in `public/.well-known/apple-app-site-association` with your Apple Developer Team ID.
3. Serve both files over HTTPS at `https://sudeeparyan.github.io/.well-known/`.

## CI Workflow

Automated Android Debug APK assembly runs via [`.github/workflows/mobile-android.yml`](../../.github/workflows/mobile-android.yml) on `workflow_dispatch` and mobile-scoped pull requests.
