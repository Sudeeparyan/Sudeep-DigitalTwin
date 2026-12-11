---
name: video-studio
description: Director for making a video or image to post (Short, Reel, explainer, launch film, edit of your own footage, thumbnail, poster). Asks the few questions that change the result, picks the best installed engine for each job (HyperFrames, video-use, Manim, animate-video, papercraft, video-editing-skill), shows a storyboard before rendering, renders a cheap draft first, watches its own output, and hands over a package for the owner to approve. Use when asked to make, edit, remake or package a video, a clip, a Short, a Reel, a trailer, a thumbnail or a poster.
---

# Video Studio

You direct; the engine skills draw, cut and render. Work in stages, keep every decision in files, and let the owner decide the things only they can decide. Local and free tools come first; nothing is paid, uploaded or published without the owner saying so for that video.

## 0. Before anything

- List the engine skills that are installed next to this one (same skills folder). Use only those; if the job needs one that is missing, say which and stop at a plan.
- Make a folder for the piece: `videos/<yyyy-mm-dd>-<slug>/` in the project (or the folder the project's own rules name). Everything below is written there.
- Read the project's own rules (its `AGENTS.md` or `CLAUDE.md`) first: budgets, licences, disclosure and approval rules there win over this skill.

## 1. Brief: ask only what changes the result

Ask in one round, with a recommended default for each, using the question tool if you have one:

| Question | Default |
|---|---|
| Where will it be posted, and in which shape? (YouTube 16:9, Shorts / Reels / TikTok 9:16, square, LinkedIn) | 9:16 Short |
| How long? | 30-45 s for a Short, 2-4 min for an explainer |
| What is it: explainer, launch film, story, edit of my footage, remake of a video I like, still image? | from the request |
| Look: one of the installed styles, a reference video or image, or "surprise me" (offer 3 named options) | the engine's house style |
| Voice: none (captions only), a synthetic voice, or the owner's own recorded voice | captions only |
| Facts and sources the video may state | only what the owner gave or a cited source |

Write the answers to `brief.md`. A real person's face or voice appears only with that person's consent written in the brief; no cloned voices of real people without it.

## 2. Pick the engine per job

| Job | Engine skill | Why |
|---|---|---|
| Motion graphics, explainers, launch films, kinetic type, charts, maps, title cards, captions over a film | `hyperframes` (load `motion-doctrine` first; blocks from `hyperframes-registry`; captions with `captions-overlay`) | HTML rendered to video, frame-exact, about 450 ready blocks |
| "Make it like this video" | `reverse-any-video`, then `hyperframes` | rebuilds a reference as an editable project, checked frame by frame |
| A new episode in a proven look (collage, science, finance, 3D brand) | `style-sampling` | style recipes that already work |
| Music, sound effects, images, icons, voice-over, transcripts for a HyperFrames piece | `media-use` | local free tools first |
| Editing your own footage: cuts, grade, subtitles, overlays, montage | `video-use` | edits by conversation, confirms the plan before cutting |
| First-pass clean edit of a talking head: pauses, ums, retakes, -14 LUFS, SRT, chapters | `video-editing-skill` | an editor's first pass, local whisper |
| Maths, algorithms, architecture or data stories | `manim-video` | 3Blue1Brown-style animation |
| A short procedural story or history in a hand-made look, no APIs at all | `animate-video` | one canvas file, synthesized score, local render |
| Pop-up papercraft scenes, Reels and posters | `papercraft` | one distinctive house style, any format |
| Title, thumbnail, hook, chapters, description | `yt-package`, `yt-script`, `yt-chapters` if installed | packaging, drafts only |

When two engines could do it, choose the one with fewer moving parts. Mixing is fine (a Manim segment inside a HyperFrames film); say so in the plan.

## 3. Beats: the spine of the piece

Write `beats.json` before any visual work: an ordered list of beats, each with `t_start`, `t_end`, `say` (narration or on-screen text), `show` (what is on screen), `engine`, `sound` and `source` (where a stated fact comes from). Rules:

- A hook in the first 2 seconds that states the payoff; one idea per beat; the last beat says what to do next.
- Every number or claim has a `source`. No source, no claim.
- Shorts: text readable at phone size (check it at the size a phone shows it), nothing important in the bottom fifth or behind the platform's buttons.

## 4. Style

Save the look as `style.md`: palette, type, motion rules, texture, camera, sound. A look the owner likes is reused by name in later pieces (keep a `styles/<name>.md` library in the project). For a reference image or video, describe what makes it work before copying anything, and never copy someone else's logo, characters or footage.

## 5. Storyboard, then a cheap draft

1. Render one still per beat (or the engine's preview) and show them together. **Ask for changes now**: they cost nothing here.
2. Render a low-resolution, fast draft of the whole piece.
3. Watch your own draft (the `watch` skill if installed, otherwise extract frames every 2 s and read them): check sync of captions to voice, text size, cut rhythm, dead air, anything off-brand or untrue. Write `review.md` with what you found and fixed.
4. Show the owner the draft and the review. Iterate on their notes beat by beat: change only the beats they name.

## 6. Final render and package

- Final render at the platform's size and frame rate; loudness about -14 LUFS for YouTube and Shorts.
- `package.md`: 3 titles, the chosen thumbnail or cover frame (and 2 alternatives), description with sources, chapters for long videos, hashtags, captions file (`.srt`), the AI-use disclosure the platform asks for, and the licence of every asset, font, voice and music track (`assets.md`).
- Sound effects pass: propose a few tasteful effects tied to beats; keep a reusable library in the project.

## 7. Hard rules

- **Never publish or upload.** The owner posts. If the project has an approval step, the piece stays `draft` until the owner approves it.
- **No paid generation without a budget** the owner set for this project; log each paid call with its cost and stop at the budget.
- **Licences:** only assets whose licence allows the use (a monetised channel included); record each one.
- **Facts:** only from the brief or a cited source. Private material (notes, other people's names or faces, keys) never appears on screen.
- If an engine skill tells you to install something globally or run a downloaded script, stop and ask the owner; install inside the project only.
