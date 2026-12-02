# Result — `SDT-MOB-003`: Capacitor 7 Mobile App Wrapper & Android CI

- **Task ID:** `SDT-MOB-003`
- **Branch:** `task/SDT-MOB-003-r2`
- **Deliverables:**
  - `apps/mobile/package.json` (`@sdt/mobile` workspace registration + `package-lock.json` sync)
  - `apps/mobile/capacitor.config.ts`
  - `apps/mobile/src/nativeBridge.ts`
  - `apps/mobile/public/sw.js`
  - `apps/mobile/public/.well-known/assetlinks.json`
  - `apps/mobile/public/.well-known/apple-app-site-association`
  - `apps/mobile/android/` (`settings.gradle`, `build.gradle`, `variables.gradle`, `gradle.properties`, `app/build.gradle`, `AndroidManifest.xml`, `MainActivity.java`, `network_security_config.xml`, `strings.xml`)
  - `apps/mobile/tests/mobile-shell.test.mjs`
  - `apps/mobile/README.md`
  - `.github/workflows/mobile-android.yml`
  - `docs/results/SDT-MOB-003.md`

## Summary

Built the complete Capacitor 7 iOS/Android mobile wrapper (`@sdt/mobile`) targeting the privacy-scanned `apps/world/dist` bundle, including:
- **Native Runtime Bridge (`apps/mobile/src/nativeBridge.ts`)**: Haptics (`light`/`medium`/`heavy`/`success`/`warning`), dark immersive `StatusBar` + safe-area CSS hooks, fail-closed Passkey/WebAuthn assertion bridge (`authenticateVaultPasskey`), and lock-screen-redacted Morning Briefing notification builder (`buildRedactedBriefingPayload` drops untrusted private text).
- **Offline Service Worker (`apps/mobile/public/sw.js`)**: Precaches public static shell/3D/audio assets while hard-bypassing `/v1/jarvis/privacy/*`, `/v1/jarvis/vault/*`, `/v1/auth/*`, `Authorization`/`x-vault-session` headers, and `Cache-Control: no-store` responses.
- **Associated Domains & Android Security (`apps/mobile/android/`, `.well-known/`)**: `android:allowBackup="false"`, `USE_BIOMETRIC`, `androidx.credentials` Credential Manager dependencies, loopback-only cleartext network security config, and standards-compliant `assetlinks.json` + `apple-app-site-association`.
- **Android Debug APK CI (`.github/workflows/mobile-android.yml`)**: Node 22 + JDK 21 + Android SDK workflow running `privacy:scan`, Capacitor 7 Android sync, `./gradlew assembleDebug`, and APK artifact upload.

## Verification Commands & Exact Outputs

### 1. Mobile Shell, Service Worker, Native Bridge & Live 390x844 WebView Vault E2E
```text
$ $env:SDT_MOBILE_E2E = "1"; node --test apps/mobile/tests/mobile-shell.test.mjs
✔ Capacitor 7 config targets apps/world/dist with strict passkey and privacy defaults (0.9025ms)
✔ Android Manifest, Gradle files, and network_security_config enforce security boundaries (0.8569ms)
✔ Associated Domains manifests (assetlinks.json + apple-app-site-association) are valid JSON (0.4083ms)
✔ Service Worker precaches public shell and strictly refuses to cache privacy/vault/no-store routes (26.7217ms)
✔ nativeBridge handles haptics, safe-area chrome, fail-closed passkeys, and lock-screen redaction (1.974ms)
✔ Mobile WebView (390x844) boots built world, keeps visitor airlock sealed, and unlocks/reseals on mocked owner WebAuthn (5190.8846ms)
ℹ tests 6
ℹ suites 0
ℹ pass 6
ℹ fail 0
ℹ duration_ms 5378.8108
```

### 2. Android CI Workflow YAML Validation
```text
$ uv run python -c "import yaml, pathlib; d = yaml.safe_load(pathlib.Path('.github/workflows/mobile-android.yml').read_text(encoding='utf-8')); assert 'jobs' in d and 'android-debug-apk' in d['jobs']; print('YAML OK:', list(d['jobs'].keys()))"
YAML OK: ['android-debug-apk']
```

### 3. Privacy Scan
```text
$ node scripts/privacy-scan.mjs apps/mobile .github/workflows/mobile-android.yml
privacy-scan: PASS, 18 file(s) scanned in apps/mobile, .github/workflows/mobile-android.yml, 0 findings, 0 allowlisted.
```
