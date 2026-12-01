# Result — `SDT-RES-008`: Voice, TTS/STT, and VRM 1.0 Facial Viseme Spike (`F-23`–`F-25`)

- **Agent:** `gemini` · **Date:** `2026-12-01` · **Branch:** `lane/gemini/SDT-RES-008-r2`
- **Brief:** [SDT-RES-008](../plans/briefs/SDT-RES-008.md) · **Research Report:** [RES-008](../research/RES-008-voice-face.md)
- **Design & Rules:** [02-AVATAR-AND-AI-ROBOT-CREW.md](../plans/02-AVATAR-AND-AI-ROBOT-CREW.md), [11-GITHUB-REPO-INVENTORY.md](../plans/11-GITHUB-REPO-INVENTORY.md), [12-TOP-FEATURES-HARVEST.md](../plans/12-TOP-FEATURES-HARVEST.md), `AGENTS.md` R12a, R13, R14, R16, R19, R21, R22, R24, R25

---

## Summary of Findings & Recommendations

1. **Hardware & GTX 1650 (4,096 MiB) Concurrency Budget (Measured Live):**
   - Verified `NVIDIA GeForce GTX 1650` (Turing `sm_75`, driver `610.91`, CUDA UMD `13.3`), `ffmpeg 9.0.2-full_build`, Node `v24.21.0`, `uv 0.13.8`, Python `3.12.10`.
   - Desktop + browser/IDE baseline holds `1,084–1,106 MiB` VRAM. Loading Ollama `qwen2.5:1.5b` (Q4_K_M, `4096` ctx, 100% GPU) raises VRAM to `2,273 MiB` (`+1,189 MiB`).
   - **Proved live concurrency (closing RES-010 §5 gap):** Running `faster-whisper` `base` (`cuda/int8_float16`) while Ollama `qwen2.5:1.5b` is resident peaked at **`2,459 MiB`** (`+190 MiB`), leaving **`1,637 MiB`** free for the Three.js WebGL 3D world (`~250–500 MiB` est.).

2. **STT Recommendation (`faster-whisper` vs Web Speech API):**
   - **Live defect confirmed:** `services/jarvis-core/app/ingest/whisper_worker.py --device auto` currently fails CUDA with `Library cublas64_12.dll is not found or cannot be loaded`, falls back to `cpu/int8`, and costs **`4,428 ms`** warm wall time per utterance due to `uv run` subprocess startup + model reload.
   - **Recommended v1:** Resident in-process `faster-whisper==1.2.1` `base` (`MIT`) with RES-010 NVIDIA DLL directories (`nvidia-cublas-cu12`, `nvidia-cudnn-cu12==9.*`) and automatic `cpu/int8` fallback:
     - Warm CUDA `base`: **`330 ms`** on 4.584 s command (`0.072` RTF), **`438 ms`** on 8.813 s briefing (`0.050` RTF), `+136–199 MiB` VRAM (**13.4× faster** than subprocess).
     - Warm CPU `base`: **`1,215 ms`** (`0.265` RTF) / **`1,352 ms`** (`0.153` RTF), `0 MiB` VRAM.
     - Warm CUDA `tiny`: **`274 ms`** (`0.060` RTF) / **`343 ms`** (`0.039` RTF), `+159 MiB` VRAM.
     - Adding `hotwords="Sudeep, Jarvis, OpenJarvis, Chrono-Mirror"` with `vad_filter=True` corrected `"Sudep's"` -> `"Sudeep's"` to **0.0% WER**.
   - **Web Speech API (`SpeechRecognition`):** Chrome/Edge transmit raw microphone audio to cloud servers unless `processLocally = true` is active, and iOS `WKWebView`/Capacitor support is brittle. Forbidden in Owner Mode unless verified local-only; optional public desktop fallback only.

3. **TTS, Voice Cloning (`F-23`), & Full-Duplex (`F-24`) Recommendations:**
   - **Public / Mobile Fallback & `F-15` Audio-Description:** Browser `window.speechSynthesis` (`0 MiB` VRAM, `$0` server cost).
   - **Local Neural Preset TTS:** **`Kokoro-82M`** (`Apache-2.0` weights) via **`kokoro-onnx`** (`MIT`) on **CPU** (`0 MiB` VRAM, avoiding PyTorch wheels and OpenJarvis's documented Windows Smart App Control `spaCy` DLL risk). **Do not vendor `Piper`:** original MIT `rhasspy/piper` was archived Oct 2025 and active `OHF-Voice/piper1-gpl` is **GPL-3.0-or-later** (blocked by R19/R24).
   - **`F-23` (`jamiepine/voicebox`, MIT):** **Conditional GO — Owner Mode only (`Q14`), on-demand.** Bundled `Qwen3-TTS-0.6B` (`Apache-2.0`, 2–4 GB VRAM) and `Chatterbox Turbo` (`MIT`, 1.5–6 GB VRAM) cannot share the 4 GB GTX 1650 concurrently with Ollama + WebGL; run only when Ollama is unloaded or Tier 2/3 CLI handles LLM, with automatic fallback to `Kokoro-82M` CPU.
   - **`F-24` (`NVIDIA/personaplex`, `personaplex-7b-v1`):** **NO-GO on GTX 1650 (Defer).** Requires 16–24 GB VRAM (32–34 GB load peak), Linux-first (`libopus-dev`), and gated **NVIDIA Open Model License + CC-BY-4.0** (needs R19 ruling). Keep Push-to-Talk over `/v1/jarvis/ws` for v1.

4. **Facial Animation (`F-25`) Recommendation (VRM 1.0 Visemes vs `Audio2Face-3D`):**
   - **Recommended v1 (GO):** Pure-TS 60 Hz RMS + 5-band vowel-formant Goertzel envelope driving `@pixiv/three-vrm@3.6.0` `vrm.expressionManager` (`aa, ih, ou, ee, oh` + `blink` + emotions) in `apps/world/src/world/avatar/rig.ts` (`R13`), plus `speechSynthesis.onboundary` fallback.
   - **Measured locally** (`10,540` frames on `8.813 s` real 16 kHz speech WAV): **`3.0 µs/frame`** (`0.003 ms/frame`, **`0.018%`** of 60 Hz budget), **`0 MiB` VRAM**, **`0` extra Three.js draw calls (`R14`)**.
   - **NVIDIA `Audio2Face-3D`:** **Defer to offline v2+ cinematics only.** Turing `sm_75` sits at its 4–6 GB VRAM floor (cannot share GTX 1650 with Ollama + WebGL), server-only C++/TensorRT/gRPC cannot run in public browser/mobile builds, and model weights carry the NVIDIA Open Model License (requires R19 ruling).

5. **`Q14` Consent & Privacy Boundary Documented (`RES-008` §6):**
   - Owner voice clone is strictly **Owner Mode only** (WebAuthn passkey + localhost/Tailscale + explicit `Q14` opt-in); public visitors hear preset voices only.
   - Voice samples & speaker profiles remain exclusively in git-ignored local private storage, never enter `apps/world/dist/` (`R16`/`R21`), support GDPR Art. 9 revocation & crypto-erase (`R12a`), and obey `Q16` (no cloned voice in auto-made launch videos by default).

---

## Verification Commands & Real Outputs

```text
$ nvidia-smi --query-gpu=name,driver_version,compute_cap,memory.total,memory.used,memory.free --format=csv
name, driver_version, compute_cap, memory.total [MiB], memory.used [MiB], memory.free [MiB]
NVIDIA GeForce GTX 1650, 610.91, 7.5, 4096 MiB, 1086 MiB, 2850 MiB

$ ffmpeg -version | Select-Object -First 1
ffmpeg version 9.0.2-full_build-www.gyan.dev Copyright (c) 2000-2026 the FFmpeg developers

# ffmpeg WebM/Opus 32kbps round-trip on 8.813s 16kHz mono speech WAV:
# wav16k=282084 B -> webm_opus_32k=34541 B (8.17x smaller, encode 139 ms, decode 72 ms)

$ uv run --quiet --no-project --with faster-whisper==1.2.1 --with av==15.1.0 python -I services/jarvis-core/app/ingest/whisper_worker.py <cmd_16k.wav> --model base --device auto
[voice] cuda/int8_float16 failed: Library cublas64_12.dll is not found or cannot be loaded
{"device": "cpu/int8", "language": "en", "segments": [{"start": 0.0, "end": 4.0, "text": "Hello Jarvis, open the command Nexus and check draw calls."}]}
# Warm subprocess (--device cpu): 4,428 ms wall time

# Resident in-process faster-whisper==1.2.1 (3 runs each; clips: 4.584 s cmd / 8.813 s briefing):
# CPU  int8         tiny : cmd median 0.6988 s (RTF 0.1524) | briefing median 0.8489 s (RTF 0.0963) | VRAM delta ~0 MiB
# CPU  int8         base : cmd median 1.2153 s (RTF 0.2651) | briefing median 1.3523 s (RTF 0.1534) | VRAM delta  0 MiB
# CUDA int8_float16 tiny : cmd median 0.2742 s (RTF 0.0598) | briefing median 0.3430 s (RTF 0.0389) | VRAM delta +159 MiB
# CUDA int8_float16 base : cmd median 0.3299 s (RTF 0.0720) | briefing median 0.4381 s (RTF 0.0497) | VRAM delta +136..199 MiB
# CUDA base + hotwords="Sudeep, Jarvis, OpenJarvis, Chrono-Mirror": exact 0.0% WER ("Sudeep's digital twin ...")
# Concurrent Ollama qwen2.5:1.5b (2269 MiB) + CUDA base: peak 2459 MiB (+190 MiB), 1637 MiB free

# Pure-JS 60Hz VRM 1.0 5-viseme DSP extractor (20 passes x 527 frames = 10,540 frames on 8.813 s WAV):
# total_ms=31.63 | us_per_frame=3 | ms_per_frame=0.003 | frame_budget_pct_60hz=0.018%

$ node scripts/privacy-scan.mjs docs/research/RES-008-voice-face.md docs/results/SDT-RES-008.md
privacy-scan: PASS, 2 file(s) scanned in docs/research/RES-008-voice-face.md, docs/results/SDT-RES-008.md, 0 findings, 0 allowlisted.
```
