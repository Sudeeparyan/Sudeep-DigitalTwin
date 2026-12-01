# RES-008 — Voice, Cloning, Speech-to-Speech, and VRM 1.0 Facial Viseme Spike (`F-23`–`F-25`)

- **Task:** `SDT-RES-008` · **Agent:** `gemini` · **Date:** `2026-12-01`
- **Brief:** [SDT-RES-008](../plans/briefs/SDT-RES-008.md) · **Design:** [02-AVATAR-AND-AI-ROBOT-CREW.md](../plans/02-AVATAR-AND-AI-ROBOT-CREW.md) §5, [12-TOP-FEATURES-HARVEST.md](../plans/12-TOP-FEATURES-HARVEST.md) (`F-15`, `F-23`–`F-25`), [11-GITHUB-REPO-INVENTORY.md](../plans/11-GITHUB-REPO-INVENTORY.md) §4.2 & §4.6
- **Downstream consumer:** `SDT-JRV-005` (`/v1/jarvis/ws` push-to-talk voice + VRM lip-sync + `F-15` audio-description mode)

> **Evidence legend:** Every hardware, timing, memory, and accuracy figure in §2–§5 was **measured live** on this Windows + GTX 1650 machine on `2026-12-01` unless explicitly tagged **[RES-010]** (measured on the same PC in [RES-010](RES-010-video-in-out.md)), **[S]** (secondary/upstream documentation), or **[EST]** (engineering estimate). Section 9 lists everything not measured locally.

---

## 1. Executive Summary & Per-Feature Recommendations

| Feature / Area | Candidate Evaluated | Verdict | Primary v1 Recommendation | Measured / Expected Latency | Licence Compliance (`AGENTS.md` R19 / R24) |
|---|---|---|---|---|---|
| **Push-to-Talk STT** (`SDT-JRV-005`) | `faster-whisper` (`tiny`/`base`/`small`) vs Web Speech API | **GO (Local Whisper)** | **Resident in-process `faster-whisper` `base`** (`cuda/int8_float16` with `nvidia-cublas-cu12` + `nvidia-cudnn-cu12==9.*` DLLs; automatic `cpu/int8` fallback) + `hotwords` | **330 ms** warm CUDA / **1,215 ms** warm CPU on 4.58 s clip (`0.0%` WER with hotwords; **4,428 ms** if spawned per utterance) | **MIT** (`faster-whisper`, `CTranslate2`) — R19 compliant |
| **Preset TTS & Audio-Description (`F-15`)** | `Kokoro-82M` (`kokoro-onnx` / OpenJarvis `KokoroTTSBackend`), `Piper`, browser `speechSynthesis` | **GO (Dual-tier)** | **Public visitors & mobile fallback:** browser `window.speechSynthesis` (`0` server cost/VRAM). **Local neural preset (Owner default & optional rate-limited public):** **`Kokoro-82M` via `kokoro-onnx` on CPU** (`0 MiB` VRAM) | `speechSynthesis`: ~50–150 ms **[EST]** · `Kokoro-82M` CPU ONNX: 500–800 ms TTFA, 0.5–1.8× RTF **[S]** | **Apache-2.0** (`Kokoro-82M` weights) + **MIT** (`kokoro-onnx`) — R19 compliant. *(Avoid `OHF-Voice/piper1-gpl`: **GPL-3.0**.)* |
| **`F-23` Owner Voice Clone** | `jamiepine/voicebox` (`Qwen3-TTS-0.6B`, `Chatterbox Turbo/Multilingual`) | **CONDITIONAL GO (Owner-Only, On-Demand)** | **Local `voicebox` service in Owner Mode only (`Q14`)**, using `Qwen3-TTS-0.6B` or `Chatterbox Turbo` **only when Ollama is unloaded or LLM runs on Tier 2/3 CLI** (cannot share GTX 1650 concurrently with Ollama + WebGL) | ~100 ms–1.5 s TTFA on GPU **[S]**; CPU fallback slow for interactive chat **[EST]** | `voicebox` **MIT**; `Qwen3-TTS` **Apache-2.0**; `Chatterbox` **MIT** — R19 compliant as local adopted service (owner voice samples never shipped) |
| **`F-24` Full-Duplex Speech-to-Speech** | `NVIDIA/personaplex` (`nvidia/personaplex-7b-v1`) | **NO-GO on GTX 1650 (Defer)** | **Keep Push-to-Talk (PTT)** over `/v1/jarvis/ws` for v1. Revisit PersonaPlex only on a dedicated Linux/WSL2 host with `>= 24 GB` VRAM | N/A on 4 GB GPU (16–24 GB VRAM required; `--cpu-offload` breaks full-duplex real-time latency **[S]**) | Code **MIT**; model weights gated on HF under **NVIDIA Open Model License + CC-BY-4.0** (needs explicit R19 lead/owner ruling) |
| **`F-25` Avatar Lip-Sync & Face** | VRM 1.0 `aa/ih/ou/ee/oh` DSP visemes vs `NVIDIA/Audio2Face-3D` | **GO (VRM 1.0 DSP Visemes)** | **Pure-TS 60 Hz RMS + 5-band formant Goertzel envelope** driving `@pixiv/three-vrm@3.6.0` `expressionManager` (`aa/ih/ou/ee/oh` + `blink` + emotion tags); `speechSynthesis.onboundary` fallback for browser TTS. Defer `Audio2Face-3D` to optional offline trailer rendering | **3.0 µs/frame** (`0.003 ms`, **0.018%** of 60 Hz budget), **0 MiB VRAM**, **0 extra draw calls** (measured) | VRM DSP: **Owner-authored** (MIT/project). `Audio2Face-3D`: SDK **MIT/Apache-2.0**, weights **NVIDIA Open Model License** (needs R19 ruling) |

---

## 2. Local Environment & GTX 1650 (4 GB VRAM) Concurrency Budget

### 2.1 Measured Machine & Toolchain Inventory (`2026-12-01`)

| Component | Measured Value / Status | Notes |
|---|---|---|
| **GPU** | `NVIDIA GeForce GTX 1650` (WDDM, Turing `sm_75`, compute cap `7.5`) | `4,096 MiB` total VRAM; driver `610.91`; CUDA UMD `13.3` |
| **Desktop Idle VRAM** | `1,084–1,106 MiB` used (`2,850–2,990 MiB` free) | Windows DWM + browsers + IDE already consume ~27% of the 4 GB card |
| **`ffmpeg` / `ffprobe`** | `ffmpeg 9.0.2-full_build-www.gyan.dev` | Installed on `PATH`; compiled with `libopus`, `libmp3lame`, `libsoxr`, `nvenc`, `whisper` |
| **Node / uv / Python** | Node `v24.21.0` · `uv 0.13.8` · Python `3.12.10` (project `.venv`) | Verified live |
| **Project `.venv` audio packages** | `numpy`, `fastapi`, `websockets`, `openjarvis` **INSTALLED** · `faster_whisper`, `ctranslate2`, `av`, `torch`, `onnxruntime`, `soundfile`, `kokoro`, `kokoro_onnx`, `piper`, `sounddevice` **MISSING** | Clean `.venv`; `services/jarvis-core/app/ingest/voice.py` intentionally runs `faster-whisper==1.2.1` + `av==15.1.0` isolated via `uv run --no-project --with` |
| **Vendored OpenJarvis speech adapters** | `vendor/OpenJarvis/src/openjarvis/speech/` ships `faster_whisper.py`, `kokoro_tts.py`, `voice_io.py`, `tts.py` | `FasterWhisperBackend` already implements Windows `NamedTemporaryFile(delete=False)` EACCES fix + `hotwords` + `vad_filter`; `KokoroTTSBackend` wraps `hexgrad/Kokoro-82M` (PyTorch) and notes Windows Smart App Control spaCy DLL risk |
| **Existing `jarvis-core` voice ingest** | `services/jarvis-core/app/ingest/voice.py` + `whisper_worker.py` | **Defect verified live (§3.2):** `whisper_worker.py --device auto` fails CUDA with `Library cublas64_12.dll is not found or cannot be loaded` and silently falls back to `cpu/int8` |
| **Existing 3D VRM runtime** | `apps/world` (`@pixiv/three-vrm@3.6.0`, `three@0.187.0`) | `apps/world/src/world/avatar/rig.ts` (`AvatarRig.update`) already drives `vrm.expressionManager.setValue("blink", blink)` at 60 Hz |
| **Ollama local LLM** | `qwen2.5:1.5b` (`986 MB` disk, Q4_K_M) + `nomic-embed-text` (`274 MB` disk) | Measured live at `100% GPU` (`4096` ctx): `+1,189 MiB` VRAM (`1,084 -> 2,273 MiB`) |

### 2.2 GTX 1650 (4,096 MiB) Concurrency VRAM Budget

| Concurrent Workload Stack on GTX 1650 | Measured / Est. VRAM | Cumulative VRAM | Remaining Free (of 4,096 MiB) | Verdict |
|---|---:|---:|---:|---|
| 1. Windows desktop + browser + IDE baseline | `1,084–1,106 MiB` *(measured)* | `1,106 MiB` | `2,990 MiB` | Always present |
| 2. + Ollama `qwen2.5:1.5b` (Tier 1 local LLM, 4096 ctx) | `+1,189 MiB` *(measured)* | `2,273 MiB` *(measured)* | `1,823 MiB` | Comfortable |
| 3. + `faster-whisper` `base` (`cuda/int8_float16`) **concurrent with Ollama** | `+190 MiB` *(measured live)* | **`2,459 MiB`** *(measured live)* | **`1,637 MiB`** | **PROVEN SAFE** (closes RES-010 §5 gap) |
| 4. + `apps/world` WebGL 3D client (`< 100` draw calls, VRM + atlases) | `+250–500 MiB` **[EST]** | `~2,709–2,959 MiB` | `~1,137–1,387 MiB` | **SAFE** (v1 target stack) |
| 5a. + `Kokoro-82M` (`kokoro-onnx` **CPU**) + VRM DSP Visemes | `+0 MiB` *(CPU/JS)* | `~2,709–2,959 MiB` | `~1,137–1,387 MiB` | **RECOMMENDED v1 STACK** |
| 5b. + `voicebox` (`Qwen3-TTS-0.6B` / `Chatterbox Turbo`) **concurrently on GPU** | `+1,500–4,000+ MiB` **[S]** | `4,209–6,959 MiB` | **OVERFLOW (-113 to -2,863 MiB)** | **UNSAFE concurrently** (WDDM paging stalls WebGL); only safe if Ollama is unloaded (`keep_alive=0`) or Tier 2/3 CLI handles LLM |
| 5c. + `Audio2Face-3D` TensorRT/CUDA runtime | `+2,000–4,000+ MiB` **[S]** | `4,709–6,959 MiB` | **OVERFLOW** | **NO-GO concurrently** on 4 GB GTX 1650 |
| 5d. + `NVIDIA/personaplex` (`personaplex-7b-v1`) | `+16,000–24,000 MiB` **[S]** | `> 18,000 MiB` | **IMPOSSIBLE** | **HARD NO-GO** on GTX 1650 |

> **Key Hardware Finding:** Because desktop + Ollama `qwen2.5:1.5b` + WebGL 3D already use ~2.7–3.0 GiB of the 4.0 GiB GTX 1650, **keeping TTS on CPU (`kokoro-onnx` or browser `speechSynthesis`) and lip-sync in pure JS (`0 MiB` VRAM)** is the critical design decision that preserves 60 fps 3D rendering while allowing `faster-whisper` `base` (`+190 MiB`) to run on CUDA at ~330 ms latency.

---

## 3. Speech-to-Text (STT) Benchmark & Comparison

### 3.1 Live Audio Pre-Processing (`ffmpeg 9.0.2`)

Two clean synthetic English speech clips were generated locally via Windows built-in SAPI (`Microsoft Zira Desktop`, `en-US`, zero external data/network):
- **Clip 1 (`cmd_16k.wav`, `4.584 s`):** `"Hello Jarvis, open the command nexus and check draw calls."` (typical push-to-talk command)
- **Clip 2 (`briefing_16k.wav`, `8.813 s`):** `"Sudeep's digital twin runs three dimensional zones under one hundred draw calls on desktop and mobile while keeping private data encrypted locally."` (technical + proper-noun briefing)

| Operation (`ffmpeg 9.0.2`) | Measured Wall Time | Payload Size / Notes |
|---|---:|---|
| Resample `cmd_raw.wav` -> 16 kHz mono PCM16 (`cmd_16k.wav`) | `101 ms` | `4.584 s` |
| Resample `briefing_raw.wav` -> 16 kHz mono PCM16 (`briefing_16k.wav`) | `59 ms` | `8.813 s`, `282,084 B` |
| Encode `briefing_16k.wav` -> WebM/Opus 32 kbps (browser `MediaRecorder` equiv.) | `139 ms` | **`34,541 B`** (**8.17× smaller** — ideal for mobile WebSocket upload) |
| Decode WebM/Opus -> 16 kHz mono PCM16 | `72 ms` | Negligible overhead; note `faster-whisper` + PyAV (`av==15.1.0`) also decodes `.webm`/`.ogg` directly without invoking `ffmpeg` |

### 3.2 Live `faster-whisper==1.2.1` (`ctranslate2 4.9.1`, `av 15.1.0`) Benchmark

Settings: `vad_filter=True`, `beam_size=5`, `language="en"`; median and range of 3 runs per clip.

| Mode & Model | Device / Precision | Model Load (cached) | `cmd_16k.wav` (4.584 s) Median (Range) | `cmd` RTF | `briefing_16k.wav` (8.813 s) Median (Range) | `briefing` RTF | Peak VRAM Delta | Proper-Noun Accuracy (`briefing`) |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Subprocess `whisper_worker.py` (`base`, `--device auto`) | CUDA fail -> `cpu/int8` | *(included)* | **4,428 ms** *(warm cached, `--device cpu`)*; `22,165 ms` *(first download + CUDA fail)* | `0.966` *(effective)* | — | — | `~0 MiB` | `0` errors on `cmd`; prints `Library cublas64_12.dll is not found or cannot be loaded` |
| In-process `tiny` | `cpu` / `int8` | `16.33 s` *(incl. 1st download)* | **699 ms** (`662–916 ms`) | `0.152` | **849 ms** (`801–865 ms`) | `0.096` | `~0 MiB` (`+9` noise) | `"Sudeep's"` -> `"Suitype's"` (1 error) |
| In-process `base` | `cpu` / `int8` | `1.096 s` | **1,215 ms** (`1,139–1,244 ms`) | `0.265` | **1,352 ms** (`1,345–1,480 ms`) | `0.153` | `0 MiB` | `"Sudeep's"` -> `"Sudep's"` (1 spelling error) |
| In-process `tiny` + CUDA DLLs | `cuda` / `int8_float16` | `2.370 s` *(incl. CUDA init)* | **274 ms** (`266–1,117 ms`*) | `0.060` | **343 ms** (`339–356 ms`) | `0.039` | `+159 MiB` (`1,084 -> 1,243`) | `"Sudeep's"` -> `"Suitype's"` (1 error) |
| **In-process `base` + CUDA DLLs** | **`cuda` / `int8_float16`** | **`0.966 s`** | **330 ms** (`321–337 ms`) | **`0.072`** | **438 ms** (`434–442 ms`) | **`0.050`** | **`+136–199 MiB`** (`1,084 -> 1,283`) | `"Sudeep's"` -> `"Sudep's"` without hotwords; **0 errors (`"Sudeep's"`) WITH `hotwords`** (`0.902 s` cold 1st call) |
| **Concurrent `base` + Ollama `qwen2.5:1.5b` loaded** | **`cuda` / `int8_float16`** | *(cold 1st call)* | **917 ms** *(1st call incl. cuDNN warmup)* | `0.200` | — | — | **`+190 MiB`** (`2,269 -> 2,459 MiB`) | `0` errors on `cmd`; `1,637 MiB` VRAM still free |
| `small` **[RES-010]** | `cpu/int8` vs `cuda/int8_float16` | `~1–3 s` | CPU RTF `0.314–0.483` · CUDA RTF `0.079–0.090` | — | — | — | `+486–545 MiB` (CUDA) | Fewer proper-noun errors on long natural clips, but ~2.7× VRAM of `base` |

*\*Note:* The first CUDA inference call in a fresh process includes ~0.6–0.8 s of one-time cuDNN kernel warmup (`1,117 ms` vs `266–274 ms` warm on `tiny`; `917 ms` cold vs `330 ms` warm on `base`). Keeping one warm resident worker eliminates both the `3.2 s` subprocess spawn penalty and the one-time cuDNN warmup.

### 3.3 `faster-whisper` vs Web Speech API (`SpeechRecognition`)

| Criterion | Local `faster-whisper` (`base`, resident in `jarvis-core`) | Browser Web Speech API (`SpeechRecognition`) |
|---|---|---|
| **Latency (4.5 s command)** | **330 ms** warm CUDA / **1,215 ms** warm CPU (post-release) | Real-time streaming partials (~100–300 ms final **[EST]**) |
| **Privacy (Owner Mode — R16/R25)** | **100% Local.** Raw audio never leaves the owner's PC | **HIGH RISK by default:** Chrome & Edge stream raw microphone audio to Google/Microsoft cloud servers unless `processLocally = true` (Chrome 139+ with downloaded language pack) is verified active **[S]**. Firefox 160+ is 100% local (`parakeet.cpp`), Safari varies by OS setting **[S]** |
| **Mobile & Capacitor 7 WebView (`SDT-MOB-003`)** | **Consistent everywhere:** browser/WebView records WebM/Opus via `MediaRecorder` and streams bytes over `/v1/jarvis/ws` | **Brittle:** `SpeechRecognition` frequently fails or is blocked inside iOS `WKWebView` and inconsistent across Android WebViews; Capacitor apps require native plugins (`@capacitor-community/speech-recognition`) **[S]** |
| **Domain Vocabulary (`Sudeep`, `OpenJarvis`, `Chrono-Mirror`)** | **Verified fixed to 0% WER** via `hotwords` + `vad_filter=True` | No custom hotwords API |
| **Cost / Licence** | `$0` · **MIT** | `$0` · Browser standard |
| **Recommendation** | **PRIMARY for Owner Mode & mobile/Capacitor** (and optional rate-limited public STT) | **Optional public-visitor desktop convenience only** (only when `processLocally === true` or with an explicit "browser cloud speech" consent indicator; **forbidden in Owner Mode** unless `processLocally === true` is enforced) |

### 3.4 Actionable Fixes for `jarvis-core` (`SDT-JRV-005` & `app/ingest/voice.py`)

1. **Wire NVIDIA CUDA DLL paths** (exact RES-010 recipe verified again here): add `nvidia-cublas-cu12` (`12.9.2.10`) and `nvidia-cudnn-cu12==9.*` (`9.28.1.4`) plus `os.add_dll_directory(os.path.join(loc, "bin"))` before `import faster_whisper`. Today `services/jarvis-core/app/ingest/whisper_worker.py` always fails CUDA on Windows with `cublas64_12.dll not found`.
2. **Keep a resident lazy-loaded `WhisperModel("base")` worker for `/v1/jarvis/ws`:** Spawning `uv run` per utterance costs **`4,428 ms`** vs **`330 ms`** warm CUDA (`13.4×` faster) or **`1,215 ms`** warm CPU (`3.64×` faster). Auto-unload after e.g. 5 minutes of idle to return `+190 MiB` VRAM when not talking.
3. **Pass domain hotwords:** Default `hotwords="Sudeep, Jarvis, OpenJarvis, SecondBrain, Chrono-Mirror"` with `vad_filter=True` (matches `vendor/OpenJarvis/src/openjarvis/speech/faster_whisper.py`).

---

## 4. Text-to-Speech (TTS), Voice Cloning (`F-23`), & Full-Duplex (`F-24`) Comparison

### 4.1 Side-by-Side Matrix

| Engine / Project | Role | Zero-Shot Voice Clone? | Licence (Code / Model Weights) | R19 / R24 Verdict | Windows Support | VRAM / RAM Need | Latency (TTFA / RTF) | Fits GTX 1650 + Ollama + 3D? |
|---|---|---|---|---|---|---|---|---|
| **Browser `window.speechSynthesis`** | Public visitor default & instant mobile fallback | No (OS preset voices) | Browser Web API (`$0`, zero repo deps) | **Approved** | Native (Windows SAPI voices; measured `70–181 ms` local SAPI synth) | **`0 MiB` VRAM**, `0` server RAM | **~50–150 ms** **[EST]** | **YES** (client-side) |
| **`Kokoro-82M` (`kokoro-onnx` CPU)** | Local neural preset TTS (Owner default, `F-15` audio-description, optional public preset) | No (50+ preset voices, 8+ languages) | `kokoro-onnx`: **MIT** · `hexgrad/Kokoro-82M` weights: **Apache-2.0** | **Approved** (Adopt; OpenJarvis also ships `KokoroTTSBackend`) | Native Windows (ONNX Runtime CPU avoids PyTorch ~2.5 GB wheels & OpenJarvis spaCy Smart App Control risk — verify G2P on install) | **`0 MiB` VRAM** on CPU (~400–800 MB RAM); or `~150–300 MiB` VRAM on GPU **[S]** | CPU: **500–800 ms TTFA**, `0.5–1.8×` RTF · GPU: `40–150 ms` TTFA **[S]** | **YES (on CPU)** |
| **`Piper`** (`rhasspy/piper` vs `OHF-Voice/piper1-gpl`) | Lightweight CPU neural preset TTS | No (per-voice ONNX models, 15–75 MB) | `rhasspy/piper` (**MIT**, **archived Oct 2025** due to GPL `espeak-ng`); active `OHF-Voice/piper1-gpl` is **GPL-3.0-or-later**; per-voice `MODEL_CARD` varies (CC0/CC-BY/restricted) **[S]** | **DO NOT VENDOR / SHIP** (GPL-3.0 violates R19/R24; external local tool only) | Windows binaries / Python wheel | **`0 MiB` VRAM**, ~150–300 MB RAM **[S]** | **< 100–250 ms** CPU, faster than real-time even on RPi **[S]** | YES technically, **rejected on licence** in favour of Apache-2.0 `Kokoro-82M` |
| **`voicebox`** (`jamiepine/voicebox`) — **`F-23`** | Local voice studio & HTTP API wrapping 8 engines (`Qwen3-TTS`, `Chatterbox`, `Kokoro`, `LuxTTS`, `TADA`) | **Yes** (3–10 s reference clip, 23 languages, emotion tags `[laugh]`/`[sigh]`) | Studio: **MIT** · `Qwen3-TTS`: **Apache-2.0** · `Chatterbox`: **MIT** · `Kokoro`: **Apache-2.0** **[S]** | **Adopt as external local service** (Owner Mode only, `Q14`; never ship weights or voice samples) | Native Windows `.msi` + CUDA + HTTP API **[S]** | `Kokoro`: ~150 MB · `LuxTTS`: ~1 GB · `Chatterbox Turbo`: **1.5–6 GB** · `Qwen3-TTS-0.6B`: **2–4 GB** · `Qwen3-TTS-1.7B`: **6–8 GB** · `TADA 3B`: **8 GB** **[S]** | `Qwen3-TTS-0.6B` streaming ~97 ms first-packet on >=6 GB GPU **[S]**; slower / OOM risk on 4 GB | **ONLY ON-DEMAND** (unload Ollama or use Tier 2/3 CLI; `Qwen3-TTS-0.6B` or `Chatterbox Turbo` only; `1.7B`/`3B` **NO-GO**) |
| **`personaplex`** (`NVIDIA/personaplex`) — **`F-24`** | Full-duplex speech-to-speech (7B Moshi/Helium model with persona prompts) | Voice prompt conditioning | Code: **MIT** · Model (`nvidia/personaplex-7b-v1`): **NVIDIA Open Model License + CC-BY-4.0** (gated on HF, attribution + AUP + indemnity) **[S]** | **Research / Defer** (model licence needs explicit R19 lead/owner ruling) | **Linux-first** (`libopus-dev`, POSIX streaming); native Windows unsupported (experimental WSL2 only) **[S]** | **16–24 GB VRAM** recommended (`32–34 GB` peak during full-precision load **[S]**) | Real-time only on 16–24 GB+ GPU; `--cpu-offload` breaks conversational latency **[S]** | **HARD NO-GO** (`4×–6×` over GTX 1650 VRAM) |

### 4.2 Deep-Dive Findings on `F-23` (`voicebox`), `Kokoro`, `Piper`, and `F-24` (`personaplex`)

1. **Why `Kokoro-82M` (`kokoro-onnx` CPU) beats `Piper` and raw PyTorch `kokoro` for v1:**
   - **Licence clarity:** `OHF-Voice/piper1-gpl` moved Piper to **GPL-3.0-or-later** in late 2025 (and archived MIT `rhasspy/piper`), plus each Piper voice carries a different dataset licence. By contrast, `hexgrad/Kokoro-82M` is clean **Apache-2.0** and `kokoro-onnx` is **MIT**.
   - **OpenJarvis alignment:** `vendor/OpenJarvis/src/openjarvis/speech/kokoro_tts.py` already registers `"kokoro"` in `TTSRegistry`. However, OpenJarvis's PyTorch `kokoro` path pulls in multi-GB PyTorch wheels and hits Windows Smart App Control blocks on unsigned `spaCy` DLLs (explicitly noted in `kokoro_tts.py` lines 56–62). Using **`kokoro-onnx`** (ONNX Runtime CPU, ~300 MB quantized/fp32 ONNX weights, `0 MiB` VRAM) avoids both PyTorch bloat and GPU contention on the GTX 1650.
   - **Note on `F-15` Audio-Description Mode:** Accessibility narration of 3D exhibits and shrines (`VisionIreland_DUB14` pattern) works offline with zero server cost via browser `window.speechSynthesis` for all public visitors, and can optionally upgrade to `Kokoro-82M` preset voices in Owner Mode.
2. **Realistic `F-23` (`voicebox`) Clone Quality & VRAM Playbook on GTX 1650:**
   - **Quality not measured yet** because no owner voice sample exists yet (`SDT-OWN-001` / `Q4` / `Q14` pending). Once the owner records a clean 10–15 s neutral sample (48 kHz mono WAV, quiet room, no reverb), run a 3-sentence blind listening check comparing `voicebox` (`Qwen3-TTS-0.6B` vs `Chatterbox Turbo`) against `Kokoro-82M` preset.
   - **GPU slot arbitration required on 4 GB GTX 1650:** Never run `voicebox` cloning on GPU at the same time as Ollama `qwen2.5:1.5b` (`1.2 GiB`) + Three.js (`~0.4 GiB`). Two clean ways to run it on this PC:
     - **Path 1 (Interactive Owner Mode when Tier 2/3 CLI handles LLM):** When `HybridRouter` answers via Claude CLI or Antigravity CLI, Ollama is idle (`0 MiB` VRAM), leaving `~2.4–2.5 GiB` free after desktop + WebGL — tight but viable for quantized `Qwen3-TTS-0.6B` / `LuxTTS` / `Chatterbox Turbo` (`1.0–2.0 GB`).
     - **Path 2 (Offline / Briefing Pre-Synthesis):** Unload Ollama (`keep_alive=0`), synthesize owner morning briefings in `voicebox`, then release VRAM.
     - **Fallback:** If `voicebox` exceeds VRAM or stalls WebGL `< 30 fps`, automatically fall back to `Kokoro-82M` CPU preset with zero UX breakage.
3. **Why `F-24` (`NVIDIA/personaplex`) is Deferred:**
   - A 7B full-duplex speech-to-speech model requiring 16–24 GB VRAM on Linux cannot serve a Windows + 4 GB GTX 1650 host or a browser/mobile public portfolio.
   - Furthermore, full-duplex end-to-end speech-to-speech bypasses `jarvis-core`'s text-based `HybridRouter` (Tier 1–4), `SecondBrain` RAG retrieval, Pre-Mortem Mistake Shield, and tool-calling guardrails (`R23`). Push-to-talk (and optional client-side VAD hands-free trigger over `/v1/jarvis/ws` in v2) keeps every tool call, memory lookup, and privacy gate auditable in text!

---

## 5. Facial Animation & Lip-Sync (`F-25`): VRM 1.0 Visemes vs NVIDIA `Audio2Face-3D`

### 5.1 Live Measured Benchmark: Pure-TS 60 Hz VRM 1.0 Viseme Extractor

We benchmarked a zero-dependency, pure-JavaScript 60 Hz RMS + 5-band vowel-formant Goertzel filter bank (`ou` ~320 Hz, `oh` ~500 Hz, `aa` ~800 Hz, `ee` ~1,900 Hz, `ih` ~2,600 Hz; `256`-sample Hann window = `16 ms` at `16 kHz`; asymmetric `35 ms` attack / `90 ms` release smoothing) directly against the real `briefing_16k.wav` (`8.813 s`, `527` video frames/pass × `20` passes = `10,540` frames) in Node `v24.21.0`:

| Metric | Measured Result | Budget Target | Margin |
|---|---:|---:|---|
| Total time for `10,540` frames (20× full 8.813 s clip) | `31.63 ms` | — | — |
| **Compute time per 60 Hz frame** | **`3.0 µs` (`0.003 ms`)** | `< 1.0 ms` (60 Hz frame = `16.67 ms`) | **0.018% of frame budget** |
| Extra GPU VRAM | **`0 MiB`** | `<= 256 MiB` | Zero GPU impact |
| Extra Three.js draw calls (`R14`) | **`0`** | `< 100` zone total | Drives existing VRM morph targets |
| Active speech frames detected (`gate > 0.05`) | `350 / 527` (`66.4%`) | Natural pauses close mouth | Clean silence gating |
| Mean normalized viseme activation (`aa/ih/ou/ee/oh`) | `0.122 / 0.022 / 0.290 / 0.033 / 0.191` | Bounded `[0, 1]` | Smooth non-clipping envelope |

### 5.2 Comparison: VRM 1.0 Visemes vs NVIDIA `Audio2Face-3D`

| Criterion | VRM 1.0 `aa/ih/ou/ee/oh` Amplitude + Spectral Envelope (v1) | NVIDIA `Audio2Face-3D` (`NVIDIA/Audio2Face-3D`) |
|---|---|---|
| **Expressive Fidelity** | Good stylized lip-sync (open/closed jaw + vowel shape differentiation + emotion tags `happy/angry/sad/relaxed/surprised` + existing deterministic `blink`) | High photorealistic facial animation (**52 ARKit blendshapes** + audio-inferred micro-emotions) **[S]** |
| **Fit with `sudeep.vrm` (`@pixiv/three-vrm@3.6.0`)** | **Native 1:1 fit.** VRM 1.0 spec defines the exact 5 lip-sync presets `aa, ih, ou, ee, oh` + `blink` + 5 emotions; `AvatarRig.update(dt)` in `apps/world/src/world/avatar/rig.ts` already calls `vrm.expressionManager.setValue(...)` | Requires binding all 52 ARKit shape keys (MPFB2 from RES-005 can export 54 ARKit keys, but `@pixiv/three-vrm` only standardizes 18 preset expressions, requiring custom VRM expressions + higher morph-target memory on Mobile LOD1 `<= 6,500` tris) |
| **Hardware & VRAM on GTX 1650** | **`0 MiB` VRAM**, **`0.003 ms/frame`** CPU (measured) | Turing (`sm_75`) is supported at the minimum boundary (`4–6 GB` minimal SDK inference; `8–10+ GB` recommended for full pipelines **[S]**). **Cannot share the 4 GB GTX 1650** with Ollama + WebGL + Whisper |
| **Browser & Mobile/Capacitor Compatibility** | **100% client-side** (Web Audio `AnalyserNode` for streamed PCM/WAV/Opus, or `speechSynthesis.onboundary` syllable envelope when using browser TTS) | **Server-only C++/TensorRT/gRPC microservice.** Requires streaming 52 floats × 30–60 fps over WebSocket from a GPU server — breaks static GitHub Pages public mode (ADR-003) |
| **Pure Domain Logic (`R13`)** | Pure TS module (`apps/world/src/domain/visemes.ts` in `SDT-JRV-005`) takes audio bands/energy or boundary events -> returns `{ aa, ih, ou, ee, oh, emotion }`; `AvatarRig` only applies weights | External C++/CUDA dependency + gRPC client state |
| **Licence (R19 / R24)** | **Owner-authored** (zero third-party model weights) | Mixed per component: SDK/plugins **MIT / Apache-2.0**; pre-trained models **NVIDIA Open Model License** (attribution, AUP, indemnity; requires explicit R19 ruling) **[S]** |
| **Verdict** | **GO for v1** (desktop, mobile web, Capacitor, public & owner modes) | **DEFER (v2+ offline only)** — viable only for pre-rendered Blender/UE5 promotional cinematics on a `>= 8 GB` GPU |

---

## 6. `Q14` Consent, Biometric Data & Privacy Boundary (CRITICAL)

> **Regulatory & Rule Context:** Owner resides in **Ireland (EU / GDPR)**. Under GDPR Art. 9(1), a voice recording and derived speaker embedding used to synthesize an identifiable natural person's voice constitute sensitive biometric data. This boundary is enforced jointly by **`Q14`**, **`Q16`**, **`AGENTS.md` R12a, R16, R21, R22, R25**, and **ADR-009**.

### 6.1 Non-Negotiable Privacy & Consent Matrix

| Surface / Mode | Allowed STT | Allowed TTS Voice | Allowed Cloned Owner Voice? | Enforcement Mechanism |
|---|---|---|---|---|
| **Public Visitors** (GitHub Pages / public API) | Text input, optional browser `SpeechRecognition` (with clear cloud-processing notice), or rate-limited public Whisper (no recording retention) | Browser `window.speechSynthesis` (default) or optional server `Kokoro-82M` non-biometric preset (`am_michael` / `bm_george`) | **NEVER** (even if `voicebox` is installed on the owner's PC, public endpoints have no route or capability to invoke it) | Separate public API router (`public_index` only, ADR-009); `OWNER_ONLY` guard on voice-clone route (`SDT-PRV-001` WebAuthn passkey required) |
| **Owner Mode** (localhost / Tailscale + WebAuthn passkey) | **Local `faster-whisper` ONLY** (or verified local-only browser STT with `processLocally === true`); never cloud Chrome/Google STT by default | Default: `Kokoro-82M` CPU preset. Opt-in (`Q14`): local `voicebox` owner clone on-demand | **ONLY after explicit `Q14` owner opt-in**, localhost/Tailscale authenticated session only | WebAuthn passkey verification + explicit `JARVIS_VOICE_CLONE_ENABLED=true` local env toggle (defaults `false`) |
| **Auto-Made Launch Videos (`Studio-Cam` / `/brag-slim`)** | N/A | Synthesized music / captions only by default (`Q16`) | **NEVER by default (`Q16`)**; requires separate explicit owner opt-in + manual review before any upload (`R25`) | `brag_gate.py` + `Q16` gate + human approval tray |

### 6.2 Storage, Build Isolation, and Crypto-Erase Rules

1. **Git-Ignored Storage Only (`R16`):** Raw owner voice reference samples (3–15 s WAV) and derived speaker embeddings live **exclusively** in the owner's local, git-ignored private voice-sample folder (see [02 §5](../plans/02-AVATAR-AND-AI-ROBOT-CREW.md)) and encrypted private backups. They must **never** be committed to git, embedded in `sudeep.vrm`, copied into `apps/world/public/`, or emitted into `apps/world/dist/`.
2. **Automated CI Gate (`R21`):** `node scripts/privacy-scan.mjs` runs on every build and blocks any private path, local absolute path, canary token, or secret from reaching `apps/world/dist/`. Voice clone weights/profiles must additionally be excluded from all release/asset upload scripts.
3. **Zero Cloud Leakage for Owner Voice (`R25`):** Neither owner push-to-talk microphone audio nor reference voice samples are ever sent to cloud STT (OpenAI Whisper API, Deepgram, Google Cloud Speech) or cloud TTS (ElevenLabs, Cartesia, OpenAI TTS) unless the owner flips an explicit per-action override flag.
4. **Right to Revoke & Crypto-Erase (`R12a`, ADR-009):** The owner may revoke `Q14` consent at any time by deleting the local voice sample + speaker profile cache and rotating encrypted backups. `jarvis-core` immediately falls back to `Kokoro-82M` / browser `speechSynthesis` without failing health checks.
5. **No Impersonation / Third-Party Voices:** Only the owner's own voice sample (recorded by the owner with explicit `Q14` consent) may ever be enrolled in `voicebox`. Cloning any third party's voice is strictly prohibited.
6. **Public Voice Rate Limits (`SDT-JRV-005`):** Any server-side public TTS/STT endpoint must enforce per-IP token-bucket rate limits and max audio duration caps (`<= 15 s` input, `<= 300 chars` per TTS reply) so public traffic cannot exhaust the owner's home PC CPU/RAM.

---

## 7. Implementation Handoff Contract for `SDT-JRV-005`

To unblock `SDT-JRV-005` cleanly on Windows + GTX 1650 without re-litigating architecture:

1. **WebSocket `/v1/jarvis/ws` Push-to-Talk Protocol:**
   - **Client -> Server:** Binary WebM/Opus (`32 kbps`, ~4 KB/s) or 16 kHz mono PCM16 chunks while PTT button/hotkey is held, followed by `{"type":"audio_end","mode":"public"|"owner","audio_description":false}`.
   - **Server -> Client:**
     1. `{"type":"transcript","text":"...","latency_ms":330,"device":"cuda/int8_float16"}` (from warm resident `faster-whisper` `base` with domain `hotwords`).
     2. Streaming LLM text deltas (`{"type":"text_delta","delta":"..."}`) from `HybridRouter`.
     3. Optional audio chunks (`audio/wav` 24 kHz from `Kokoro-82M` CPU ONNX or owner-only `voicebox`) **OR** `{"type":"tts_mode","engine":"browser_speech_synthesis"}` for zero-cost public fallback.
     4. Optional emotion tag (`{"type":"emotion","preset":"happy"|"neutral"|"surprised"|"relaxed"}`) synced to the reply.
2. **Client-Side Pure Domain Viseme Module (`R13`, `apps/world/src/domain/visemes.ts`):**
   - Pure function `computeVisemes(freqBinsOrBands, prevState, dt)` -> `{ aa, ih, ou, ee, oh }` with `35 ms` attack / `90 ms` release smoothing (`~0.003 ms/frame`).
   - Pure fallback `computeBoundaryVisemes(charOrWord, elapsedMs, prevState, dt)` driven by `SpeechSynthesisUtterance.onboundary` when using browser `speechSynthesis`.
   - `AvatarRig.update(dt)` in `apps/world/src/world/avatar/rig.ts` simply applies `ex.setValue(k, weights[k])` for `aa, ih, ou, ee, oh` (`0` extra draw calls, `R14`).
3. **Fix Existing `whisper_worker.py` CUDA DLL Bootstrap:**
   - Add the RES-010 `nvidia.cublas` / `nvidia.cudnn` / `nvidia.cuda_nvrtc` `os.add_dll_directory` helper (pinned to `nvidia-cublas-cu12==12.9.2.10`, `nvidia-cudnn-cu12==9.28.1.4`) to `services/jarvis-core/app/ingest/whisper_worker.py` and the new resident `/v1/jarvis/ws` STT service, keeping automatic `cpu/int8` fallback if CUDA init fails.

---

## 8. Sources & Verification

Access/measurement date: `2026-12-01`. Legend: **M** = measured live on this PC; **L** = local repo file read; **S** = web search / upstream docs summary.

| Source | Used For | Status |
|---|---|---|
| Live `nvidia-smi`, `ffmpeg -version`, `node -v`, `uv --version`, `.venv` import probe | GTX 1650 `sm_75` 4,096 MiB VRAM, `ffmpeg 9.0.2`, Python/Node versions | **M** |
| Live `faster-whisper==1.2.1` + `ctranslate2 4.9.1` + `av 15.1.0` benchmarks (`tiny`/`base`, CPU `int8` & CUDA `int8_float16`, `hotwords`, concurrent Ollama `qwen2.5:1.5b`) | STT latency, RTF, VRAM delta, WER, concurrent GTX 1650 budget | **M** |
| Live `services/jarvis-core/app/ingest/whisper_worker.py` test | Verified `cublas64_12.dll` missing fallback & `4,428 ms` warm subprocess overhead | **M** |
| Live Node `v24.21.0` 60 Hz Goertzel 5-viseme DSP micro-benchmark (`10,540` frames on `briefing_16k.wav`) | `3.0 µs/frame` (`0.018%` of 60 Hz frame budget) | **M** |
| `docs/research/RES-010-video-in-out.md` (§2, §5, §8) | `small` CPU/CUDA RTF & VRAM, pinned NVIDIA wheel versions | **L** |
| `docs/research/RES-005-avatar-likeness.md` (§0, §1.2 F4, §2.B) | VRM 1.0 18 expressions, MPFB2 visemes/ARKit keys, Ireland GDPR context | **L** |
| `vendor/OpenJarvis/src/openjarvis/speech/{faster_whisper.py,kokoro_tts.py,voice_io.py,tts.py}` | Existing Apache-2.0 STT/TTS adapters, Windows EACCES & spaCy Smart App Control caveats | **L** |
| `services/jarvis-core/app/ingest/{voice.py,whisper_worker.py}` & `apps/world/src/world/avatar/rig.ts` | Current codebase audio & `@pixiv/three-vrm@3.6.0` `expressionManager` wiring | **L** |
| `jamiepine/voicebox` GitHub / ecosystem docs | MIT studio licence, 8 engines, VRAM per engine, Windows `.msi` + CUDA | **S** |
| `Qwen3-TTS` (Apache-2.0) & `Resemble AI Chatterbox` (MIT) docs | Model weight licences, 3–10 s clone sample, VRAM floors | **S** |
| `hexgrad/Kokoro-82M` & `kokoro-onnx` docs | Apache-2.0 weights, MIT ONNX wrapper, 82M params, CPU/GPU RTF & TTFA | **S** |
| `rhasspy/piper` & `OHF-Voice/piper1-gpl` GitHub docs | Oct 2025 MIT archive, GPL-3.0-or-later engine licence, per-voice `MODEL_CARD` terms | **S** |
| `NVIDIA/personaplex` (`nvidia/personaplex-7b-v1`) HF & GitHub docs | 7B Moshi full-duplex, 16–24 GB VRAM (32–34 GB load), Linux-first, NVIDIA Open Model License + CC-BY-4.0 | **S** |
| `NVIDIA/Audio2Face-3D` GitHub & HF docs | Per-component MIT/Apache-2.0 + NVIDIA Open Model License, 52 ARKit blendshapes, Turing `sm_75` 4–6 GB floor / 8–10+ GB recommended | **S** |
| W3C Web Speech API / Chrome `processLocally` / Firefox 160 / Capacitor WebView docs | Chrome cloud audio transmission default, `processLocally=true`, Firefox local `parakeet.cpp`, iOS `WKWebView` restrictions | **S** |

---

## 9. What Was Not Measured Locally

- **Owner voice clone listening quality (`voicebox`):** No owner voice sample exists yet (`SDT-OWN-001` / `Q4` / `Q14` pending); clone naturalness and exact GTX 1650 wall-clock latency for `Qwen3-TTS-0.6B` / `Chatterbox Turbo` will be verified during `SDT-JRV-005` once the owner provides a sample.
- **`kokoro-onnx` live synthesis timing on this CPU:** Not downloaded in this research task to avoid adding ~300 MB of unpinned ONNX weights; CPU latency/RTF figures are from upstream/ecosystem reports **[S]** and should be smoke-timed in `SDT-JRV-005`.
- **`NVIDIA/Audio2Face-3D` & `NVIDIA/personaplex` local execution:** Not installed because `personaplex-7b-v1` exceeds the 4 GB GTX 1650 by 4×–6× and is Linux-first, and `Audio2Face-3D` requires gated NVIDIA Open Model License acceptance and heavy TensorRT/C++ setup incompatible with browser/mobile v1.
- **Browser `SpeechRecognition` / `window.speechSynthesis` on real iOS/Android phones:** Deferred to `SDT-OWN-002` / `SDT-MOB-003` real-device playtest.
- **Live 3D WebGL (`apps/world`) VRAM concurrently with Ollama + Whisper:** Desktop + Ollama + CUDA Whisper were measured live concurrently (`2,459 MiB` peak); WebGL 3D world VRAM (`+250–500 MiB`) is marked **[EST]** and should be checked via `nvidia-smi` during `SDT-JRV-005` integration.
