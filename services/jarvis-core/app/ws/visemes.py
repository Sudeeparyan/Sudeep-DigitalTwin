"""Pure Python text/phoneme-to-5-viseme timeline generator (SDT-JRV-005, AGENTS.md R13).

Maps English text/phonemes into timestamped VRM 1.0 preset mouth shapes:
``aa``, ``ee``, ``ih``, ``oh``, ``ou`` plus silence ``sil``.
Matches ``VisemeName`` in ``apps/world/src/world/protagonist/expressions.ts``.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal, Sequence

VRM_VISEMES: tuple[str, ...] = ("aa", "ee", "ih", "oh", "ou")
SILENCE_VISEME: Literal["sil"] = "sil"
ALL_VISEMES: tuple[str, ...] = (*VRM_VISEMES, SILENCE_VISEME)

VisemeCode = Literal["aa", "ee", "ih", "oh", "ou", "sil"]

# Ordered digraph/trigraph rules matched longest-first: (pattern, viseme, amplitude, duration_ms)
_MULTIGRAPH_RULES: tuple[tuple[str, VisemeCode, float, int], ...] = (
    ("igh", "ih", 0.78, 95),
    ("eau", "oh", 0.85, 105),
    ("oo", "ou", 0.88, 95),
    ("ou", "ou", 0.84, 90),
    ("ow", "oh", 0.84, 90),
    ("ew", "ou", 0.80, 85),
    ("ue", "ou", 0.78, 85),
    ("ui", "ou", 0.76, 85),
    ("ee", "ee", 0.86, 90),
    ("ea", "ee", 0.82, 85),
    ("ie", "ee", 0.80, 85),
    ("ei", "ee", 0.78, 85),
    ("ey", "ee", 0.76, 85),
    ("oa", "oh", 0.86, 95),
    ("oe", "oh", 0.82, 90),
    ("au", "oh", 0.84, 95),
    ("aw", "oh", 0.84, 95),
    ("or", "oh", 0.78, 90),
    ("ai", "aa", 0.86, 90),
    ("ay", "aa", 0.84, 90),
    ("ar", "aa", 0.88, 95),
    ("ah", "aa", 0.90, 95),
    ("ch", "ih", 0.36, 55),
    ("sh", "ou", 0.42, 60),
    ("th", "ih", 0.34, 55),
    ("wh", "ou", 0.56, 65),
    ("ph", "ih", 0.30, 50),
    ("ng", "ih", 0.32, 55),
)

_SINGLE_CHAR_RULES: dict[str, tuple[VisemeCode, float, int]] = {
    # Primary vowels
    "a": ("aa", 0.88, 85),
    "e": ("ee", 0.78, 80),
    "i": ("ih", 0.74, 75),
    "o": ("oh", 0.84, 85),
    "u": ("ou", 0.80, 85),
    "y": ("ih", 0.66, 70),
    # Bilabial closures
    "p": ("sil", 0.0, 45),
    "b": ("sil", 0.0, 45),
    "m": ("sil", 0.0, 50),
    # Rounded / open approximants
    "w": ("ou", 0.58, 60),
    "q": ("ou", 0.50, 60),
    "r": ("oh", 0.42, 55),
    "l": ("aa", 0.40, 55),
    "h": ("aa", 0.35, 50),
    # Dental / alveolar / velar consonants
    "f": ("ih", 0.30, 50),
    "v": ("ih", 0.30, 50),
    "s": ("ee", 0.34, 55),
    "z": ("ee", 0.34, 55),
    "c": ("ih", 0.32, 50),
    "t": ("ih", 0.30, 45),
    "d": ("ih", 0.30, 45),
    "n": ("ih", 0.32, 50),
    "k": ("aa", 0.34, 50),
    "g": ("aa", 0.34, 50),
    "j": ("ih", 0.36, 55),
    "x": ("ee", 0.36, 55),
}

# Subtle secondary coarticulation blend for natural VRM mouth motion (<= 0.15)
_COARTICULATION: dict[str, tuple[str, float]] = {
    "aa": ("oh", 0.12),
    "ee": ("ih", 0.14),
    "ih": ("ee", 0.12),
    "oh": ("ou", 0.14),
    "ou": ("oh", 0.12),
}


def clamp_weight(value: float) -> float:
    """Clamp a viseme weight strictly into [0.0, 1.0]."""
    if value != value:  # NaN check
        return 0.0
    if value < 0.0:
        return 0.0
    if value > 1.0:
        return 1.0
    return round(float(value), 4)


def weights_for_viseme(viseme: VisemeCode, amplitude: float) -> dict[str, float]:
    """Build a complete 5-viseme VRM weight dictionary for a single viseme frame."""
    amp = clamp_weight(amplitude)
    weights = {name: 0.0 for name in VRM_VISEMES}
    if viseme == SILENCE_VISEME or amp <= 0.0:
        return weights
    if viseme in weights:
        weights[viseme] = amp
        neighbor = _COARTICULATION.get(viseme)
        if neighbor is not None:
            weights[neighbor[0]] = clamp_weight(amp * neighbor[1])
    return weights


@dataclass(frozen=True)
class VisemeFrame:
    """Single timestamped viseme keyframe for VRM 1.0 lip-sync."""

    t_ms: int
    duration_ms: int
    viseme: VisemeCode
    amplitude: float
    weights: dict[str, float]

    def to_dict(self) -> dict[str, Any]:
        return {
            "t_ms": self.t_ms,
            "duration_ms": self.duration_ms,
            "viseme": self.viseme,
            "amplitude": self.amplitude,
            "weights": dict(self.weights),
        }


def _scale_duration(base_ms: int, speech_rate: float) -> int:
    rate = max(0.5, min(2.0, float(speech_rate)))
    return max(25, int(round(base_ms / rate)))


def chunk_visemes(
    text: str,
    *,
    start_ms: int = 0,
    speech_rate: float = 1.0,
    append_closing_silence: bool = False,
) -> tuple[list[VisemeFrame], int]:
    """Convert a text chunk into monotonic ``VisemeFrame`` entries starting at ``start_ms``.

    Returns ``(frames, end_ms)`` so consecutive streamed chunks maintain continuous timing.
    """
    cursor = max(0, int(start_ms))
    lowered = text.lower()
    frames: list[VisemeFrame] = []
    i = 0
    n = len(lowered)

    while i < n:
        ch = lowered[i]

        if ch.isspace():
            dur = _scale_duration(55, speech_rate)
            if not frames or frames[-1].viseme != SILENCE_VISEME:
                frames.append(
                    VisemeFrame(
                        t_ms=cursor,
                        duration_ms=dur,
                        viseme=SILENCE_VISEME,
                        amplitude=0.0,
                        weights=weights_for_viseme(SILENCE_VISEME, 0.0),
                    )
                )
                cursor += dur
            i += 1
            continue

        if ch in ".!?":
            dur = _scale_duration(200, speech_rate)
            frames.append(
                VisemeFrame(
                    t_ms=cursor,
                    duration_ms=dur,
                    viseme=SILENCE_VISEME,
                    amplitude=0.0,
                    weights=weights_for_viseme(SILENCE_VISEME, 0.0),
                )
            )
            cursor += dur
            i += 1
            continue

        if ch in ",;:—-":
            dur = _scale_duration(120, speech_rate)
            frames.append(
                VisemeFrame(
                    t_ms=cursor,
                    duration_ms=dur,
                    viseme=SILENCE_VISEME,
                    amplitude=0.0,
                    weights=weights_for_viseme(SILENCE_VISEME, 0.0),
                )
            )
            cursor += dur
            i += 1
            continue

        if ch.isdigit():
            # Speakable digit approximation
            digit_viseme: VisemeCode = ("oh", "aa", "ou", "ee", "oh", "aa", "ih", "ee", "ee", "aa")[int(ch)]
            dur = _scale_duration(75, speech_rate)
            amp = clamp_weight(0.72)
            frames.append(
                VisemeFrame(
                    t_ms=cursor,
                    duration_ms=dur,
                    viseme=digit_viseme,
                    amplitude=amp,
                    weights=weights_for_viseme(digit_viseme, amp),
                )
            )
            cursor += dur
            i += 1
            continue

        matched_multi = False
        for pattern, vis, amp, base_dur in _MULTIGRAPH_RULES:
            if lowered.startswith(pattern, i):
                dur = _scale_duration(base_dur, speech_rate)
                clamped = clamp_weight(amp)
                frames.append(
                    VisemeFrame(
                        t_ms=cursor,
                        duration_ms=dur,
                        viseme=vis,
                        amplitude=clamped,
                        weights=weights_for_viseme(vis, clamped),
                    )
                )
                cursor += dur
                i += len(pattern)
                matched_multi = True
                break
        if matched_multi:
            continue

        single = _SINGLE_CHAR_RULES.get(ch)
        if single is not None:
            vis, amp, base_dur = single
            dur = _scale_duration(base_dur, speech_rate)
            clamped = clamp_weight(amp)
            # Collapse consecutive identical weak consonants to avoid jitter
            if (
                frames
                and frames[-1].viseme == vis
                and clamped <= 0.45
                and frames[-1].amplitude <= 0.45
            ):
                i += 1
                continue
            frames.append(
                VisemeFrame(
                    t_ms=cursor,
                    duration_ms=dur,
                    viseme=vis,
                    amplitude=clamped,
                    weights=weights_for_viseme(vis, clamped),
                )
            )
            cursor += dur
        i += 1

    if append_closing_silence:
        if not frames or frames[-1].viseme != SILENCE_VISEME:
            sil_dur = _scale_duration(80, speech_rate)
            frames.append(
                VisemeFrame(
                    t_ms=cursor,
                    duration_ms=sil_dur,
                    viseme=SILENCE_VISEME,
                    amplitude=0.0,
                    weights=weights_for_viseme(SILENCE_VISEME, 0.0),
                )
            )
            cursor += sil_dur

    return frames, cursor


def text_to_visemes(
    text: str,
    *,
    start_ms: int = 0,
    speech_rate: float = 1.0,
) -> list[VisemeFrame]:
    """Generate a complete 5-viseme timeline for an utterance, always closing on ``sil``."""
    frames, _ = chunk_visemes(
        text,
        start_ms=start_ms,
        speech_rate=speech_rate,
        append_closing_silence=True,
    )
    return frames


def sample_viseme_weights(frames: Sequence[VisemeFrame], t_ms: int) -> dict[str, float]:
    """Evaluate smoothly interpolated 5-viseme VRM weights at ``t_ms`` (all values in [0, 1])."""
    zeros = {name: 0.0 for name in VRM_VISEMES}
    if not frames or t_ms < frames[0].t_ms:
        return zeros

    for idx, frame in enumerate(frames):
        end_ms = frame.t_ms + frame.duration_ms
        if frame.t_ms <= t_ms < end_ms:
            if idx + 1 < len(frames) and frame.duration_ms > 0:
                progress = (t_ms - frame.t_ms) / float(frame.duration_ms)
                # Blend in the final 30% of the frame toward the next frame
                if progress > 0.7:
                    alpha = (progress - 0.7) / 0.3
                    nxt = frames[idx + 1]
                    return {
                        name: clamp_weight(
                            frame.weights.get(name, 0.0) * (1.0 - alpha)
                            + nxt.weights.get(name, 0.0) * alpha
                        )
                        for name in VRM_VISEMES
                    }
            return {name: clamp_weight(frame.weights.get(name, 0.0)) for name in VRM_VISEMES}

    return zeros
