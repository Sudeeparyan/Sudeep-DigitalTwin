#!/usr/bin/env python3
"""Procedural ambient & SFX audio pack generator for Sudeep-DigitalTwin (SDT-GEN-003).

Synthesizes deterministic, clean, seamless-looping ambient soundscapes and UI/gameplay
SFX in pure Python (math, wave, struct), loudness-normalizes them (-18 LUFS ambience,
-14 LUFS SFX), encodes them to Ogg Vorbis (.ogg) via ffmpeg, and writes:
  - apps/world/public/audio/*.ogg
  - apps/world/public/audio/manifest.json
  - apps/world/public/audio/licences.json

Strict total directory budget: <= 1.5 MB (1,572,864 bytes) across all files in
apps/world/public/audio/.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
import shutil
import struct
import subprocess
import tempfile
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

SAMPLE_RATE = 44100
CHANNELS = 2
SAMPLE_WIDTH = 2  # 16-bit signed PCM
MAX_PACK_BYTES = 1_572_864  # 1.5 MiB strict budget
AMBIENT_TARGET_LUFS = -18.0
SFX_TARGET_LUFS = -14.0
TRUE_PEAK_CEILING_DB = -1.5
TRUE_PEAK_CEILING_LIN = 10.0 ** (TRUE_PEAK_CEILING_DB / 20.0)
OGG_QUALITY = "3"  # libvorbis VBR ~112 kbps stereo: crisp quality, compact footprint

REPO_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_OUT_DIR = REPO_ROOT / "apps" / "world" / "public" / "audio"

TWO_PI = 2.0 * math.pi


@dataclass(frozen=True)
class TrackSpec:
    track_id: str
    filename: str
    title: str
    description: str
    category: str  # "ambient" | "sfx"
    duration_s: float
    loop: bool
    gain: float
    target_lufs: float
    seed: int
    synth: Callable[[int, random.Random], tuple[list[float], list[float]]]


# ---------------------------------------------------------------------------
# Pure-Python DSP helpers
# ---------------------------------------------------------------------------


def snap_loop_freq(target_hz: float, duration_s: float) -> float:
    """Snap frequency to an exact integer cycle count over duration_s for seamless loops."""
    cycles = max(1, round(target_hz * duration_s))
    return cycles / duration_s


def clamp(val: float, lo: float = -1.0, hi: float = 1.0) -> float:
    if val < lo:
        return lo
    if val > hi:
        return hi
    return val


def biquad_filter(
    samples: Sequence[float],
    b0: float,
    b1: float,
    b2: float,
    a1: float,
    a2: float,
) -> list[float]:
    """Direct Form II Transposed biquad filter."""
    out = [0.0] * len(samples)
    z1 = 0.0
    z2 = 0.0
    for i, x in enumerate(samples):
        y = b0 * x + z1
        z1 = b1 * x - a1 * y + z2
        z2 = b2 * x - a2 * y
        out[i] = y
    return out


def lowpass_coeffs(fc: float, q: float = 0.70710678, fs: float = SAMPLE_RATE) -> tuple[float, float, float, float, float]:
    w0 = TWO_PI * fc / fs
    cw = math.cos(w0)
    alpha = math.sin(w0) / (2.0 * q)
    a0 = 1.0 + alpha
    b0 = ((1.0 - cw) * 0.5) / a0
    b1 = (1.0 - cw) / a0
    b2 = b0
    a1 = (-2.0 * cw) / a0
    a2 = (1.0 - alpha) / a0
    return b0, b1, b2, a1, a2


def bandpass_coeffs(fc: float, q: float = 1.2, fs: float = SAMPLE_RATE) -> tuple[float, float, float, float, float]:
    w0 = TWO_PI * fc / fs
    cw = math.cos(w0)
    alpha = math.sin(w0) / (2.0 * q)
    a0 = 1.0 + alpha
    b0 = alpha / a0
    b1 = 0.0
    b2 = -alpha / a0
    a1 = (-2.0 * cw) / a0
    a2 = (1.0 - alpha) / a0
    return b0, b1, b2, a1, a2


def highpass_coeffs(fc: float, q: float = 0.70710678, fs: float = SAMPLE_RATE) -> tuple[float, float, float, float, float]:
    w0 = TWO_PI * fc / fs
    cw = math.cos(w0)
    alpha = math.sin(w0) / (2.0 * q)
    a0 = 1.0 + alpha
    b0 = ((1.0 + cw) * 0.5) / a0
    b1 = (-(1.0 + cw)) / a0
    b2 = b0
    a1 = (-2.0 * cw) / a0
    a2 = (1.0 - alpha) / a0
    return b0, b1, b2, a1, a2


def seamless_filtered_noise(
    n_samples: int,
    rng: random.Random,
    coeffs: tuple[float, float, float, float, float],
    passes: int = 2,
) -> list[float]:
    """Generate band-limited noise wrapped seamlessly via equal-power crossfade."""
    warmup = SAMPLE_RATE // 2
    xfade = min(SAMPLE_RATE, n_samples // 4)
    total = warmup + n_samples + xfade
    buf = [rng.uniform(-1.0, 1.0) for _ in range(total)]
    for _ in range(passes):
        buf = biquad_filter(buf, *coeffs)
    body = buf[warmup : warmup + n_samples]
    tail = buf[warmup + n_samples : warmup + n_samples + xfade]
    for i in range(xfade):
        frac = i / xfade
        fade_in = math.sin(frac * math.pi * 0.5)
        fade_out = math.cos(frac * math.pi * 0.5)
        body[i] = body[i] * fade_in + tail[i] * fade_out
    return body


def k_weight_filter(samples: Sequence[float]) -> list[float]:
    """ITU-R BS.1770-4 K-weighting at 44,100 Hz (high-shelf + RLB high-pass)."""
    # Exact bilinear-transformed BS.1770-4 coefficients for fs = 44100 Hz
    # Stage 1: acoustic head high-shelf (+4 dB above ~1.68 kHz)
    s1 = biquad_filter(
        samples,
        1.5308412300503478,
        -2.6509799951547297,
        1.1690790799215869,
        -1.6636551132560204,
        0.7125954280732254,
    )
    # Stage 2: RLB high-pass (~38 Hz)
    return biquad_filter(
        s1,
        0.9961653599440129,
        -1.9923307198880258,
        0.9961653599440129,
        -1.9923189870281570,
        0.9923424527478946,
    )


def estimate_k_lufs(left: Sequence[float], right: Sequence[float], active_only: bool = False) -> float:
    """Compute ITU-R BS.1770-4 K-weighted loudness in LUFS (stereo sum)."""
    kl = k_weight_filter(left)
    kr = k_weight_filter(right)
    energies = [a * a + b * b for a, b in zip(kl, kr)]
    if not energies:
        return -70.0
    if active_only:
        peak_e = max(energies)
        if peak_e <= 1e-12:
            return -70.0
        # Gate to active region within -24 dB of peak instantaneous energy
        gate = peak_e * (10.0 ** (-24.0 / 10.0))
        active = [e for e in energies if e >= gate]
        mean_e = sum(active) / len(active) if active else sum(energies) / len(energies)
    else:
        mean_e = sum(energies) / len(energies)
    if mean_e <= 1e-12:
        return -70.0
    return -0.691 + 10.0 * math.log10(mean_e)


def soft_limit(sample: float, ceiling: float = TRUE_PEAK_CEILING_LIN) -> float:
    """Smooth cubic/tanh soft limiter preserving headroom up to ceiling."""
    knee = ceiling * 0.85
    mag = abs(sample)
    if mag <= knee:
        return sample
    excess = (mag - knee) / max(1e-9, ceiling - knee)
    limited = knee + (ceiling - knee) * math.tanh(excess)
    return math.copysign(limited, sample)


def normalize_stereo(
    left: list[float],
    right: list[float],
    target_lufs: float,
    active_only: bool = False,
) -> tuple[list[float], list[float], float]:
    """Normalize stereo buffers to target LUFS with soft-knee true-peak protection."""
    current = estimate_k_lufs(left, right, active_only=active_only)
    gain = 10.0 ** ((target_lufs - current) / 20.0)
    out_l = [soft_limit(s * gain) for s in left]
    out_r = [soft_limit(s * gain) for s in right]
    # Second fine pass if soft limiting reduced integrated loudness slightly
    after = estimate_k_lufs(out_l, out_r, active_only=active_only)
    if abs(target_lufs - after) > 0.25:
        peak = max(max(abs(s) for s in out_l), max(abs(s) for s in out_r), 1e-9)
        needed = 10.0 ** ((target_lufs - after) / 20.0)
        safe_gain = min(needed, TRUE_PEAK_CEILING_LIN / peak)
        out_l = [clamp(s * safe_gain, -TRUE_PEAK_CEILING_LIN, TRUE_PEAK_CEILING_LIN) for s in out_l]
        out_r = [clamp(s * safe_gain, -TRUE_PEAK_CEILING_LIN, TRUE_PEAK_CEILING_LIN) for s in out_r]
        after = estimate_k_lufs(out_l, out_r, active_only=active_only)
    return out_l, out_r, after


def remove_dc(samples: list[float]) -> list[float]:
    if not samples:
        return samples
    mean = sum(samples) / len(samples)
    return [s - mean for s in samples]


def apply_edge_fades(samples: list[float], fade_in_s: float = 0.003, fade_out_s: float = 0.015) -> list[float]:
    """Ensure click-free start and end on non-looping SFX."""
    n = len(samples)
    fi = min(n // 2, max(1, int(fade_in_s * SAMPLE_RATE)))
    fo = min(n // 2, max(1, int(fade_out_s * SAMPLE_RATE)))
    out = list(samples)
    for i in range(fi):
        out[i] *= 0.5 * (1.0 - math.cos(math.pi * i / fi))
    for i in range(fo):
        idx = n - 1 - i
        out[idx] *= 0.5 * (1.0 - math.cos(math.pi * i / fo))
    return out


# ---------------------------------------------------------------------------
# Procedural synthesizers (11 tracks)
# ---------------------------------------------------------------------------


def synth_ambient_nexus(n: int, rng: random.Random) -> tuple[list[float], list[float]]:
    """Calm warm Dmaj9 synth pad drone, 8.0s seamless loop."""
    dur = n / SAMPLE_RATE
    # Exact loop-locked chord partials (D2, A2, D3, F#3, A3, E4, A4)
    voices = [
        (73.42, 0.28, 0.125, -0.15, 0.0),
        (110.00, 0.22, 0.250, 0.18, 0.7),
        (146.83, 0.20, 0.125, -0.25, 1.4),
        (185.00, 0.14, 0.250, 0.30, 2.1),
        (220.00, 0.13, 0.375, -0.32, 0.4),
        (329.63, 0.08, 0.250, 0.40, 1.9),
        (440.00, 0.045, 0.125, -0.35, 3.0),
    ]
    snapped = [
        (
            snap_loop_freq(f, dur),
            snap_loop_freq(f + 0.125, dur),
            amp,
            snap_loop_freq(lfo, dur),
            pan,
            phase,
        )
        for f, amp, lfo, pan, phase in voices
    ]

    air_l = seamless_filtered_noise(n, rng, bandpass_coeffs(340.0, q=1.1), passes=2)
    air_r = seamless_filtered_noise(n, rng, bandpass_coeffs(390.0, q=1.1), passes=2)

    left = [0.0] * n
    right = [0.0] * n
    breath_hz = snap_loop_freq(0.125, dur)

    for i in range(n):
        t = i / SAMPLE_RATE
        breath = 0.86 + 0.14 * math.sin(TWO_PI * breath_hz * t)
        sl = air_l[i] * 0.055 * breath
        sr = air_r[i] * 0.055 * breath
        for f_a, f_b, amp, lfo_hz, pan, ph in snapped:
            mod = 0.78 + 0.22 * math.sin(TWO_PI * lfo_hz * t + ph)
            osc_l = math.sin(TWO_PI * f_a * t + ph) + 0.20 * math.sin(TWO_PI * (2.0 * f_a) * t + ph)
            osc_r = math.sin(TWO_PI * f_b * t + ph + 0.3) + 0.20 * math.sin(TWO_PI * (2.0 * f_b) * t + ph + 0.3)
            g_l = math.cos((pan + 1.0) * 0.25 * math.pi)
            g_r = math.sin((pan + 1.0) * 0.25 * math.pi)
            val_l = osc_l * amp * mod * breath
            val_r = osc_r * amp * mod * breath
            sl += val_l * g_l + val_r * (1.0 - g_l) * 0.35
            sr += val_r * g_r + val_l * (1.0 - g_r) * 0.35
        left[i] = sl
        right[i] = sr

    return remove_dc(left), remove_dc(right)


def synth_ambient_archipelago(n: int, rng: random.Random) -> tuple[list[float], list[float]]:
    """Airy sky-wind shimmer loop for Floating GitHub Archipelago, 8.0s seamless."""
    dur = n / SAMPLE_RATE
    wind_lo_l = seamless_filtered_noise(n, rng, bandpass_coeffs(280.0, q=1.4), passes=2)
    wind_lo_r = seamless_filtered_noise(n, rng, bandpass_coeffs(310.0, q=1.4), passes=2)
    wind_hi_l = seamless_filtered_noise(n, rng, bandpass_coeffs(1150.0, q=1.8), passes=2)
    wind_hi_r = seamless_filtered_noise(n, rng, bandpass_coeffs(1280.0, q=1.8), passes=2)

    shimmer_notes = [
        (293.66, 0.09, 0.125, -0.45, 0.2),  # D4
        (440.00, 0.08, 0.250, 0.40, 1.1),   # A4
        (493.88, 0.06, 0.250, -0.30, 2.4),  # B4
        (587.33, 0.055, 0.375, 0.50, 3.6),  # D5
        (659.25, 0.045, 0.250, -0.50, 4.9), # E5
        (739.99, 0.035, 0.125, 0.35, 0.8),  # F#5
    ]
    snapped = [
        (snap_loop_freq(f, dur), amp, snap_loop_freq(lfo, dur), pan, ph)
        for f, amp, lfo, pan, ph in shimmer_notes
    ]
    gust_l_hz = snap_loop_freq(0.25, dur)
    gust_r_hz = snap_loop_freq(0.125, dur)

    left = [0.0] * n
    right = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        gust_l = 0.70 + 0.30 * math.sin(TWO_PI * gust_l_hz * t)
        gust_r = 0.70 + 0.30 * math.sin(TWO_PI * gust_r_hz * t + 1.57)
        sl = wind_lo_l[i] * 0.28 * gust_l + wind_hi_l[i] * 0.14 * gust_r
        sr = wind_lo_r[i] * 0.28 * gust_r + wind_hi_r[i] * 0.14 * gust_l
        for f, amp, lfo_hz, pan, ph in snapped:
            env = 0.5 + 0.5 * math.sin(TWO_PI * lfo_hz * t + ph)
            env *= env
            tone = math.sin(TWO_PI * f * t + ph)
            g_l = math.cos((pan + 1.0) * 0.25 * math.pi)
            g_r = math.sin((pan + 1.0) * 0.25 * math.pi)
            sl += tone * amp * env * g_l
            sr += tone * amp * env * g_r
        left[i] = sl
        right[i] = sr

    return remove_dc(left), remove_dc(right)


def synth_ambient_vault(n: int, rng: random.Random) -> tuple[list[float], list[float]]:
    """Subtle low biometric sanctuary hum, 6.0s seamless loop."""
    dur = n / SAMPLE_RATE
    f_sub = snap_loop_freq(65.41, dur)    # C2
    f_fifth = snap_loop_freq(98.00, dur)  # G2
    f_oct = snap_loop_freq(130.81, dur)   # C3
    f_glass = snap_loop_freq(392.00, dur) # G4
    pulse_hz = snap_loop_freq(1.0 / 3.0, dur)  # 2 cycles per 6s
    drift_hz = snap_loop_freq(1.0 / 6.0, dur)  # 1 cycle per 6s

    room_l = seamless_filtered_noise(n, rng, lowpass_coeffs(240.0, q=0.8), passes=2)
    room_r = seamless_filtered_noise(n, rng, lowpass_coeffs(260.0, q=0.8), passes=2)

    left = [0.0] * n
    right = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        pulse = 0.82 + 0.18 * math.sin(TWO_PI * pulse_hz * t)
        pan_shift = 0.25 * math.sin(TWO_PI * drift_hz * t)
        base = (
            0.34 * math.sin(TWO_PI * f_sub * t)
            + 0.20 * math.sin(TWO_PI * f_fifth * t + 0.4)
            + 0.12 * math.sin(TWO_PI * f_oct * t + 1.1)
        ) * pulse
        glass_env = 0.4 + 0.6 * (0.5 + 0.5 * math.sin(TWO_PI * drift_hz * t + 0.8)) ** 2
        glass_l = 0.045 * glass_env * math.sin(TWO_PI * f_glass * t)
        glass_r = 0.045 * glass_env * math.sin(TWO_PI * snap_loop_freq(f_glass + 1.0 / 6.0, dur) * t + 0.5)
        left[i] = base * (1.0 - pan_shift * 0.2) + glass_l + room_l[i] * 0.09
        right[i] = base * (1.0 + pan_shift * 0.2) + glass_r + room_r[i] * 0.09

    return remove_dc(left), remove_dc(right)


def synth_sfx_footstep(n: int, rng: random.Random) -> tuple[list[float], list[float]]:
    """Crisp soft glass/composite floor footstep tap (0.16s)."""
    noise = [rng.uniform(-1.0, 1.0) for _ in range(n)]
    tap_hi = biquad_filter(noise, *bandpass_coeffs(1650.0, q=1.8))
    sole_mid = biquad_filter(noise, *bandpass_coeffs(520.0, q=1.2))

    left = [0.0] * n
    right = [0.0] * n
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        # Pitch-dropping soft heel impact
        freq = 64.0 + 115.0 * math.exp(-t * 48.0)
        phase += TWO_PI * freq / SAMPLE_RATE
        thud = math.sin(phase) * math.exp(-t * 36.0) * 0.62
        click = tap_hi[i] * math.exp(-t * 85.0) * 0.48
        scuff = sole_mid[i] * math.exp(-max(0.0, t - 0.008) * 42.0) * (1.0 if t >= 0.005 else t / 0.005) * 0.34
        val = thud + click + scuff
        left[i] = val * 0.98
        right[i] = val * 1.02
    return apply_edge_fades(left, 0.002, 0.015), apply_edge_fades(right, 0.002, 0.015)


def synth_sfx_jump(n: int, rng: random.Random) -> tuple[list[float], list[float]]:
    """Buoyant upward kinetic exo-boost / hop (0.32s)."""
    dur = n / SAMPLE_RATE
    raw = [rng.uniform(-1.0, 1.0) for _ in range(n)]
    air = biquad_filter(raw, *bandpass_coeffs(1300.0, q=1.5))

    left = [0.0] * n
    right = [0.0] * n
    ph1 = 0.0
    ph2 = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        u = t / dur
        f1 = 185.0 * (3.4 ** (u ** 0.85))
        f2 = f1 * 1.5
        ph1 += TWO_PI * f1 / SAMPLE_RATE
        ph2 += TWO_PI * f2 / SAMPLE_RATE
        env = math.sin(min(1.0, u * 5.0) * math.pi * 0.5) * math.exp(-u * 3.4)
        tone = (0.68 * math.sin(ph1) + 0.24 * math.sin(ph2)) * env
        whoosh = air[i] * (u ** 0.7) * math.exp(-u * 4.2) * 0.22
        left[i] = tone + whoosh * 0.92
        right[i] = tone + whoosh * 1.08
    return apply_edge_fades(left, 0.004, 0.025), apply_edge_fades(right, 0.004, 0.025)


def synth_sfx_portal(n: int, rng: random.Random) -> tuple[list[float], list[float]]:
    """Shimmering holographic warp/portal sweep (0.95s)."""
    dur = n / SAMPLE_RATE
    raw = [rng.uniform(-1.0, 1.0) for _ in range(n)]
    whoosh_l = biquad_filter(raw, *bandpass_coeffs(920.0, q=1.6))
    whoosh_r = biquad_filter(raw, *bandpass_coeffs(1120.0, q=1.6))

    chord = [293.66, 440.00, 659.25, 739.99, 880.00]
    phases_l = [0.0] * len(chord)
    phases_r = [0.0] * len(chord)

    left = [0.0] * n
    right = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        u = t / dur
        # Smooth rise into warp bloom, then luminous shimmer decay
        env = math.sin(min(1.0, u / 0.28) * math.pi * 0.5) * math.exp(-max(0.0, u - 0.22) * 3.2)
        pitch_curve = 0.72 + 0.42 * math.sin(u * math.pi * 0.75)
        swirl = 0.35 * math.sin(TWO_PI * 3.5 * t)
        sl = whoosh_l[i] * env * 0.20
        sr = whoosh_r[i] * env * 0.20
        for idx, base_f in enumerate(chord):
            weight = 0.24 / (1.0 + 0.35 * idx)
            fl = base_f * pitch_curve * (1.0 - 0.003 * (idx % 2))
            fr = base_f * pitch_curve * (1.0 + 0.003 * (idx % 2))
            phases_l[idx] += TWO_PI * fl / SAMPLE_RATE
            phases_r[idx] += TWO_PI * fr / SAMPLE_RATE
            fm = 0.45 * math.sin(TWO_PI * (base_f * 2.0) * t) * (1.0 - u)
            sl += math.sin(phases_l[idx] + fm) * weight * env * (1.0 + swirl * (0.5 if idx % 2 == 0 else -0.5))
            sr += math.sin(phases_r[idx] + fm) * weight * env * (1.0 - swirl * (0.5 if idx % 2 == 0 else -0.5))
        left[i] = sl
        right[i] = sr
    return apply_edge_fades(left, 0.012, 0.060), apply_edge_fades(right, 0.012, 0.060)


def synth_sfx_door_unlock(n: int, rng: random.Random) -> tuple[list[float], list[float]]:
    """Biometric approval chime + smooth robotic servo latch release (0.68s)."""
    raw = [rng.uniform(-1.0, 1.0) for _ in range(n)]
    servo_air = biquad_filter(raw, *bandpass_coeffs(720.0, q=2.4))

    left = [0.0] * n
    right = [0.0] * n
    servo_ph = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        # Biometric two-tone ascending chime (F#5 -> B5)
        c1 = 0.0
        if t < 0.24:
            e1 = math.sin(min(1.0, t / 0.008) * math.pi * 0.5) * math.exp(-t * 14.0)
            c1 = (math.sin(TWO_PI * 739.99 * t) + 0.22 * math.sin(TWO_PI * 1479.98 * t)) * e1 * 0.36
        c2 = 0.0
        if t >= 0.095:
            dt = t - 0.095
            e2 = math.sin(min(1.0, dt / 0.008) * math.pi * 0.5) * math.exp(-dt * 9.5)
            c2 = (math.sin(TWO_PI * 987.77 * dt) + 0.20 * math.sin(TWO_PI * 1975.53 * dt)) * e2 * 0.40

        # Smooth motorized servo actuator (0.18s -> 0.65s)
        servo = 0.0
        if t >= 0.17:
            st = t - 0.17
            su = min(1.0, st / 0.48)
            s_env = math.sin(min(1.0, su / 0.18) * math.pi * 0.5) * math.exp(-max(0.0, su - 0.45) * 4.5)
            s_freq = 210.0 + 185.0 * math.sin(su * math.pi)
            servo_ph += TWO_PI * s_freq / SAMPLE_RATE
            gear_mod = 0.85 + 0.15 * math.sin(TWO_PI * 44.0 * st)
            servo = (
                0.28 * math.sin(servo_ph)
                + 0.12 * math.sin(2.0 * servo_ph)
                + 0.24 * servo_air[i]
            ) * s_env * gear_mod

        # Soft mechanical latch settle at 0.50s
        latch = 0.0
        if t >= 0.50:
            lt = t - 0.50
            latch = math.sin(TWO_PI * 125.0 * lt) * math.exp(-lt * 42.0) * 0.32

        left[i] = c1 * 0.94 + c2 * 1.04 + servo * 0.96 + latch
        right[i] = c1 * 1.06 + c2 * 0.96 + servo * 1.04 + latch
    return apply_edge_fades(left, 0.004, 0.030), apply_edge_fades(right, 0.004, 0.030)


def synth_sfx_door_deny(n: int, rng: random.Random) -> tuple[list[float], list[float]]:
    """Polite low muted biometric access-denied double tone (0.42s)."""
    _ = rng
    left = [0.0] * n
    right = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        val = 0.0
        # Pulse 1: 0.00 -> 0.14s
        if t < 0.15:
            e1 = math.sin(min(1.0, t / 0.008) * math.pi * 0.5) * math.exp(-max(0.0, t - 0.04) * 20.0)
            val += (
                0.55 * math.sin(TWO_PI * 246.94 * t)
                + 0.32 * math.sin(TWO_PI * 185.00 * t)
                + 0.10 * math.sin(TWO_PI * 493.88 * t)
            ) * e1
        # Pulse 2: 0.16 -> 0.42s (lower)
        if t >= 0.16:
            dt = t - 0.16
            e2 = math.sin(min(1.0, dt / 0.008) * math.pi * 0.5) * math.exp(-max(0.0, dt - 0.05) * 12.0)
            val += (
                0.58 * math.sin(TWO_PI * 207.65 * dt)
                + 0.34 * math.sin(TWO_PI * 155.56 * dt)
                + 0.09 * math.sin(TWO_PI * 415.30 * dt)
            ) * e2
        left[i] = val * 0.98
        right[i] = val * 1.02
    return apply_edge_fades(left, 0.004, 0.025), apply_edge_fades(right, 0.004, 0.025)


def synth_sfx_ui_click(n: int, rng: random.Random) -> tuple[list[float], list[float]]:
    """Clean tactile holographic glass UI tap (0.09s)."""
    raw = [rng.uniform(-1.0, 1.0) for _ in range(n)]
    tick = biquad_filter(raw, *bandpass_coeffs(3200.0, q=2.5))

    left = [0.0] * n
    right = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        attack = min(1.0, t / 0.002)
        body = (
            0.68 * math.sin(TWO_PI * 1480.0 * t)
            + 0.25 * math.sin(TWO_PI * 2960.0 * t)
            + 0.14 * math.sin(TWO_PI * 740.0 * t)
        ) * attack * math.exp(-t * 58.0)
        transient = tick[i] * math.exp(-t * 220.0) * 0.35
        val = body + transient
        left[i] = val
        right[i] = val
    return apply_edge_fades(left, 0.001, 0.010), apply_edge_fades(right, 0.001, 0.010)


def synth_sfx_milestone(n: int, rng: random.Random) -> tuple[list[float], list[float]]:
    """Uplifting warm Dmaj9 achievement arpeggio (1.15s)."""
    _ = rng
    notes = [
        (0.00, 587.33, -0.35),  # D5
        (0.085, 739.99, -0.15), # F#5
        (0.170, 880.00, 0.10),  # A5
        (0.255, 1174.66, 0.30), # D6
        (0.340, 1318.51, 0.00), # E6
    ]
    left = [0.0] * n
    right = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        sl = 0.0
        sr = 0.0
        for onset, freq, pan in notes:
            if t < onset:
                continue
            dt = t - onset
            env = math.sin(min(1.0, dt / 0.007) * math.pi * 0.5) * math.exp(-dt * 4.2)
            bell = (
                0.70 * math.sin(TWO_PI * freq * dt)
                + 0.20 * math.sin(TWO_PI * freq * 2.0 * dt) * math.exp(-dt * 8.0)
                + 0.08 * math.sin(TWO_PI * freq * 3.0 * dt) * math.exp(-dt * 12.0)
            ) * env * 0.32
            g_l = math.cos((pan + 1.0) * 0.25 * math.pi)
            g_r = math.sin((pan + 1.0) * 0.25 * math.pi)
            sl += bell * g_l
            sr += bell * g_r
        left[i] = sl
        right[i] = sr
    return apply_edge_fades(left, 0.004, 0.060), apply_edge_fades(right, 0.004, 0.060)


def synth_sfx_coin(n: int, rng: random.Random) -> tuple[list[float], list[float]]:
    """Bright crystalline XP/collectible pickup ping (0.36s)."""
    _ = rng
    left = [0.0] * n
    right = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        val = 0.0
        if t < 0.12:
            e1 = math.sin(min(1.0, t / 0.004) * math.pi * 0.5) * math.exp(-t * 18.0)
            val += (0.72 * math.sin(TWO_PI * 987.77 * t) + 0.22 * math.sin(TWO_PI * 1975.53 * t)) * e1
        if t >= 0.068:
            dt = t - 0.068
            e2 = math.sin(min(1.0, dt / 0.004) * math.pi * 0.5) * math.exp(-dt * 10.5)
            val += (
                0.75 * math.sin(TWO_PI * 1318.51 * dt)
                + 0.22 * math.sin(TWO_PI * 2637.02 * dt) * math.exp(-dt * 8.0)
                + 0.10 * math.sin(TWO_PI * 3955.53 * dt) * math.exp(-dt * 14.0)
            ) * e2
        left[i] = val * 0.96
        right[i] = val * 1.04
    return apply_edge_fades(left, 0.002, 0.025), apply_edge_fades(right, 0.002, 0.025)


TRACKS: tuple[TrackSpec, ...] = (
    TrackSpec(
        track_id="ambient-nexus",
        filename="ambient-nexus.ogg",
        title="Command Nexus Ambient Drone Loop",
        description="Calm warm Dmaj9 synth pad drone loop (8s seamless)",
        category="ambient",
        duration_s=8.0,
        loop=True,
        gain=0.35,
        target_lufs=AMBIENT_TARGET_LUFS,
        seed=1001,
        synth=synth_ambient_nexus,
    ),
    TrackSpec(
        track_id="ambient-archipelago",
        filename="ambient-archipelago.ogg",
        title="Repo Archipelago Sky-Wind Shimmer Loop",
        description="Airy sky-wind and pentatonic shimmer loop (8s seamless)",
        category="ambient",
        duration_s=8.0,
        loop=True,
        gain=0.32,
        target_lufs=AMBIENT_TARGET_LUFS,
        seed=1002,
        synth=synth_ambient_archipelago,
    ),
    TrackSpec(
        track_id="ambient-vault",
        filename="ambient-vault.ogg",
        title="Privacy Vault Biometric Hum Loop",
        description="Subtle low biometric sanctuary hum loop (6s seamless)",
        category="ambient",
        duration_s=6.0,
        loop=True,
        gain=0.30,
        target_lufs=AMBIENT_TARGET_LUFS,
        seed=1003,
        synth=synth_ambient_vault,
    ),
    TrackSpec(
        track_id="sfx-footstep",
        filename="sfx-footstep.ogg",
        title="Footstep Glass-Composite Tap",
        description="Soft futuristic floor footstep tap",
        category="sfx",
        duration_s=0.16,
        loop=False,
        gain=0.55,
        target_lufs=SFX_TARGET_LUFS,
        seed=2001,
        synth=synth_sfx_footstep,
    ),
    TrackSpec(
        track_id="sfx-jump",
        filename="sfx-jump.ogg",
        title="Exo-Boost Jump",
        description="Light upward kinetic hop and air whoosh",
        category="sfx",
        duration_s=0.32,
        loop=False,
        gain=0.65,
        target_lufs=SFX_TARGET_LUFS,
        seed=2002,
        synth=synth_sfx_jump,
    ),
    TrackSpec(
        track_id="sfx-portal",
        filename="sfx-portal.ogg",
        title="Warp Portal Activation",
        description="Shimmering harmonic portal warp sweep",
        category="sfx",
        duration_s=0.95,
        loop=False,
        gain=0.72,
        target_lufs=SFX_TARGET_LUFS,
        seed=2003,
        synth=synth_sfx_portal,
    ),
    TrackSpec(
        track_id="sfx-door-unlock",
        filename="sfx-door-unlock.ogg",
        title="Vault Door Unlock & Servo Latch",
        description="Biometric approval chime followed by robotic servo latch release",
        category="sfx",
        duration_s=0.68,
        loop=False,
        gain=0.75,
        target_lufs=SFX_TARGET_LUFS,
        seed=2004,
        synth=synth_sfx_door_unlock,
    ),
    TrackSpec(
        track_id="sfx-door-deny",
        filename="sfx-door-deny.ogg",
        title="Vault Door Access Denied",
        description="Muted low double-pulse biometric rejection tone",
        category="sfx",
        duration_s=0.42,
        loop=False,
        gain=0.70,
        target_lufs=SFX_TARGET_LUFS,
        seed=2005,
        synth=synth_sfx_door_deny,
    ),
    TrackSpec(
        track_id="sfx-ui-click",
        filename="sfx-ui-click.ogg",
        title="Holographic UI Click",
        description="Crisp glass tactile interface tap",
        category="sfx",
        duration_s=0.09,
        loop=False,
        gain=0.55,
        target_lufs=SFX_TARGET_LUFS,
        seed=2006,
        synth=synth_sfx_ui_click,
    ),
    TrackSpec(
        track_id="sfx-milestone",
        filename="sfx-milestone.ogg",
        title="Forge Milestone Chime",
        description="Uplifting major-9th arpeggio achievement chime",
        category="sfx",
        duration_s=1.15,
        loop=False,
        gain=0.78,
        target_lufs=SFX_TARGET_LUFS,
        seed=2007,
        synth=synth_sfx_milestone,
    ),
    TrackSpec(
        track_id="sfx-coin",
        filename="sfx-coin.ogg",
        title="XP Orb Pickup",
        description="Bright two-step crystalline collectible ping",
        category="sfx",
        duration_s=0.36,
        loop=False,
        gain=0.65,
        target_lufs=SFX_TARGET_LUFS,
        seed=2008,
        synth=synth_sfx_coin,
    ),
)


# ---------------------------------------------------------------------------
# WAV writing, ffmpeg loudness normalization & encoding
# ---------------------------------------------------------------------------


def write_wav_stereo(path: Path, left: Sequence[float], right: Sequence[float]) -> None:
    """Write 16-bit signed stereo PCM WAV file."""
    n = len(left)
    packed = bytearray(n * 4)
    for i in range(n):
        li = int(round(clamp(left[i]) * 32767.0))
        ri = int(round(clamp(right[i]) * 32767.0))
        struct.pack_into("<hh", packed, i * 4, li, ri)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(SAMPLE_WIDTH)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(bytes(packed))


def _extract_loudnorm_json(stderr: str) -> dict[str, str] | None:
    matches = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", stderr, flags=re.DOTALL)
    if not matches:
        return None
    try:
        return json.loads(matches[-1])
    except json.JSONDecodeError:
        return None


def measure_lufs_ffmpeg(ffmpeg_bin: str, audio_path: Path, target_lufs: float) -> float | None:
    """Measure integrated LUFS using ffmpeg EBU R128 loudnorm analysis pass."""
    cmd = [
        ffmpeg_bin,
        "-hide_banner",
        "-nostats",
        "-i",
        str(audio_path),
        "-af",
        f"loudnorm=I={target_lufs}:TP={TRUE_PEAK_CEILING_DB}:LRA=7:print_format=json",
        "-f",
        "null",
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    stats = _extract_loudnorm_json(proc.stderr)
    if not stats:
        return None
    raw = stats.get("input_i", "")
    try:
        val = float(raw)
    except ValueError:
        return None
    return val if math.isfinite(val) and val > -65.0 else None


def encode_ogg_normalized(
    ffmpeg_bin: str,
    wav_path: Path,
    ogg_path: Path,
    spec: TrackSpec,
    pre_lufs: float,
) -> float:
    """Encode WAV to Ogg Vorbis via ffmpeg with linear loudness normalization."""
    af_chain: str
    if spec.loop:
        # Two-pass linear loudness normalization preserves seamless loop boundaries
        cmd_pass1 = [
            ffmpeg_bin,
            "-hide_banner",
            "-nostats",
            "-i",
            str(wav_path),
            "-af",
            f"loudnorm=I={spec.target_lufs}:TP={TRUE_PEAK_CEILING_DB}:LRA=7:print_format=json",
            "-f",
            "null",
            "-",
        ]
        p1 = subprocess.run(cmd_pass1, capture_output=True, text=True, check=True)
        stats = _extract_loudnorm_json(p1.stderr)
        if stats and all(k in stats for k in ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")):
            af_chain = (
                f"loudnorm=I={spec.target_lufs}:TP={TRUE_PEAK_CEILING_DB}:LRA=7:"
                f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
                f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
                f"offset={stats['target_offset']}:linear=true"
            )
        else:
            af_chain = f"alimiter=limit={TRUE_PEAK_CEILING_LIN:.4f}:attack=2:release=40"
    else:
        # Short SFX are K-weighted normalized to target LUFS in PCM; apply gentle true-peak guard
        # (single-pass loudnorm would stretch/gate short <400ms transients).
        af_chain = f"alimiter=limit={TRUE_PEAK_CEILING_LIN:.4f}:attack=1:release=30"

    cmd_encode = [
        ffmpeg_bin,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(wav_path),
        "-af",
        af_chain,
        "-ar",
        str(SAMPLE_RATE),
        "-ac",
        str(CHANNELS),
        "-c:a",
        "libvorbis",
        "-q:a",
        OGG_QUALITY,
        "-map_metadata",
        "-1",
        str(ogg_path),
    ]
    subprocess.run(cmd_encode, capture_output=True, text=True, check=True)

    measured = measure_lufs_ffmpeg(ffmpeg_bin, ogg_path, spec.target_lufs)
    return round(measured if measured is not None else pre_lufs, 2)


def probe_duration_s(ffprobe_bin: str | None, ogg_path: Path, fallback_s: float) -> float:
    """Probe actual encoded Ogg duration via ffprobe."""
    if not ffprobe_bin:
        return round(fallback_s, 4)
    cmd = [
        ffprobe_bin,
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(ogg_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    try:
        val = float(proc.stdout.strip())
        if math.isfinite(val) and val > 0:
            return round(val, 4)
    except ValueError:
        pass
    return round(fallback_s, 4)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Main generator pipeline
# ---------------------------------------------------------------------------


def generate_pack(out_dir: Path = DEFAULT_OUT_DIR) -> dict:
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg not found on PATH; required to encode Ogg Vorbis audio.")
    ffprobe_bin = shutil.which("ffprobe")

    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_tracks: list[dict] = []
    licence_entries: list[dict] = []

    with tempfile.TemporaryDirectory(prefix="sdt_audio_") as tmp_str:
        tmp_dir = Path(tmp_str)
        for spec in TRACKS:
            n_samples = max(1, int(round(spec.duration_s * SAMPLE_RATE)))
            rng = random.Random(spec.seed)
            left, right = spec.synth(n_samples, rng)
            left, right, pcm_lufs = normalize_stereo(
                left,
                right,
                target_lufs=spec.target_lufs,
                active_only=not spec.loop,
            )

            wav_path = tmp_dir / f"{spec.track_id}.wav"
            ogg_path = out_dir / spec.filename
            write_wav_stereo(wav_path, left, right)
            measured_lufs = encode_ogg_normalized(ffmpeg_bin, wav_path, ogg_path, spec, pcm_lufs)

            size_bytes = ogg_path.stat().st_size
            digest = sha256_file(ogg_path)
            actual_dur = probe_duration_s(ffprobe_bin, ogg_path, spec.duration_s)

            manifest_tracks.append(
                {
                    "id": spec.track_id,
                    "file": spec.filename,
                    "path": f"audio/{spec.filename}",
                    "category": spec.category,
                    "duration_s": actual_dur,
                    "bytes": size_bytes,
                    "loop": spec.loop,
                    "gain": spec.gain,
                    "target_lufs": spec.target_lufs,
                    "measured_lufs": measured_lufs,
                    "sha256": digest,
                }
            )
            licence_entries.append(
                {
                    "id": spec.track_id,
                    "file": spec.filename,
                    "path": f"audio/{spec.filename}",
                    "title": spec.title,
                    "author": "G. Sudeep Aryan (owner)",
                    "licence": "CC0-1.0",
                    "origin": "Owner-authored procedural synthesis (apps/world/tools/audio/generate_audio.py)",
                    "licence_evidence": (
                        "Owner-authored procedural PCM audio synthesized deterministically in pure Python "
                        "and encoded to Ogg Vorbis; dedicated to CC0-1.0 for public portfolio distribution."
                    ),
                    "bytes": size_bytes,
                    "sha256": digest,
                }
            )

    licences_path = out_dir / "licences.json"
    licences_path.write_text(json.dumps(licence_entries, indent=2) + "\n", encoding="utf-8")

    total_audio_bytes = sum(t["bytes"] for t in manifest_tracks)
    manifest_path = out_dir / "manifest.json"

    # Compute exact total_pack_bytes across all files in out_dir (stabilizes in 2 writes)
    total_pack_bytes = total_audio_bytes + licences_path.stat().st_size
    manifest: dict = {}
    for _ in range(3):
        manifest = {
            "schema": "sdt.audio-manifest/1",
            "pack_id": "sdt-earshot-procedural-v1",
            "codec": "ogg/vorbis",
            "sample_rate_hz": SAMPLE_RATE,
            "channels": CHANNELS,
            "budget_bytes": MAX_PACK_BYTES,
            "total_audio_bytes": total_audio_bytes,
            "total_pack_bytes": total_pack_bytes,
            "loudness_targets_lufs": {
                "ambient": AMBIENT_TARGET_LUFS,
                "sfx": SFX_TARGET_LUFS,
            },
            "tracks": manifest_tracks,
        }
        payload = json.dumps(manifest, indent=2) + "\n"
        manifest_path.write_text(payload, encoding="utf-8")
        actual_total = sum(p.stat().st_size for p in out_dir.iterdir() if p.is_file())
        if actual_total == total_pack_bytes:
            break
        total_pack_bytes = actual_total

    actual_total = sum(p.stat().st_size for p in out_dir.iterdir() if p.is_file())
    if actual_total > MAX_PACK_BYTES:
        raise RuntimeError(
            f"Audio pack budget exceeded: {actual_total} bytes > {MAX_PACK_BYTES} bytes (1.5 MiB limit)."
        )

    return manifest


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate procedural audio pack for Sudeep-DigitalTwin.")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_OUT_DIR,
        help="Output directory (default: apps/world/public/audio)",
    )
    args = parser.parse_args(argv)
    manifest = generate_pack(args.out_dir)
    print(
        f"Generated {len(manifest['tracks'])} tracks -> "
        f"audio={manifest['total_audio_bytes']:,} bytes, "
        f"total_pack={manifest['total_pack_bytes']:,} / {manifest['budget_bytes']:,} bytes "
        f"({manifest['total_pack_bytes'] / manifest['budget_bytes'] * 100:.1f}% of 1.5 MiB budget)"
    )
    for t in manifest["tracks"]:
        print(
            f"  {t['id']:22s} {t['category']:7s} "
            f"{t['duration_s']:6.3f}s  {t['bytes']:7,d} B  "
            f"target={t['target_lufs']:5.1f} LUFS  measured={t['measured_lufs']:6.2f} LUFS  "
            f"loop={str(t['loop']):5s}  gain={t['gain']:.2f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
