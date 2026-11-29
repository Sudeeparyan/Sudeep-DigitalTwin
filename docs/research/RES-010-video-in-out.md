# RES-010: Video In (`/watch`) and Video Out (`/brag-slim`) measured on this PC

- **Task:** `SDT-RES-010` · **Agent:** `sonnet3` (Claude Sonnet 5.5) · **Date:** 2026-11-29
- **Brief:** [SDT-RES-010](../plans/briefs/SDT-RES-010.md) · **Design:** [14](../plans/14-VIDEO-MEMORY-AND-BRAG-STUDIO.md)
- **Skills measured:** `.claude/skills/watch/` and `.claude/skills/brag-slim/` at commit `76c5a2c`

Every figure below was measured unless it is marked **estimate** or **extrapolation**. Section 9 lists what could not be measured.

> **Lead note (2026-11-29, review):** after this run, `SDT-QA-001` merged `scripts/privacy-scan.mjs`, so the automated gate 1 is now buildable (`SDT-GEN-004`). The `/watch` defects of §4 and the self-review gaps of §7 are task `SDT-OPS-009`.

---

## 1. Answer first

### Recommended defaults

| Setting | Recommendation | Why |
|---|---|---|
| Depth for URLs | **Skim** (unchanged) | 5–6 s, no download, found the right minute on both captioned videos |
| Watch frame budget | **Keep 40 at 512 px as the ceiling.** About 8k image tokens (estimate, §3) | Cost is modest. Coverage is the problem, and a smaller budget would not fix it (§4) |
| Deep frame budget | **12 at 1024 px** for a 30 s range, instead of 30. Raise it when on-screen text changes quickly | 30 frames held 2 slides (talk) or about 8 code states (tutorial). About 13k image tokens instead of 27.5k (estimate, hook frames included) |
| Code or small text on screen | **Deep, 1024 px.** Do not rely on 512 px | IDE text was unreadable at 512 px and readable at 1024 px |
| Local Whisper model | **Now: `base` (unchanged).** After the GPU path in §5 is wired in: **`small` on CUDA** | CPU `small` takes 2–3 times as long as `base`. CUDA `small` was faster than CPU `base` and made fewer errors on both clips (6 against 12, where the reference favours `small`; 2 against 4 on the fair clip, too few to be conclusive) |
| Studio-Cam videos per day | **Cap stays at 2** | Machine time was about 5 min per video. **Quota cost per video was not measured**, so the runner must log it; revisit the cap after 5 videos |

### Go / no-go per piece of doc 14

In this table, a `§` number without "doc 14" points to a section of this report.

| Piece | Verdict | Condition or reason |
|---|---|---|
| Skim (doc 14 §4.2) | **GO** | Fix the doubled auto-captions (§4.3): about half the transcript tokens |
| Watch (doc 14 §4.2) | **GO after two fixes** | Late timestamps (§4.1) and scene-frame coverage (§4.2) |
| Deep, focused range (doc 14 §4.2) | **GO** | Lower the default frame count |
| Local Whisper, CPU | **GO** | Works today |
| Local Whisper, GTX 1650 | **GO after wiring** | Tested process-local recipe in §5; about 1.95 GB of wheels in the uv cache |
| Cloud Whisper | **Not tested** | Needs the owner's per-video flag (R25) |
| F-94 watch notes, vault, recall (doc 14 §4.3–4.4) | **Not measured here** | No note was filled or staged in this task. `SDT-OPS-008` already verified staging. Recall belongs to `SDT-JRV-011` |
| F-95 hook microscope | **GO** for videos of 30 s or more | It is skipped below 30 s |
| F-95 pacing numbers | **NO-GO as a score** for now | "No scene-change data" on every run that found fewer than 10 scene frames (talk, NASA clip, our own brag) |
| F-96 `/brag-slim` | **GO** | One video rendered; gates 1–3 passed by hand, gate 2 with one judgement call for the owner (§7) |
| Gate 1, automated | **NO-GO yet** | `scripts/privacy-scan.mjs` does not exist (`SDT-QA-001`) |
| Gate 2 / F-98 self-review as designed | **NO-GO until changed** | On a 20 s video the pipeline skips the hook microscope, never samples frame 0, labels frames late and reports no pacing (§7) |
| Gate 3, file checks | **GO** | All checks can be scripted (`ffprobe`, SSIM) |
| `SDT-GEN-004` Brag Studio runner | **GO** | Use the timings and traps in §6–§8 |
| F-97 island screens, Memory Cinema, robot schedules | **Not measured** | Later tasks |

---

## 2. Machine and method

- **PC:** Windows 11 Home (build 10.0.26300), Intel i7-9750H, 23.8 GB RAM, NVIDIA GTX 1650 4 GB (driver 610.91). Other applications already held about 1.2–1.4 GB of VRAM.
- **Tools:** Python 3.12.10, uv 0.13.8, ffmpeg 9.0.2, Node 24.21.0, yt-dlp 2026.11.23 (through `uvx`), faster-whisper 1.2.1, PyAV 15.1.0, CTranslate2 4.9.1.
- **Wall time** includes the download for URL runs. A wrapper sampled the process tree every 0.25 s.
- **Peak RAM** is the sum of working sets across the process tree.
- **VRAM** is the rise in whole-card memory during a run (`nvidia-smi`, about once a second). Other applications make it noisy by roughly ±100 MiB.
- Nothing was installed system-wide, and no user setting or hook changed.

### Videos used

| ID | Video | Licence | Length | Captions | Downloaded |
|---|---|---|---|---|---|
| A | [OpenTelemetry in Five Minutes, project lightning talk](https://www.youtube.com/watch?v=l8xiNOCIdLY) (CNCF) | CC BY (YouTube licence field) | 5:52 | auto | 720p, 13.5 MB |
| B | [Programming with Python Tutorial, Getting Started](https://www.youtube.com/watch?v=UmKqgY1HHM8) (Code Cracked) | CC BY (YouTube licence field) | 14:38 | auto | 480p, 38.6 MB |
| C | [5 Things You Didn't Know About Astronaut Shane Kimbrough](https://commons.wikimedia.org/wiki/File:5_Things_You_Didn%27t_Know_About_Astronaut_Shane_Kimbrough.webm) (NASA Johnson) | Public domain (Wikimedia Commons) | 1:54 | none in the Commons file | 1080p, 8.8 MB |
| D | [Kennedy at Rice University, 1962](https://commons.wikimedia.org/wiki/File:President_Kennedy_speech_on_the_space_effort_at_Rice_University,_September_12,_1962.ogv), first 120 s (Whisper test only) | Public domain (Wikimedia Commons) | 2:00 cut | none | 70.1 MB full file |

Reference text for D: [Wikisource](https://en.wikisource.org/wiki/We_choose_to_go_to_the_moon). For C's reference only, the captions of the [NASA Johnson upload](https://www.youtube.com/watch?v=FRhIcs3cvJc) were fetched (captions only, no video). All downloaded video, extracted audio and frames were deleted after measuring.

---

## 3. Watch-Memory: video × depth

**Token columns are estimates.** A subagent session shows no usage counter, so no real token or quota use was read.

- **Text:** characters printed by `watch.py` divided by 4.
- **Images:** width × height / 750 per frame, Anthropic's published rule of thumb. That is about 197 tokens at 512×288 and 786 at 1024×576.
- Upstream `claude-watch` states 50–80k for 80 frames at 512 px, which is 3–5 times the formula. Neither figure was checked against real usage.

| Run | Wall | Frames | Transcript source | Text (est.) | Images (est.) | Work folder |
|---|---:|---|---|---:|---:|---:|
| A Skim | 6.0 s | none | captions | 3.3k | 0 | 0.6 MB |
| A Watch | 19.1 s | 40 at 512 (uniform fallback) | captions | 5.0k | 7.9k | 14.9 MB |
| A Deep 2:00–2:30 | 28.9 s | 30 at 1024 + 20 hook | captions; local `base` for hook words | 2.6k | 27.5k | 16.2 MB |
| B Skim | 5.3 s | none | captions | 6.3k | 0 | 0.7 MB |
| B Watch | 19.8 s | **13** at 512 (scene change) | captions | 7.0k | 2.6k | 39.7 MB |
| B Watch `--no-scene-change` | 14.2 s | 40 at 512 (uniform) | captions | 8.2k | 7.9k | 40.4 MB |
| B Deep 5:00–5:30 | 17.1 s | 30 at 1024 + 20 hook | captions; local `base` for hook words | 2.6k | 27.5k | 42.2 MB |
| C Skim (see note) | 2.8 s | none | none | 0.2k | 0 | under 0.1 MB |
| C Watch (local file) | 32.1 s | 40 at 512 (uniform fallback) | local `base`, CPU int8 | 2.4k | 7.9k | 1.7 MB |
| C Deep 0:30–1:00 (local file) | 31.2 s | 30 at 1024 + 20 hook | local `base`, CPU int8 | 2.5k | 27.5k | 2.9 MB |

Note on C Skim: Wikimedia answered yt-dlp with HTTP 403, so the same file was served from the local machine to test Skim on a URL without captions. It reported correctly that there is no transcript and suggested `--depth watch`. It showed a duration of 00:00 for this direct file link.

### Did the output answer the question at the right minute?

This checks whether the pipeline's output held the answer with a usable time. Transcript times were compared with frames read as contact sheets. `report.md` was not filled.

Questions: **A** "what did the talk say about portable telemetry?" (about 2:19–2:45). **B** "what did it say about quoting strings?" (6:45–7:38) and, for Deep, "how did it introduce variables?" (5:07–5:22). **C** "what did he say about his Army past?" (0:28–0:48).

| Run | Result |
|---|---|
| A Skim | **Yes**, 2:19. |
| A Watch | **Yes.** The "Portable and Ubiquitous" slide agrees. About 8 distinct slide states among 40 frames. |
| A Deep | **Yes**, slide text readable. Only 2 slides in 30 frames. |
| B Skim | **Yes**, 6:45 (quotes) and 7:31 (the speaker's mismatched-quote mistake). |
| B Watch (scene change) | Transcript yes, **frames no**: nothing between 3:24 and 11:32, so the whole strings section has no picture. |
| B Watch (uniform) | Frames cover the video, but the code is **unreadable** at 512 px. |
| B Deep | **Yes.** `a = 5`, `b = 10`, `a+b` giving 15 are readable and match the captions. |
| C Skim | **No** (no captions), as designed. |
| C Watch | **Yes**, 0:28. `base` heard "patchy pilot"; the on-screen caption in the frames reads "Apache pilot and Army jumpmaster". |
| C Deep | **Yes**, inside the range. |

---

## 4. Defects found in `/watch`

These were **not fixed**: this task may only write this file. Please turn §4.1–4.3 into a fix task before `SDT-JRV-011` ports the code.

### 4.1 Uniformly sampled frames are labelled early (most serious)

`frames.extract()` uses ffmpeg `fps=N` with default rounding. A frame labelled `t` actually shows about **half a sampling interval after `t`**.

- **Test:** a synthetic video whose pixel value is its own timestamp. At 0.05 fps, the frame labelled 0 s showed second 9, the one labelled 20 s showed second 29, and so on. At 0.1 fps the shown second was 4 higher than the label.
- **Fix tested:** `fps={fps}:round=up` gave 0 s error at both rates (the test reads whole seconds).
- **Affects:** focused ranges, `--no-scene-change`, hook frames, and the uniform fallback that A Watch and C Watch used.
- **Size in these runs (calculated from the interval):** about 4.4 s (A Watch), 11 s (B uniform), 1.4 s (C Watch), 0.5 s (Deep ranges). With 40 frames spread over one hour it would be about 45 s (**extrapolation**).
- On the brag, the frame labelled `t=00:00` matched source frame 7 (0.23 s) best, by SSIM.

### 4.2 Scene-change frames can miss most of a video

- **Too many cuts:** `-frames:v` keeps only the **first** 40 cuts. A synthetic 90 s video with a cut every second returned frames from 0 to 39 s only. **Fix:** collect all cuts, then pick N spread evenly.
- **Too few cuts:** B (screen recording) produced 13 frames, above the fallback limit of 10, leaving an 8-minute hole. Some pairs also carried the same second. **Fix:** also enforce a maximum gap between frames (30 s would need about 30 frames for B).

### 4.3 YouTube auto-captions come through about twice

The transcript had 1.98 times (A) and 1.96 times (B) as many words as the caption lines counted once. `parse_vtt` removes exact repeats and cues that extend the previous one, but not the rolling two-line pattern. By characters divided by 4, the transcripts were about 3.1k (A) and 6.2k (B) tokens, so a fix would save roughly half (**estimate**).

### 4.4 Smaller points

- Deep on a video without captions runs Whisper twice (the 10 s hook, then the **whole** file even for a focused range).
- Hook frames are 512 px even at Deep; 1024 px applies to the main frames only.
- **Removing duplicate frames by pixels alone is not safe.** A coarse test (64×36 mean difference) kept 7 of 40 frames for A Watch and 10 of 40 for C Watch, close to what the eye sees. It kept **1 of 30** for B Deep, where about 8 states of typed code are visible. A finer block test kept 26–40 of 40 on A Watch and C Watch (small movements by the speaker count as change).

---

## 5. Local Whisper

Same settings as the skill's worker (`beam_size=5`, VAD filter, word timestamps; CPU `int8`, CUDA `int8_float16`). **RTF** is transcription time divided by audio length (lower is faster). It excludes model load (about 1–3 s once cached) and start-up (about 0.5 s). Each cell is the median and range of 3–4 runs.

| Model | Device | RTF, clip C | RTF, clip D | Peak RAM | VRAM rise | Errors, C first 60 s (166 words) | Errors, D first 60 s (119 words) |
|---|---|---|---|---:|---:|---:|---:|
| `tiny` | CPU | 0.097 (0.083–0.103) | 0.066 (0.066–0.119) | 315–321 MB | none | 12 | 1 |
| `base` | CPU | 0.149 (0.128–0.178) | 0.144 (0.143–0.183) | 381–501 MB | none | 12 | 4 |
| `small` | CPU | 0.483 (0.357–0.792) | 0.314 (0.314–0.370) | 678–726 MB | none | 6 | 2 |
| `tiny` | CUDA | 0.049 (0.042–0.062) | 0.036 (0.035–0.053) | 625–647 MB | 152–197 MiB | 13 | 2 |
| `base` | CUDA | 0.059 (0.054–0.079) | 0.047 (0.046–0.066) | 625 MB | 223–302 MiB | 10 | 3 |
| `small` | CUDA | 0.090 (0.084–0.104) | 0.079 (0.076–0.079) | 626–812 MB | 486–545 MiB | 6 | 2 |

In the CPU rows, small VRAM changes (0–117 MiB) appeared in some runs; they are within the noise from other applications.

**Reading the error counts.** Word-level edit distance after lower-casing, removing punctuation, dropping "uh" and "um" and unifying a few spellings, from one run of each setting.

- **D is the fair test:** its reference is the published text. The 1–4 errors are too few to rank the models. The proper name "Pitzer" came out as "president" (`tiny`) and "kitsa" (`base`) on CPU.
- **C is rough and favours `small`:** there is no authoritative transcript. The reference was reconciled by hand from `small`'s output, YouTube's captions and the on-screen captions; nobody listened to the audio. One place name is uncertain and was not counted against any model. `small` got "Smyrna" and "Apache pilot"; CPU `base` wrote "Smurna" and "patchy pilot". Names matter for later search.
- CPU speed varied a lot between runs (`small` on C: 0.357–0.792; the slowest was the first run, right after the model download). The cause was not established.
- **Extrapolation** from the medians for a 60-minute video without captions with `small`: about 19–29 min on CPU, about 5 min on CUDA.

### CUDA on the GTX 1650 (works, nothing installed system-wide)

The skill's current attempt fails during encoding with `Library cublas64_12.dll is not found or cannot be loaded`, then falls back to CPU. Runs that did this showed a brief VRAM rise of about 115–165 MiB. This recipe worked:

```bash
uv run --no-project --with faster-whisper==1.2.1 --with av==15.1.0 \
  --with nvidia-cublas-cu12 --with "nvidia-cudnn-cu12==9.*" python -I <worker.py> ...
```

and, in the worker **before** importing `faster_whisper`:

```python
import importlib.util, os
for pkg in ("nvidia.cublas", "nvidia.cudnn", "nvidia.cuda_nvrtc"):
    spec = importlib.util.find_spec(pkg)
    for loc in (spec.submodule_search_locations or []) if spec else []:
        d = os.path.join(loc, "bin")
        if os.path.isdir(d):
            os.add_dll_directory(d)
            os.environ["PATH"] = d + os.pathsep + os.environ["PATH"]
```

- Resolved versions: cuBLAS 12.9.2.10, cuDNN 9.28.1.4, cuda-nvrtc 12.9.86 (**pin these when wiring it in**).
- Disk in the uv cache: cuDNN 1,035 MB, cuBLAS 736 MB, nvrtc 178 MB.
- The first CUDA run, including the wheel download, took 70 s on this connection.
- Not tested: whether `PATH` or `add_dll_directory` alone is enough, whether nvrtc is needed, and running while another model holds VRAM.

---

## 6. Brag run: `Sudeeparyan/DSA`

`brag_gate.py clone DSA` passed (public, not a fork; clone at `09b408c`). The plan from `SDT-OPS-008` was reused. The video is a 20 s, 1920×1080, 30 fps launch video built from the **real running site**: the clone was copied into `media/trailers/DSA/<timestamp>/work/app`, built there, and its real 3D stage, code panel and cards were captured as still images and then animated. The soundtrack was synthesised in the run, so no music credit is needed. **Nothing was uploaded or posted; it is waiting for owner approval.**

On-screen claims were checked against the clone: 150 problems and 18 topics (`catalog.json`), and the brute-force check on thousands of random inputs (README and `lessons/verify.py`; **the verification itself was not run**).

| Step | Time |
|---|---:|
| Gate check and fresh clone | 4.0 s |
| `npm ci --ignore-scripts` in the work copy (423 packages, 566 MB, 26,780 files) | 84 s |
| `next build` (static export, 150 lesson pages) | 73 s |
| UI capture, 53 screenshots (WebGL on the GTX 1650) | 63 s, plus a failed first attempt of 73 s |
| 18 check stills | 9 s |
| Soundtrack synthesis | 3.6 s |
| **Full render, 600 frames** | **48.1 s** (12.5 frames/s); 52.7 s with start-up; peak RAM 1,690 MB |
| **Gate to finished render, wall time** (includes writing the composition and debugging) | **766 s (12.8 min)** |
| Gate to end of the gate 2 frame extraction | 833 s; reading the frames was not timed |

| Output | Size |
|---|---:|
| `brag.mp4` (H.264 + AAC, about 1.1 Mbit/s) | 2,752,915 bytes |
| `brag.jpg` (1920×1080 poster) | 119,963 bytes |
| `brag-plan.md` / `share-copy.txt` | 4,473 / 194 bytes |
| Captured UI images | about 4 MB |

`brag.jpg` is the full-size poster. The 640×360 WebP poster of doc 14 §5.5 was not made. The `work/` folder was kept, as the skill requires; `work/app` can be deleted to free over 566 MB.

**Usage:** not measured (no usage counter in a subagent). Rough indicators only: about 20 KB of composition, capture, render, music and scan code was written by hand, and 10 images were reviewed. These leave out source reading, logs and reasoning, so **they are not a token estimate**.

**Fetched, nothing system-wide, nothing added to any project:** the DSA lockfile's npm packages (into the throwaway copy, install scripts off); Google Fonts during `next build` (DM Sans, IBM Plex Mono); through `uv run --with`: Playwright 1.65.2 and numpy 2.5.5, plus Pillow 11.3.0 and psutil 7.2.2 for checks and measuring. The browser was the installed Edge 158, so no browser was downloaded.

---

## 7. Gates 1–3 (doc 14 §5.4), run by hand

| Gate | Verdict | Evidence |
|---|---|---|
| 1 Privacy scan | **Pass (manual)** | `npm run privacy:scan` prints `privacy-scan: not added yet (SDT-QA-001)`, so it proves nothing. A manual pattern scan covered the plan, share copy, composition HTML, font CSS and the capture, render and music scripts for: e-mails, key and token patterns, user-folder paths, loopback and internal hosts, vault paths, and private repository names (read live, never printed). Only hits: 4 loopback addresses in the two local build scripts; they are never on screen. No canary tokens exist yet. |
| 2 Self-watch | **Pass, with one judgement call** | All 40 frames of a 2 fps pass were read. No secrets, hostnames or personal data; the only identifier is the public repo URL. The hook question is on screen in the first sample and fully visible at 0.32 s (composition timeline). All headline lines get at least 0.3 s per word by the timeline; the tightest has 10 words and about 3.0 s. |
| 3 File checks | **Pass** | 600 decoded frames = 20.000 s × 30; 1920×1080; AAC 48 kHz stereo, 20.0 s. Poster against frame 0: SSIM 0.997. Six known times against check stills: SSIM 0.995–0.998 (a deliberately wrong pair: 0.842). Loudness −15.5 LUFS. |

**Judgement call for the owner:** gate 2 says "any line on screen". The real site's "Picture it" paragraph (about 76 words, about 3.6 s), the code panel and its explanation boxes cannot be read in the time shown. `/brag-slim` allows text that is only texture. Read literally, gate 2 would fail. The gate should say "any line meant to be read", or the paragraph should be cut to its first sentence.

Gate 4 (licence manifest) was not part of this task and was not run.

### Why gate 2 needs changes before it is automated

| Observation | Suggested change |
|---|---|
| Default Deep (9.5 s, 20 frames): hook microscope **skipped, "video <30s"** | Allow it for short videos, or have the gate run `--depth deep --start 0 --end 20 --fps 2 --max-frames 40` (7.4 s; about 31k image tokens, estimate) |
| Uniform sampling never returned frame 0 | Leave the poster to gate 3 |
| Labels are late (§4.1), so "hook by 2 s" is imprecise | Fix §4.1 |
| Pacing: "No scene-change data" | Count cuts separately from frame selection |
| Reading time cannot be computed from `watch.py` output; here it came from the composition timeline | Have the runner export each headline's visible interval and check it in code |
| Local Whisper reports "no speech" on a music-only video | Expected; the gate should not treat it as an error |

---

## 8. Windows problems and fixes

| Problem | Fix or workaround |
|---|---|
| `cublas64_12.dll` not found; Whisper falls back to CPU | NVIDIA wheels plus DLL folders (§5). Not yet in the skill |
| faster-whisper 1.2.1 fails with newer PyAV | Already pinned `av==15.1.0` (`SDT-OPS-008`) |
| ffmpeg 9 removed `-vsync` | Already fixed with `-fps_mode vfr` (`SDT-OPS-008`) |
| YouTube needs a JavaScript runtime for yt-dlp | The skill passes `--js-runtimes node`; downloads worked |
| Wikimedia returns HTTP 403 to yt-dlp for a direct file URL (not Windows-specific) | Download with `curl` and a descriptive User-Agent, then watch the local file |
| A local file cannot be skimmed | By design; start at `--depth watch` |
| This ffmpeg build has no `-pattern_type glob` | Use `frame_%04d.jpg` |
| Ad-hoc Python crashes printing non-cp1252 characters | `PYTHONIOENCODING=utf-8` (`watch.py` and `vault.py` already set UTF-8) |
| Git Bash `du -sm` on `node_modules` was still running after several minutes and was stopped | PowerShell `Get-ChildItem -Recurse` plus `Measure-Object` took 4.5 s |
| The first Playwright capture timed out waiting for the 3D canvas; a later probe also timed out on `networkidle` | What worked: wait for `load`, scroll the stage into view, then wait for the canvas. Exact cause not isolated. Headless Edge used the GTX 1650 with `--enable-gpu --use-angle=d3d11` |
| `/brag-slim` says never write into the clone, but showing the real UI needs the project's build | Copy the clone without `.git` into `work/app` and install there. The skill and `SDT-GEN-004` should say this |

---

## 9. Not measured

- Real token or quota use, for both pipelines. `SDT-GEN-004` and `SDT-JRV-011` should record the usage reported by their headless runs.
- Filled watch notes, vault staging, recall quality, and note quality as judged by a model that read every frame separately. Frames here were reviewed as contact sheets.
- Cloud Whisper; videos longer than 15 minutes; non-English speech; noisy or multi-speaker recordings.
- Models above `small`.
- Brag through headless `claude -p` (doc 14 §5.3): this run was made inside a Claude Code subagent.
- Brag in vertical or square format, a project without a static export, and a re-roll.
- GPU use while the 3D world or a local language model is running.
