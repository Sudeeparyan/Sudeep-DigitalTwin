# 14 — Video In, Video Out: Watch-Memory and the Brag Studio

> **Status:** Plan (2026-11-28) · **Owner request:** "install these two repos … really helpful for AI video generation of my projects, and I watch a lot of YouTube videos — I can use the memory with these. Plan it perfectly."
> **Repos:** [`taoufik123-collab/claude-watch`](https://github.com/taoufik123-collab/claude-watch) and [`latent-spaces/brag`](https://github.com/latent-spaces/brag) (both forked to your account, both MIT). Local read-only copies: `example_code/voice-video/claude-watch`, `example_code/voice-video/brag` ([EXAMPLE_CODE.md](../EXAMPLE_CODE.md)).
> **Decision:** [ADR-015](10-ARCHITECTURE-DECISIONS.md) · **Rule:** `AGENTS.md` R25 · **Features:** F-93–F-98 ([12 §3.8](12-TOP-FEATURES-HARVEST.md)) · **Tasks:** §9

---

## 1. The Idea in One Picture

Two loops meet in your Second Brain:

- **Video in (Watch-Memory):** every video you watch and want to keep becomes a searchable, linked note in your vault, with timestamps. Later you ask the Twin "what did that video say about RAG evaluation?" and it answers with the video and the minute.
- **Video out (Brag Studio):** every public project you build gets a 20-second launch video, made by a robot from the project's real code and UI, checked for privacy, and waiting for your approval. Approved videos play on the repo's island in the world.
- **The loop between them:** what Watch-Memory learns about *how good videos open* (hooks, pacing) teaches the Brag Studio; the Brag Studio's own videos are then watched and scored by the same tool. That is the "constantly improve itself" part, inside the guardrails of [13 §5](13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md).

```mermaid
flowchart LR
    subgraph IN["Video in: Watch-Memory"]
        A["You: share or paste a YouTube link,<br/>or a local recording"] --> B["Reel-Scout robot<br/>(watch pipeline)"]
        B -->|"Skim: captions only<br/>Watch: + scene frames<br/>Deep: + 0-10s hook microscope"| C["Watch note<br/>(report + timestamps)"]
    end
    C --> V[("Second Brain vault<br/>private_vault/SecondBrain<br/>owner_index")]
    V --> T["Twin recall<br/>'video @ 12:34'"]
    C --> H["Hook Library<br/>(patterns, pacing numbers;<br/>no copied footage)"]
    subgraph OUT["Video out: Brag Studio"]
        R["New public repo, release,<br/>or SDT milestone"] --> S["Studio-Cam robot<br/>(brag-slim)"]
        H --> S
        S --> Q{"Gates: privacy scan,<br/>file checks, self-watch score"}
        Q -->|pass| AP["Your approval tray"]
        Q -->|"fail (max 2 re-rolls)"| S
        AP -->|approved| P["Release asset + poster<br/>→ island holo-screen"]
    end
```

---

## 2. What the Two Repos Really Contain (read 2026-11-28)

| | `claude-watch` | `brag` |
|---|---|---|
| **Commit read** | `7711231e4c47` | `06379432a924` |
| **Licence** | MIT (derived from Bradley Bonanno's `claude-video`, also MIT; both credited in its `AUTHORS.md`) | MIT for code and skills. Bundled music: Sascha Ende, ende.app, **CC BY 4.0** (needs a credit line). Sound effects: Kenney. The full workflow uses **Hyperframes** (HeyGen, Apache-2.0) through `npx` |
| **Size** | 28 files, about 2,000 lines of standard-library Python | 373 files, 113 MB: two skills, 6 reference docs, 5 music tracks, about 260 sound effects, sample videos |
| **What it does** | Download (yt-dlp) → **scene-change frames** (one per cut, max 100 frames, max 2 fps, 512 px) → transcript from **captions first**, cloud Whisper (Groq or OpenAI) only when there are none → **pacing metrics** (cuts per minute, mean shot length) → **0–10 s hook microscope** (2 fps + word-level transcript) → a fixed-schema `report.md` (TL;DR, key moments, hook, editorial profile, quotes, entities, concepts, transcript) with `<!-- pending Claude fill -->` markers → optional save into an Obsidian-style vault, running that vault's own `CLAUDE.md` ingest rules | `/brag`: inspect project → plan (`brag-plan.md`) → hand a brief to Hyperframes → render. **`/brag-slim`**: one 108-line `SKILL.md`, no bundled assets; the model builds the whole video itself with ffmpeg and a headless browser. On Opus 5.5, Sonnet 5.5 and Fable 5.2, `/brag` hands off to `/brag-slim` automatically. Output: `brag-plan.md`, `share-copy.txt`, `brag.mp4` (15–25 s, 30 fps, 1920×1080 / 1080×1920 / 1080×1080), `brag.jpg` poster baked in as frame 0 |
| **Rules already built in** | Long videos get a "sparse scan" warning; focused `--start/--end` mode; frame budget scales with duration | Never carry secrets, tokens, internal hostnames, emails or real people's data into the video; show placeholder records; never read `.env`, keys or build output; hook in the first 2 s; every on-screen line readable (~0.3 s per word) |
| **Needs** | `ffmpeg` (installed on this PC), `yt-dlp` (not installed: run it as `uvx yt-dlp`, no system install), optional Whisper key | `ffmpeg`, a headless browser (Playwright, already used by `npm run shots`), Node 22+ (we pin 24); full `/brag` also needs `npx hyperframes` |
| **What does not fit as-is** | Uploads audio to a cloud Whisper API when captions are missing; auto-detects `~/Second brain/`; opens Obsidian with macOS `open`; uses `python3` (Windows needs `python`); its SessionStart hook runs in every session | Run blindly on a repo it could read private code or a fork (someone else's work); writes `brag-output/` into whatever folder it runs in; full `/brag` pulls Hyperframes from npm at run time |

---

## 3. What We Take, and How

| Feature | From | How (R24 tier) | Becomes |
|---|---|---|---|
| **F-93** Watch a video: scene frames + captions + report | `claude-watch` | **Copy skills** (MIT), adapted | `/watch` in every Claude Code session in this repo (`SDT-OPS-008`), and the 24/7 Video Memory service (`SDT-JRV-011`) |
| **F-94** Video memory notes with timestamps | `claude-watch` report schema + your `SecondBrain` rules | Pattern + port | `WatchNote` contract (`SDT-DATA-004`), vault notes, Twin recall with `?t=` deep links |
| **F-95** Hook microscope + pacing numbers | `claude-watch` (`hook.py`, `pacing.py`) | Port (MIT) | Hook Library of patterns learned from what you watch (`SDT-JRV-012`) |
| **F-96** One-command launch video for a project | `brag` → **`/brag-slim`** | **Copy skills** (MIT), adapted | Brag Studio runner (`SDT-GEN-004`), Studio-Cam's main tool |
| **F-97** Trailers on repo islands | `brag` outputs | Our own code | Island holo-screens (`SDT-WLD-010`) + 2D route posters |
| **F-98** Self-review of our own videos | `claude-watch` run on `brag.mp4` | Our own loop | Gate before your approval tray; Friday Improvement Report trend |

**Not taken:** the 113 MB of sample videos and sound effects (we already plan our own sound pack with `earshot`, `SDT-GEN-003`); the Obsidian `open` step (macOS only); the plugin's SessionStart hook; the paid `letsbrag.app` service; any global plugin install done by an agent.

**How "install" works here:** nothing is installed system-wide. `SDT-OPS-008` puts adapted copies of the two skills into this repo's `.claude/skills/` (project-scoped: available to every Claude Code session opened in this folder, pinned to the commits above, credited). If you also want them in every other project on your PC, that is your call and takes two commands each; see §8 `Q19`.

---

## 4. Video In: Watch-Memory

### 4.1 Four ways a video gets in

| Way | When it works | Path |
|---|---|---|
| **`/watch <url> [why]`** in Claude Code | From `SDT-OPS-008` (Sprint 1) | The adapted skill writes the note straight into your vault |
| **Paste or share a link to Jarvis** ("watch this later: <url>") | From `SDT-JRV-011` (Sprint 2); phone share sheet from `SDT-MOB-*` (Sprint 7) | Capture API, type `video_url` → watch queue |
| **Local files** (screen recordings, lecture or meeting recordings you own) | Both of the above | Probed in place, never uploaded |
| **Watch-history import** (optional) | Only if you drop a Google Takeout `watch-history.json` into `private_inputs/` and pick which videos to keep | Never automatic: watching your whole history would cost quota and reveal more than you want |

### 4.2 Three depths (token economy, R18)

| Depth | Default for | What runs | Cost |
|---|---|---|---|
| **Skim** | Everything in the queue | Captions only (no video download), summary by the router (local model → Claude CLI) | Text only: a few thousand tokens for a 10-minute video |
| **Watch** | You ask for it, or Skim finds that the visuals matter (slides, code, a demo) | + scene-change frames, 512 px, **≤ 40 frames** by default | Frames dominate: `claude-watch` measures 80 frames at 512 px at roughly 50–80k image tokens |
| **Deep** | You name a moment, or ask about the hook / editing | + 0–10 s hook microscope, `--start/--end` focus, 1024 px for code and slides | Highest; always focused on a range |

Missing captions: **local Whisper first** (`faster-whisper`, MIT, on the GTX 1650; speed measured in `SDT-RES-010`). Groq or OpenAI Whisper only when you switch it on for that one video, counted against the daily API cap: the audio would leave your machine.

### 4.3 Where it lands

Your `SecondBrain` rules apply ([vendor/SecondBrain/CLAUDE.md](../../vendor/SecondBrain/CLAUDE.md)): capture to `00-inbox/` first; Librarian-L5 files it at 02:00.

```text
private_vault/SecondBrain/                     (git-ignored, never in the public build)
├── 00-inbox/watched/<slug>-YYYY-MM-DD/       new watch notes land here: the note + its hero frames
└── 03-resources/watched/<slug>-YYYY-MM-DD/    after filing:
    ├── <slug>-YYYY-MM-DD.md                   the note (frontmatter + report)
    ├── transcript.md                          timestamped transcript (searchable)
    └── hero-01.webp … hero-06.webp            at most 6 key frames; all other frames are deleted
```

Note frontmatter = SecondBrain's (`title`, `type: resource`, `status`, `tags`, `created`, `updated`) + watch fields (`source_url`, `video_id`, `channel`, `duration_s`, `watched_at`, `intent`, `depth`, `transcript_source`, `hero_frames`). The shape is the `WatchNote` contract (`SDT-DATA-004`, R20).

### 4.4 Remembering it

- **Index:** chunks keep their timestamps and go to the **owner index only** (`SDT-JRV-002`). The public index never sees watch notes unless you promote one (§4.5).
- **Links:** the report's *Entities* and *Concepts* become `[[wiki-links]]`, so `brain.py graph` connects a video on RAG to your `DSW-Local-RAG` island and your RAG notes.
- **One note per video:** keyed by video ID. Watching it again with a new question adds an "Angle: <question>" section instead of a duplicate.
- **Recall:** the Twin answers "what did I learn about X from videos?" with title, minute, and a `youtu.be/<id>?t=<seconds>` link, and says when it found nothing (SecondBrain's recall rule).
- **Morning briefing (07:30):** "3 videos skimmed overnight; 1 looks worth a Watch."

### 4.5 In the world

- **Memory Cinema** (inside the Privacy World, owner only): a screening room where watched videos hang as poster cards; walk up to one to see its TL;DR and key moments, tap a moment to open the video at that minute (`SDT-UI-007`).
- **Learning Log** (Skill Forge, public): only the videos you promote, showing title, link and *your own* takeaway. Never transcripts or frames of other people's videos.
- **Reel-Scout** robot works the queue in the Memory Cinema (§6).

---

## 5. Video Out: the Brag Studio

### 5.1 What gets a video, in order

1. The **12 flagship labs** ([11 §6](11-GITHUB-REPO-INVENTORY.md), after `Q3`).
2. **Sudeep's Digital World itself** at each milestone (`SDT-M1`…`SDT-M7`): a 20-second "what's new" brag, feeding the longer devlog of `SDT-GEN-002` (F-90).
3. **New public repos and releases** that Repo-Gardener detects; Studio-Cam proposes, you choose.

**Never:** private repos, and **forks** (someone else's work; a brag would claim it as yours).

### 5.2 Which brag

- **`/brag-slim` is the default.** It is built for the models we run (Opus 5.5, Sonnet 5.5), needs no Hyperframes and no bundled assets, and keeps every creative law of `/brag`.
- **Full `/brag` only when a video needs narration** (`--voice`, Kokoro through Hyperframes). Then Hyperframes runs at a pinned version, the voice is a preset Kokoro voice, and your cloned voice is never used unless you allow it (`Q14`, `Q16`).
- **Music:** brag-slim composes its own. If one of the bundled ende.app tracks is used, the share copy and `CREDITS.md` carry "Music: Sascha Ende, ende.app (CC BY 4.0)".
- **Sound effects:** reuse the world's own `earshot` pack (`SDT-GEN-003`) so trailers sound like the world.

### 5.3 Where and how it runs

- On your machine, through **Claude CLI headless** (`claude -p`, your subscription quota first, R18, R22), **Sonnet 5.5** tier (mid: creative but bounded; `/brag-slim` supports it by name). Escalate to Opus only after two failed reviews.
- In a throwaway desk: `_desks/studio/<repo>/` holds a **fresh clone of the public repo**. Never this repo's `private_vault/`, never `example_code/`.
- Output to `media/trailers/<repo>/<timestamp>/` (git-ignored). Tools: ffmpeg (installed), Playwright Chromium (already used by `shots`), `uv run --with imageio-ffmpeg` as fallback.
- Budget: Studio-Cam's daily cap (default **2 videos a day**); real cost per video is measured in `SDT-RES-010` before the cap is final.

### 5.4 Gates before you see it

| # | Gate | Fails when |
|---|---|---|
| 1 | `npm run privacy:scan` over `brag-plan.md`, `share-copy.txt` and the composition source (R16, R21) | Emails, keys, private paths, private repo names, canary tokens |
| 2 | **Self-watch:** run the watch pipeline (Deep, it is only 20 s) on `brag.mp4`; the reviewer reads every frame | On-screen secrets, hostnames, real people's data; hook later than 2 s; any line **meant to be read** on screen shorter than ~0.3 s per word (text that is only texture is allowed, as in brag-slim; clarified after SDT-RES-010) |
| 3 | File checks from brag-slim | Frame count ≠ duration × fps; poster not frame 0; wrong size |
| 4 | Licence manifest | Any audio or image without a CC0 / CC BY / MIT / Apache-2.0 / own-work entry |
| 5 | **Your approval tray** (`SDT-JRV-007`): Approve · Re-roll a scene · Change tone · Drop | Nothing is ever published without your tap (R23, R25) |

Gates 1–4 failing trigger at most **2 automatic re-rolls**; after that the item goes to the tray marked "needs you".

### 5.5 Where approved videos live

- **Not in git.** This repo is public and videos are large. Approved MP4s are uploaded (by a script you run) as **GitHub Release assets** on this repo (tag `trailers-YYYY.MM`): free, stable URLs (`Q18`).
- **Posters in git:** `apps/world/public/trailers/<repo>.webp` (640×360, ≤ 120 KB) + `trailers.json` (`TrailerManifest` contract: repo, title, poster, video URL, duration, credits, approved date).
- Posting to YouTube or LinkedIn stays manual, helped by `youtube-agent-skill` and `linkedin-agent-skill` (F-52, F-92).

### 5.6 In the world (performance first)

- Islands with an approved trailer get a small holo-screen. All posters share **one texture atlas** drawn by the existing instanced billboards: **no extra draw call** for 200 posters.
- Only the **nearest** island within ~12 m plays video: one shared `<video>` element and one `VideoTexture` on one screen mesh (**+1 draw call**), muted autoplay with tap-to-unmute (mobile autoplay rules), paused when off-screen or the app is hidden, loaded lazily from the release URL. Low-power mode shows the poster only.
- The 2D `/portfolio` route shows the poster and a `<video controls preload="none">`.
- Studio-Cam stands in its studio by the Nexus; the Agent Office shows a "rendering…" card while it works (`SDT-WLD-007`).

---

## 6. Robots and Schedule

| Robot | Role here | Recipe (Robot Factory, ADR-013) | Where |
|---|---|---|---|
| **Reel-Scout** *(new Operator)* | Works the watch queue, writes watch notes, builds the Hook Library | drone chassis · lens head · hover · antenna mast · **coral** | Memory Cinema (Privacy World) |
| **Studio-Cam** *(existing)* | Gains the Brag Studio | unchanged (tripod legs, camera head, magenta) | Studio by the Nexus |
| **Librarian-L5** *(existing)* | Files watch notes from the inbox, links entities | unchanged | Library |

New lines in the Operator schedule ([13 §4.2](13-ALWAYS-ON-SELF-IMPROVING-AGENT-WORKFORCE.md)):

| Time (Europe/Dublin) | Agent | What it does | Output |
|---|---|---|---|
| 01:00 | Reel-Scout | Skim everything queued since yesterday; suggest which deserve a Watch | Watch notes in `00-inbox/watched/`; list for the briefing |
| On request | Reel-Scout | Watch or Deep a video you name | Note in minutes, while your PC is on |
| On release / milestone tag | Studio-Cam | Brag draft for that repo or milestone | Item in your approval tray |
| Sunday 18:00 | Studio-Cam | (existing devlog draft) + this week's brag if something visible shipped | Drafts in your tray |

---

## 7. The Improvement Loop (inside the fence of ADR-011 / R23)

1. **Learn:** every Watch or Deep note adds its hook pattern (question, contrarian claim, demo-first, in-medias-res …) and pacing numbers to the **Hook Library**, tagged with the channel and why you watched it. Patterns and numbers only, no copied footage or scripts.
2. **Use:** Studio-Cam's `brag-plan.md` names the hook pattern it chose and the pacing band it aims for.
3. **Score:** gate 2 (self-watch) scores the render: hook within 2 s, cuts per minute inside the band, readable text, no privacy hits.
4. **Adjust:** below threshold → re-roll that scene (max 2).
5. **Report:** the Friday Improvement Report shows approval rate, re-rolls per video, cost per video and hook-score trend.
6. **Fence:** changes to Studio-Cam's prompt or the scoring thresholds go through the improvement gate with a 24 h rollback; nothing publishes or posts by itself; the privacy gates can never be relaxed by the loop.

---

## 8. Privacy, Licences, Cost and Owner Questions

| Risk | Rule |
|---|---|
| What you watch is personal | Watch notes are owner-only; public sees only what you promote (Learning Log) |
| Audio leaving the machine | Local Whisper by default; cloud Whisper only per video, when you switch it on (R25) |
| Other creators' content | Transcripts and frames stay in the private vault; never in the public build, never inside a brag video |
| YouTube's Terms of Service restrict downloading videos | Skim reads captions only and downloads no video; Watch and Deep keep a temporary copy for your personal analysis and delete it right after (`Q17`) |
| Brag reading private code | Only public, non-fork repos, fresh clone in an isolated desk; privacy gate 1 + self-watch gate 2 |
| Your face or cloned voice in videos | Not used unless you allow it (`Q14`, `Q16`) |
| Supply chain | `yt-dlp` and Hyperframes run at pinned versions through `uvx` / `npx`; agents never install plugins globally or add hooks to your user settings |
| Licences | `claude-watch` and `brag` MIT (credit Taoufik + Bradley Bonanno; latent-spaces); ende.app music CC BY 4.0 (credit line); Hyperframes Apache-2.0; all listed in `CREDITS.md` when copied (R19, R24) |
| Cost | Skim by default; ≤ 40 frames for Watch; Studio-Cam 2 videos a day; Claude CLI quota before any API key (R18) |

**Owner questions** (defaults apply until you answer, on the board):

| # | Question | Default |
|---|---|---|
| Q16 | May Studio-Cam put your face (avatar or photos) or cloned voice in auto-made videos? | No: robots, UI and text only |
| Q17 | For YouTube videos in the queue: captions only, or also download a temporary copy for frames? | Captions only; frames only when you ask for that video |
| Q18 | Where do approved videos live? | GitHub Release assets on this repo; YouTube posting stays manual |
| Q19 | Also install `/watch` and `/brag` as Claude Code plugins for **all** your projects (outside this repo)? | No: project-scoped copies here. To do it yourself: `/plugin marketplace add taoufik123-collab/claude-watch`, `/plugin install watch@claude-watch`, `/plugin marketplace add latent-spaces/brag`, `/plugin install brag@brag` |

---

## 9. Tasks

| ID | Agent (tier) | Depends | Pts | Disjoint `touches` | What, and "Done when" |
|---|---|---|---:|---|---|
| **`SDT-OPS-008`** | `claude` (high: decides where data goes) | `SDT-OPS-003` | 2 | `.claude/skills/watch/`, `.claude/skills/brag-slim/`, `tools/skills/`, `.gitignore` | Project-scoped install of adapted `watch` and `brag-slim` ([brief](briefs/SDT-OPS-008.md)). **Done when:** `/watch` on a public video writes a note into `private_vault/SecondBrain/00-inbox/watched/`; `/brag-slim` refuses a fork and a private repo; no cloud upload without the flag; pre-commit and privacy scan pass |
| **`SDT-RES-010`** | `sonnet` (mid) | `SDT-OPS-008` | 2 | `docs/research/RES-010-video-in-out.md` | Measure both pipelines on this PC ([brief](briefs/SDT-RES-010.md)). **Done when:** time, tokens and file sizes for Skim / Watch / Deep on 3 public videos; local Whisper speed on the GTX 1650; one brag-slim video of a small public original repo with cost; go / no-go per piece |
| **`SDT-DATA-004`** | `claude` (high: contracts) | `SDT-DATA-001` | 2 | `packages/world-data/schema/video/` | `WatchNote`, `HookPattern`, `TrailerManifest` schemas + generated Zod / Pydantic + fixtures. **Done when:** fixtures validate in both languages |
| **`SDT-JRV-011`** | `claude` (high) | `SDT-JRV-002`, `SDT-DATA-004`, `SDT-RES-010` | 5 | `services/jarvis-core/app/video/` | Video Memory service: ported pipeline (credited), `Transcriber` (captions → local Whisper → cloud only per-video flag + budget), Skim / Watch / Deep, queue + capture type `video_url`, vault writer, owner-index chunks with timestamps, dedupe, optional Takeout import. **Done when:** offline pytest (VTT fixtures + clips made with `ffmpeg testsrc`) writes valid notes; 10-question recall eval cites correct timestamps; a network-mock test proves no audio upload without the flag; the public index cannot return a watch note |
| **`SDT-GEN-004`** | `sonnet` (mid) | `SDT-OPS-008`, `SDT-RES-010`, `SDT-REPO-001`, `SDT-DATA-004` | 3 | `tools/brag-studio/` | Brag Studio runner: picks public non-fork repos, fresh clone in `_desks/studio/`, headless `/brag-slim`, gates 1–4, poster to WebP, owner-run release upload script. **Done when:** a fixture public repo yields `brag.mp4` + poster + `share-copy.txt` passing all gates; a fork and a private repo are refused |
| **`SDT-QA-007`** | `sonnet` (mid) | `SDT-JRV-011`, `SDT-GEN-004` | 2 | `services/jarvis-core/tests/test_video_privacy.py`, `tools/brag-studio/tests/` | Guard tests: no upload without flag, refusal of forks / private repos, planted secret in a fixture UI caught by gate 1 or 2, poster size cap. **Done when:** all green in CI |
| **`SDT-GEN-005`** | `sonnet` (mid) | `SDT-GEN-004`, `Q3` | 3 | `apps/world/public/trailers/` | First trailers: 12 flagship labs + the `SDT-M1` world brag. **Done when:** 13 items in the approval tray; approved ones have posters + `trailers.json` committed and MP4s on the release |
| **`SDT-WLD-010`** | `claude` (high) | `SDT-WLD-004`, `SDT-DATA-004` | 3 | `apps/world/src/world/trailers/` | Island holo-screens (§5.6). **Done when:** shots show posters on all trailer islands with draw calls ≤ baseline + 1; the nearest island plays at 390×844; low-power shows posters only |
| **`SDT-JRV-012`** | `claude` (high) | `SDT-JRV-007`, `SDT-JRV-011`, `SDT-GEN-004` | 3 | `services/jarvis-core/app/agents/reel_scout/`, `services/jarvis-core/app/agents/studio/` | Reel-Scout schedule, Studio-Cam Brag Studio job, Hook Library, self-watch loop, tray items, budgets. **Done when:** on fixtures a queued URL becomes a note before the briefing; a release event becomes a tray item; publishing without approval is blocked |
| **`SDT-UI-007`** | `sonnet` (mid) | `SDT-JRV-011`, `SDT-UI-001` | 3 | `apps/world/src/hud/memory-cinema/` | Memory Cinema + Learning Log panels (3D HUD and 2D). **Done when:** E2E at 3 viewports; visitor mode shows promoted items only |
| **`SDT-OWN-004`** | `owner` | — | — | — | Answer `Q16`–`Q19`; optionally drop a Takeout `watch-history.json` into `private_inputs/`. **Done when:** answered on the board |

Sprint placement: `OPS-008`, `RES-010`, `DATA-004` in Sprint 1 (you can use `/watch` within days); `JRV-011` in Sprint 2; `GEN-004`, `QA-007`, `GEN-005`, `WLD-010` in Sprint 4; `JRV-012`, `UI-007` in Sprint 6.
