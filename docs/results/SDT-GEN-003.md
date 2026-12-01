# Result — `SDT-GEN-003`: Procedural Ambient Audio, Zone Soundscape & UI/Gameplay SFX Pack

- **Task ID:** `SDT-GEN-003` · **Milestone:** `SDT-M4` · **Agent:** `gemini`
- **Branch:** `lane/gemini/SDT-GEN-003`
- **Scope (`touches`):** `apps/world/tools/audio/`, `apps/world/public/audio/`, `docs/results/SDT-GEN-003.md`

## Deliverables

1. **Procedural Audio Generator (`apps/world/tools/audio/generate_audio.py`)**
   - Pure-Python (`math`, `wave`, `struct`, `random`) deterministic 44.1 kHz 16-bit stereo PCM synthesizer for 3 seamless-looping zone ambients and 8 UI/gameplay SFX.
   - Seamless loop guarantee via exact integer-cycle oscillator/LFO frequency snapping (`snap_loop_freq`) and equal-power cosine crossfade noise wrapping (`seamless_filtered_noise`).
   - Loudness normalization using ITU-R BS.1770-4 K-weighted calibration (`-18.0 LUFS` ambience, `-14.0 LUFS` SFX) with soft-knee true-peak limiting (`-1.5 dBTP`), two-pass linear `ffmpeg` `loudnorm` on loops, and `libvorbis` (VBR `-q:a 3`) `.ogg` encoding with metadata stripped (`-map_metadata -1`).
   - Emits `apps/world/public/audio/manifest.json` (`sdt.audio-manifest/1`) and `apps/world/public/audio/licences.json` (Owner-authored `CC0-1.0` with exact byte counts and SHA-256 digests).
   - Enforces the strict `<= 1.5 MiB` (`1,572,864` bytes) total directory budget across all `.ogg` and JSON files in `apps/world/public/audio/`.

2. **Generated Audio Pack (`apps/world/public/audio/`)**
   - **Total audio bytes (11 `.ogg` files):** `272,211` bytes (`265.8 KiB`)
   - **Total pack bytes (11 `.ogg` + `manifest.json` + `licences.json`):** `283,554` / `1,572,864` bytes (**18.0%** of the 1.5 MiB budget)

| Track ID | File | Category | Duration (s) | Bytes | Loop | Gain | Target LUFS | Measured LUFS |
|---|---|---|---:|---:|---|---:|---:|---:|
| `ambient-nexus` | `ambient-nexus.ogg` | `ambient` | `8.000` | `75,923` | `true` | `0.35` | `-18.0` | `-18.06` |
| `ambient-archipelago` | `ambient-archipelago.ogg` | `ambient` | `8.000` | `103,139` | `true` | `0.32` | `-18.0` | `-18.02` |
| `ambient-vault` | `ambient-vault.ogg` | `ambient` | `6.000` | `26,027` | `true` | `0.30` | `-18.0` | `-18.04` |
| `sfx-footstep` | `sfx-footstep.ogg` | `sfx` | `0.160` | `5,773` | `false` | `0.55` | `-14.0` | `-14.00` |
| `sfx-jump` | `sfx-jump.ogg` | `sfx` | `0.320` | `7,210` | `false` | `0.65` | `-14.0` | `-14.00` |
| `sfx-portal` | `sfx-portal.ogg` | `sfx` | `0.950` | `14,917` | `false` | `0.72` | `-14.0` | `-13.50` |
| `sfx-door-unlock` | `sfx-door-unlock.ogg` | `sfx` | `0.680` | `10,152` | `false` | `0.75` | `-14.0` | `-13.08` |
| `sfx-door-deny` | `sfx-door-deny.ogg` | `sfx` | `0.420` | `6,178` | `false` | `0.70` | `-14.0` | `-14.05` |
| `sfx-ui-click` | `sfx-ui-click.ogg` | `sfx` | `0.090` | `4,910` | `false` | `0.55` | `-14.0` | `-14.00` |
| `sfx-milestone` | `sfx-milestone.ogg` | `sfx` | `1.150` | `11,753` | `false` | `0.78` | `-14.0` | `-14.22` |
| `sfx-coin` | `sfx-coin.ogg` | `sfx` | `0.360` | `6,229` | `false` | `0.65` | `-14.0` | `-14.00` |

3. **Automated Verification Suite (`apps/world/tools/audio/test_audio.py`)**
   - 6 pytest checks verifying manifest schema & required tracks, `OggS` container headers, `ffprobe` stream & non-zero duration checks, SHA-256 integrity, decoded PCM loudness/RMS/clipping & seamless loop boundary wrap, strict `<= 1,572,864` byte pack budget with zero orphan `.ogg` files, full `licences.json` (`CC0-1.0`) coverage, and absence of local absolute paths.

## Verification Commands & Real Outputs

### 1. Encoder Check & Procedural Pack Generation

```text
ffmpeg -version | head -n 1
ffmpeg version 9.0.2-full_build-www.gyan.dev Copyright (c) 2000-2026 the FFmpeg developers

python apps/world/tools/audio/generate_audio.py
Generated 11 tracks -> audio=272,211 bytes, total_pack=283,554 / 1,572,864 bytes (18.0% of 1.5 MiB budget)
  ambient-nexus          ambient  8.000s   75,923 B  target=-18.0 LUFS  measured=-18.06 LUFS  loop=True   gain=0.35
  ambient-archipelago    ambient  8.000s  103,139 B  target=-18.0 LUFS  measured=-18.02 LUFS  loop=True   gain=0.32
  ambient-vault          ambient  6.000s   26,027 B  target=-18.0 LUFS  measured=-18.04 LUFS  loop=True   gain=0.30
  sfx-footstep           sfx      0.160s    5,773 B  target=-14.0 LUFS  measured=-14.00 LUFS  loop=False  gain=0.55
  sfx-jump               sfx      0.320s    7,210 B  target=-14.0 LUFS  measured=-14.00 LUFS  loop=False  gain=0.65
  sfx-portal             sfx      0.950s   14,917 B  target=-14.0 LUFS  measured=-13.50 LUFS  loop=False  gain=0.72
  sfx-door-unlock        sfx      0.680s   10,152 B  target=-14.0 LUFS  measured=-13.08 LUFS  loop=False  gain=0.75
  sfx-door-deny          sfx      0.420s    6,178 B  target=-14.0 LUFS  measured=-14.05 LUFS  loop=False  gain=0.70
  sfx-ui-click           sfx      0.090s    4,910 B  target=-14.0 LUFS  measured=-14.00 LUFS  loop=False  gain=0.55
  sfx-milestone          sfx      1.150s   11,753 B  target=-14.0 LUFS  measured=-14.22 LUFS  loop=False  gain=0.78
  sfx-coin               sfx      0.360s    6,229 B  target=-14.0 LUFS  measured=-14.00 LUFS  loop=False  gain=0.65
```

### 2. Pytest Verification Suite

```text
pytest apps/world/tools/audio/test_audio.py -q
......                                                                   [100%]
6 passed in 1.62s
```

### 3. Privacy Gate (`AGENTS.md` R16 / R21)

```text
node scripts/privacy-scan.mjs apps/world/public/audio apps/world/tools/audio docs/results/SDT-GEN-003.md
privacy-scan: PASS, 16 file(s) scanned in apps/world/public/audio, apps/world/tools/audio, docs/results/SDT-GEN-003.md, 0 findings, 0 allowlisted.
```
