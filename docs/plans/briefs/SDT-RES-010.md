# Task Brief — `SDT-RES-010`: Measure Video In and Video Out on This PC

- **Task ID:** `SDT-RES-010` · **Milestone:** `SDT-M1` · **Agent:** `sonnet` (mid tier)
- **Prerequisite:** `SDT-OPS-008` merged (the adapted `/watch` and `/brag-slim`)
- **Allowed `touches`:** `docs/research/RES-010-video-in-out.md`
- **Design:** [14](../14-VIDEO-MEMORY-AND-BRAG-STUDIO.md)

---

## Goal
Replace the estimates in doc 14 with numbers from this machine (Windows 11, GTX 1650 4 GB), so the lead can set the defaults: frame budget, Whisper model, and Studio-Cam's videos-per-day cap.

## Rules
- Real numbers only (R19). If something could not be measured, say so.
- For anything that downloads video frames, use videos whose licence allows it: YouTube videos marked **Creative Commons (CC BY)**, or public-domain / CC clips from Wikimedia Commons or the Internet Archive. Record each URL and licence. Captions-only Skim may use any public video.
- Work folders and outputs stay outside git (`media/`, the system temp folder, `private_vault/` for notes). Delete downloaded video files when done.
- Install nothing system-wide: `uvx yt-dlp`, `uv run --with faster-whisper`, Playwright's own browser.

## Steps
1. **Watch-Memory, 3 videos:** (a) a captioned talk of about 5 minutes, (b) a captioned tutorial of about 15 minutes with code or slides on screen, (c) a clip of about 2 minutes with speech and **no** captions.
   For each, run Skim, Watch and Deep (Deep focused on 0–10 s plus one 30 s range) and record: wall time, frames extracted, transcript source, token or quota use (from the session's usage output), size of the work folder, and a one-line quality note (did the note answer "what did this video say about X" with the right minute?).
2. **Local Whisper on clip (c):** `faster-whisper` models `tiny`, `base`, `small` (int8; CUDA if it works on the GTX 1650, else CPU): real-time factor, peak VRAM or RAM, and a rough error count on the first 60 s.
3. **Brag:** run `/brag-slim` yourself on one small public original repo of the owner (not a flagship lab; pick something without personal data, e.g. `DSA` or `3d-car`). Record wall time, your usage, render time, the tools it had to fetch, file sizes (`brag.mp4`, `brag.jpg`), and the result of gates 1–3 from [14 §5.4](../14-VIDEO-MEMORY-AND-BRAG-STUDIO.md) run by hand. Do not upload or publish it.
4. List every Windows problem you hit and its fix.

## Done when
`docs/research/RES-010-video-in-out.md` contains:
- a table per video × depth with the measurements above;
- the Whisper table and a recommended model;
- the brag run's numbers and gate results;
- recommended defaults (Watch frame budget, Whisper model, Studio-Cam videos per day) and a go / no-go for each piece of doc 14.
