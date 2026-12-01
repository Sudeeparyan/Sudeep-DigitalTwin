#!/usr/bin/env python3
"""Deterministic pure-Python SVG concept sheet generator for SDT-IMG-001.

Reads apps/world/tools/art-direction/art-bible.json and writes:
  - sheets/sudeep-turnaround.svg  (Front / 3-4 / Side / Back + proportion grid + PBR swatches)
  - sheets/robot-crew-lineup.svg  (All 13 robots side-by-side vs 1.78m Sudeep reference bar)

Standard library only. Zero external dependencies, zero timestamps, byte-for-byte deterministic.
"""

from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

BASE_DIR = Path(__file__).resolve().parent
ART_BIBLE_PATH = BASE_DIR / "art-bible.json"
DEFAULT_SHEETS_DIR = BASE_DIR / "sheets"


def load_art_bible(path: Path = ART_BIBLE_PATH) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _svg_header(width: int, height: int, title: str, desc: str) -> list[str]:
    return [
        '<?xml version="1.0" encoding="UTF-8"?>',
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
            f'width="{width}" height="{height}" role="img" aria-label="{escape(title)}">'
        ),
        f"  <title>{escape(title)}</title>",
        f"  <desc>{escape(desc)}</desc>",
    ]


def _sudeep_defs(protagonist: dict[str, Any]) -> list[str]:
    mats = protagonist["palette_and_materials"]
    cyan = mats["cyber_visor_and_piping"]["hex"]
    jacket = mats["jacket_matte_shell"]["hex"]
    inner = mats["jacket_inner_layer"]["hex"]
    return [
        "  <defs>",
        '    <linearGradient id="bgGrad" x1="0%" y1="0%" x2="0%" y2="100%">',
        '      <stop offset="0%" stop-color="#0A0F18"/>',
        '      <stop offset="100%" stop-color="#111827"/>',
        "    </linearGradient>",
        '    <linearGradient id="jacketGrad" x1="0%" y1="0%" x2="100%" y2="100%">',
        f'      <stop offset="0%" stop-color="{inner}"/>',
        f'      <stop offset="100%" stop-color="{jacket}"/>',
        "    </linearGradient>",
        '    <linearGradient id="visorGrad" x1="0%" y1="0%" x2="100%" y2="0%">',
        f'      <stop offset="0%" stop-color="{cyan}" stop-opacity="0.25"/>',
        f'      <stop offset="50%" stop-color="{cyan}" stop-opacity="0.92"/>',
        f'      <stop offset="100%" stop-color="{cyan}" stop-opacity="0.25"/>',
        "    </linearGradient>",
        '    <filter id="cyanGlow" x="-30%" y="-30%" width="160%" height="160%">',
        '      <feGaussianBlur stdDeviation="3.5" result="blur"/>',
        "      <feMerge>",
        '        <feMergeNode in="blur"/>',
        '        <feMergeNode in="SourceGraphic"/>',
        "      </feMerge>",
        "    </filter>",
        "  </defs>",
    ]


def _draw_sudeep_front(cx: float, ground_y: float, ppm: float, mats: dict[str, Any]) -> list[str]:
    def y_m(m: float) -> float:
        return ground_y - m * ppm

    skin = mats["head_stylized_skin_placeholder"]["hex"]
    hair = mats["hair_stylized_matte"]["hex"]
    joggers = mats["tailored_joggers"]["hex"]
    sneaker_up = mats["sneakers_upper"]["hex"]
    sneaker_sole = mats["sneakers_midsole"]["hex"]
    cyan = mats["cyber_visor_and_piping"]["hex"]
    inner = mats["jacket_inner_layer"]["hex"]

    lines: list[str] = [f'  <g id="sudeep-front" data-view="front">']
    # Ground ellipse
    lines.append(f'    <ellipse cx="{cx:.1f}" cy="{ground_y + 4:.1f}" rx="68" ry="10" fill="#000000" opacity="0.45"/>')

    # Legs / tailored joggers
    lines.append(
        f'    <path d="M {cx-34:.1f},{y_m(0.95):.1f} L {cx-38:.1f},{y_m(0.50):.1f} '
        f'L {cx-31:.1f},{y_m(0.11):.1f} L {cx-11:.1f},{y_m(0.11):.1f} '
        f'L {cx-8:.1f},{y_m(0.50):.1f} L {cx-3:.1f},{y_m(0.84):.1f} '
        f'L {cx+3:.1f},{y_m(0.84):.1f} L {cx+8:.1f},{y_m(0.50):.1f} '
        f'L {cx+11:.1f},{y_m(0.11):.1f} L {cx+31:.1f},{y_m(0.11):.1f} '
        f'L {cx+38:.1f},{y_m(0.50):.1f} L {cx+34:.1f},{y_m(0.95):.1f} Z" '
        f'fill="{joggers}" stroke="#334155" stroke-width="1.5"/>'
    )
    # Knee seam ticks
    lines.append(
        f'    <line x1="{cx-35:.1f}" y1="{y_m(0.50):.1f}" x2="{cx-10:.1f}" y2="{y_m(0.50):.1f}" stroke="#2A3446" stroke-width="1.2"/>'
    )
    lines.append(
        f'    <line x1="{cx+10:.1f}" y1="{y_m(0.50):.1f}" x2="{cx+35:.1f}" y2="{y_m(0.50):.1f}" stroke="#2A3446" stroke-width="1.2"/>'
    )

    # Sneakers (left & right)
    for sign in (-1, 1):
        fx = cx + sign * 21
        lines.append(
            f'    <path d="M {fx-14:.1f},{y_m(0.11):.1f} L {fx+14:.1f},{y_m(0.11):.1f} '
            f'L {fx+18:.1f},{y_m(0.03):.1f} L {fx-18:.1f},{y_m(0.03):.1f} Z" '
            f'fill="{sneaker_up}" stroke="#475569" stroke-width="1.2"/>'
        )
        lines.append(
            f'    <rect x="{fx-19:.1f}" y="{y_m(0.03):.1f}" width="38" height="{0.03*ppm:.1f}" rx="4" fill="{sneaker_sole}"/>'
        )

    # Arms + hands (relaxed A-stance with clear negative space)
    for sign in (-1, 1):
        lines.append(
            f'    <path d="M {cx+sign*50:.1f},{y_m(1.46):.1f} L {cx+sign*72:.1f},{y_m(1.12):.1f} '
            f'L {cx+sign*77:.1f},{y_m(0.87):.1f} L {cx+sign*61:.1f},{y_m(0.87):.1f} '
            f'L {cx+sign*55:.1f},{y_m(1.13):.1f} L {cx+sign*43:.1f},{y_m(1.36):.1f} Z" '
            f'fill="url(#jacketGrad)" stroke="#3B4559" stroke-width="1.5"/>'
        )
        # Cyan cuff telemetry trim
        lines.append(
            f'    <line x1="{cx+sign*61:.1f}" y1="{y_m(0.89):.1f}" x2="{cx+sign*76:.1f}" y2="{y_m(0.89):.1f}" '
            f'stroke="{cyan}" stroke-width="2.2" filter="url(#cyanGlow)"/>'
        )
        # Hand
        lines.append(
            f'    <ellipse cx="{cx+sign*69:.1f}" cy="{y_m(0.81):.1f}" rx="8.5" ry="15" fill="{skin}" stroke="#7C5A44" stroke-width="1"/>'
        )

    # Tech Bomber Jacket Torso
    lines.append(
        f'    <path d="M {cx-50:.1f},{y_m(1.46):.1f} L {cx-20:.1f},{y_m(1.53):.1f} '
        f'L {cx+20:.1f},{y_m(1.53):.1f} L {cx+50:.1f},{y_m(1.46):.1f} '
        f'L {cx+43:.1f},{y_m(1.10):.1f} L {cx+38:.1f},{y_m(0.94):.1f} '
        f'L {cx-38:.1f},{y_m(0.94):.1f} L {cx-43:.1f},{y_m(1.10):.1f} Z" '
        f'fill="url(#jacketGrad)" stroke="#475569" stroke-width="1.6"/>'
    )
    # Inner knit V-panel + center zip
    lines.append(
        f'    <path d="M {cx-14:.1f},{y_m(1.51):.1f} L {cx+14:.1f},{y_m(1.51):.1f} '
        f'L {cx+8:.1f},{y_m(1.33):.1f} L {cx-8:.1f},{y_m(1.33):.1f} Z" fill="{inner}"/>'
    )
    lines.append(
        f'    <line x1="{cx:.1f}" y1="{y_m(1.34):.1f}" x2="{cx:.1f}" y2="{y_m(0.95):.1f}" stroke="#0F172A" stroke-width="2"/>'
    )
    # Cyan collar & chest telemetry piping
    lines.append(
        f'    <polyline points="{cx-44:.1f},{y_m(1.38):.1f} {cx-18:.1f},{y_m(1.32):.1f} {cx+18:.1f},{y_m(1.32):.1f} {cx+44:.1f},{y_m(1.38):.1f}" '
        f'fill="none" stroke="{cyan}" stroke-width="2" filter="url(#cyanGlow)"/>'
    )
    lines.append(
        f'    <path d="M {cx-22:.1f},{y_m(1.52):.1f} Q {cx:.1f},{y_m(1.46):.1f} {cx+22:.1f},{y_m(1.52):.1f}" '
        f'fill="none" stroke="{cyan}" stroke-width="1.8"/>'
    )

    # Neck & Head (stylized athletic proportions)
    lines.append(
        f'    <rect x="{cx-11:.1f}" y="{y_m(1.56):.1f}" width="22" height="{0.08*ppm:.1f}" rx="5" fill="{skin}"/>'
    )
    lines.append(
        f'    <path d="M {cx-23:.1f},{y_m(1.73):.1f} C {cx-25:.1f},{y_m(1.62):.1f} {cx-16:.1f},{y_m(1.54):.1f} {cx:.1f},{y_m(1.54):.1f} '
        f'C {cx+16:.1f},{y_m(1.54):.1f} {cx+25:.1f},{y_m(1.62):.1f} {cx+23:.1f},{y_m(1.73):.1f} '
        f'C {cx+20:.1f},{y_m(1.78):.1f} {cx-20:.1f},{y_m(1.78):.1f} {cx-23:.1f},{y_m(1.73):.1f} Z" '
        f'fill="{skin}" stroke="#7C5A44" stroke-width="1.2"/>'
    )
    # Stylized dark hair crown
    lines.append(
        f'    <path d="M {cx-25:.1f},{y_m(1.69):.1f} C {cx-28:.1f},{y_m(1.77):.1f} {cx-12:.1f},{y_m(1.80):.1f} {cx+4:.1f},{y_m(1.79):.1f} '
        f'C {cx+22:.1f},{y_m(1.79):.1f} {cx+27:.1f},{y_m(1.74):.1f} {cx+24:.1f},{y_m(1.68):.1f} '
        f'C {cx+16:.1f},{y_m(1.73):.1f} {cx-14:.1f},{y_m(1.72):.1f} {cx-25:.1f},{y_m(1.69):.1f} Z" fill="{hair}"/>'
    )
    # Slim translucent cyber-visor rim accent at eye level (1.65m)
    lines.append(
        f'    <rect x="{cx-22:.1f}" y="{y_m(1.675):.1f}" width="44" height="10" rx="4" '
        f'fill="url(#visorGrad)" stroke="{cyan}" stroke-width="1.4" filter="url(#cyanGlow)"/>'
    )
    # Subtle stylized nose/mouth contour ticks
    lines.append(
        f'    <line x1="{cx:.1f}" y1="{y_m(1.635):.1f}" x2="{cx:.1f}" y2="{y_m(1.605):.1f}" stroke="#8B6348" stroke-width="1.2"/>'
    )
    lines.append(
        f'    <path d="M {cx-7:.1f},{y_m(1.582):.1f} Q {cx:.1f},{y_m(1.576):.1f} {cx+7:.1f},{y_m(1.582):.1f}" '
        f'fill="none" stroke="#7A523B" stroke-width="1.4"/>'
    )
    lines.append("  </g>")
    return lines


def _draw_sudeep_three_quarter(cx: float, ground_y: float, ppm: float, mats: dict[str, Any]) -> list[str]:
    def y_m(m: float) -> float:
        return ground_y - m * ppm

    skin = mats["head_stylized_skin_placeholder"]["hex"]
    hair = mats["hair_stylized_matte"]["hex"]
    joggers = mats["tailored_joggers"]["hex"]
    sneaker_up = mats["sneakers_upper"]["hex"]
    sneaker_sole = mats["sneakers_midsole"]["hex"]
    cyan = mats["cyber_visor_and_piping"]["hex"]

    lines: list[str] = [f'  <g id="sudeep-three-quarter" data-view="three-quarter">']
    lines.append(f'    <ellipse cx="{cx:.1f}" cy="{ground_y + 4:.1f}" rx="64" ry="10" fill="#000000" opacity="0.45"/>')

    # Slight 3/4 stance legs (rear leg left, lead leg right)
    lines.append(
        f'    <path d="M {cx-28:.1f},{y_m(0.95):.1f} L {cx-34:.1f},{y_m(0.49):.1f} '
        f'L {cx-28:.1f},{y_m(0.11):.1f} L {cx-9:.1f},{y_m(0.11):.1f} '
        f'L {cx-11:.1f},{y_m(0.50):.1f} L {cx-2:.1f},{y_m(0.86):.1f} Z" fill="{joggers}" stroke="#334155" stroke-width="1.4"/>'
    )
    lines.append(
        f'    <path d="M {cx-4:.1f},{y_m(0.94):.1f} L {cx+4:.1f},{y_m(0.49):.1f} '
        f'L {cx+12:.1f},{y_m(0.11):.1f} L {cx+32:.1f},{y_m(0.11):.1f} '
        f'L {cx+31:.1f},{y_m(0.51):.1f} L {cx+27:.1f},{y_m(0.95):.1f} Z" fill="{joggers}" stroke="#475569" stroke-width="1.5"/>'
    )

    # Sneakers angled 45 deg right
    for fx, w in ((cx - 16, 40), (cx + 25, 44)):
        lines.append(
            f'    <path d="M {fx-14:.1f},{y_m(0.11):.1f} L {fx+14:.1f},{y_m(0.11):.1f} '
            f'L {fx+w-14:.1f},{y_m(0.03):.1f} L {fx-16:.1f},{y_m(0.03):.1f} Z" fill="{sneaker_up}" stroke="#475569" stroke-width="1.2"/>'
        )
        lines.append(
            f'    <rect x="{fx-17:.1f}" y="{y_m(0.03):.1f}" width="{w+4}" height="{0.03*ppm:.1f}" rx="4" fill="{sneaker_sole}"/>'
        )

    # Far arm
    lines.append(
        f'    <path d="M {cx+34:.1f},{y_m(1.45):.1f} L {cx+54:.1f},{y_m(1.13):.1f} '
        f'L {cx+56:.1f},{y_m(0.88):.1f} L {cx+42:.1f},{y_m(0.88):.1f} '
        f'L {cx+38:.1f},{y_m(1.14):.1f} L {cx+26:.1f},{y_m(1.36):.1f} Z" fill="#151922" stroke="#334155" stroke-width="1.3"/>'
    )
    lines.append(f'    <ellipse cx="{cx+50:.1f}" cy="{y_m(0.82):.1f}" rx="7.5" ry="13" fill="{skin}"/>')

    # Slight dorsal LightWings dock edge peeking on left back
    lines.append(
        f'    <polygon points="{cx-44:.1f},{y_m(1.42):.1f} {cx-54:.1f},{y_m(1.37):.1f} {cx-48:.1f},{y_m(1.11):.1f} {cx-36:.1f},{y_m(1.11):.1f}" '
        f'fill="#111622" stroke="{cyan}" stroke-width="1.4"/>'
    )

    # Bomber Torso rotated 3/4
    lines.append(
        f'    <path d="M {cx-42:.1f},{y_m(1.46):.1f} L {cx-14:.1f},{y_m(1.53):.1f} '
        f'L {cx+20:.1f},{y_m(1.52):.1f} L {cx+40:.1f},{y_m(1.45):.1f} '
        f'L {cx+34:.1f},{y_m(1.10):.1f} L {cx+29:.1f},{y_m(0.94):.1f} '
        f'L {cx-34:.1f},{y_m(0.94):.1f} L {cx-40:.1f},{y_m(1.12):.1f} Z" '
        f'fill="url(#jacketGrad)" stroke="#475569" stroke-width="1.6"/>'
    )
    # Center-right zip line + cyan chest piping
    lines.append(
        f'    <line x1="{cx+12:.1f}" y1="{y_m(1.46):.1f}" x2="{cx+10:.1f}" y2="{y_m(0.95):.1f}" stroke="#0F172A" stroke-width="2"/>'
    )
    lines.append(
        f'    <polyline points="{cx-36:.1f},{y_m(1.37):.1f} {cx+6:.1f},{y_m(1.31):.1f} {cx+36:.1f},{y_m(1.35):.1f}" '
        f'fill="none" stroke="{cyan}" stroke-width="2" filter="url(#cyanGlow)"/>'
    )

    # Near arm (left side of drawing)
    lines.append(
        f'    <path d="M {cx-42:.1f},{y_m(1.45):.1f} L {cx-56:.1f},{y_m(1.13):.1f} '
        f'L {cx-46:.1f},{y_m(0.87):.1f} L {cx-30:.1f},{y_m(0.88):.1f} '
        f'L {cx-37:.1f},{y_m(1.13):.1f} L {cx-24:.1f},{y_m(1.36):.1f} Z" '
        f'fill="url(#jacketGrad)" stroke="#475569" stroke-width="1.5"/>'
    )
    lines.append(
        f'    <line x1="{cx-46:.1f}" y1="{y_m(0.89):.1f}" x2="{cx-30:.1f}" y2="{y_m(0.90):.1f}" '
        f'stroke="{cyan}" stroke-width="2.2" filter="url(#cyanGlow)"/>'
    )
    lines.append(f'    <ellipse cx="{cx-38:.1f}" cy="{y_m(0.81):.1f}" rx="8.5" ry="14" fill="{skin}" stroke="#7C5A44" stroke-width="1"/>')

    # Head in 3/4 view
    lines.append(f'    <rect x="{cx-9:.1f}" y="{y_m(1.56):.1f}" width="21" height="{0.08*ppm:.1f}" rx="5" fill="{skin}"/>')
    lines.append(
        f'    <path d="M {cx-20:.1f},{y_m(1.73):.1f} C {cx-22:.1f},{y_m(1.62):.1f} {cx-11:.1f},{y_m(1.54):.1f} {cx+6:.1f},{y_m(1.54):.1f} '
        f'C {cx+20:.1f},{y_m(1.55):.1f} {cx+25:.1f},{y_m(1.63):.1f} {cx+23:.1f},{y_m(1.73):.1f} '
        f'C {cx+18:.1f},{y_m(1.78):.1f} {cx-16:.1f},{y_m(1.78):.1f} {cx-20:.1f},{y_m(1.73):.1f} Z" '
        f'fill="{skin}" stroke="#7C5A44" stroke-width="1.2"/>'
    )
    lines.append(
        f'    <path d="M {cx-22:.1f},{y_m(1.65):.1f} C {cx-25:.1f},{y_m(1.77):.1f} {cx-6:.1f},{y_m(1.80):.1f} {cx+12:.1f},{y_m(1.79):.1f} '
        f'C {cx+24:.1f},{y_m(1.78):.1f} {cx+26:.1f},{y_m(1.72):.1f} {cx+21:.1f},{y_m(1.69):.1f} '
        f'C {cx+8:.1f},{y_m(1.73):.1f} {cx-11:.1f},{y_m(1.72):.1f} {cx-14:.1f},{y_m(1.63):.1f} Z" fill="{hair}"/>'
    )
    lines.append(
        f'    <path d="M {cx-6:.1f},{y_m(1.675):.1f} L {cx+24:.1f},{y_m(1.675):.1f} L {cx+23:.1f},{y_m(1.648):.1f} L {cx-6:.1f},{y_m(1.648):.1f} Z" '
        f'fill="url(#visorGrad)" stroke="{cyan}" stroke-width="1.4" filter="url(#cyanGlow)"/>'
    )
    lines.append("  </g>")
    return lines


def _draw_sudeep_side(cx: float, ground_y: float, ppm: float, mats: dict[str, Any]) -> list[str]:
    def y_m(m: float) -> float:
        return ground_y - m * ppm

    skin = mats["head_stylized_skin_placeholder"]["hex"]
    hair = mats["hair_stylized_matte"]["hex"]
    joggers = mats["tailored_joggers"]["hex"]
    sneaker_up = mats["sneakers_upper"]["hex"]
    sneaker_sole = mats["sneakers_midsole"]["hex"]
    cyan = mats["cyber_visor_and_piping"]["hex"]

    lines: list[str] = [f'  <g id="sudeep-side" data-view="side">']
    lines.append(f'    <ellipse cx="{cx:.1f}" cy="{ground_y + 4:.1f}" rx="54" ry="10" fill="#000000" opacity="0.45"/>')

    # Side profile leg
    lines.append(
        f'    <path d="M {cx-22:.1f},{y_m(0.95):.1f} L {cx-20:.1f},{y_m(0.50):.1f} '
        f'L {cx-14:.1f},{y_m(0.11):.1f} L {cx+10:.1f},{y_m(0.11):.1f} '
        f'L {cx+17:.1f},{y_m(0.50):.1f} L {cx+24:.1f},{y_m(0.95):.1f} Z" '
        f'fill="{joggers}" stroke="#475569" stroke-width="1.5"/>'
    )
    # Side sneaker profile (facing right)
    lines.append(
        f'    <path d="M {cx-16:.1f},{y_m(0.11):.1f} L {cx+11:.1f},{y_m(0.11):.1f} '
        f'L {cx+38:.1f},{y_m(0.03):.1f} L {cx-19:.1f},{y_m(0.03):.1f} Z" '
        f'fill="{sneaker_up}" stroke="#475569" stroke-width="1.2"/>'
    )
    lines.append(
        f'    <rect x="{cx-20:.1f}" y="{y_m(0.03):.1f}" width="60" height="{0.03*ppm:.1f}" rx="4" fill="{sneaker_sole}"/>'
    )

    # Dorsal LightWings dock profile on back
    lines.append(
        f'    <path d="M {cx-25:.1f},{y_m(1.44):.1f} L {cx-44:.1f},{y_m(1.37):.1f} '
        f'L {cx-40:.1f},{y_m(1.09):.1f} L {cx-24:.1f},{y_m(1.07):.1f} Z" '
        f'fill="#111622" stroke="{cyan}" stroke-width="1.6"/>'
    )
    lines.append(
        f'    <line x1="{cx-39:.1f}" y1="{y_m(1.35):.1f}" x2="{cx-36:.1f}" y2="{y_m(1.13):.1f}" '
        f'stroke="{cyan}" stroke-width="2" filter="url(#cyanGlow)"/>'
    )

    # Torso side silhouette
    lines.append(
        f'    <path d="M {cx-24:.1f},{y_m(1.48):.1f} L {cx+24:.1f},{y_m(1.46):.1f} '
        f'L {cx+28:.1f},{y_m(1.24):.1f} L {cx+24:.1f},{y_m(0.94):.1f} '
        f'L {cx-23:.1f},{y_m(0.94):.1f} L {cx-27:.1f},{y_m(1.24):.1f} Z" '
        f'fill="url(#jacketGrad)" stroke="#475569" stroke-width="1.6"/>'
    )
    # Near arm side profile
    lines.append(
        f'    <path d="M {cx-12:.1f},{y_m(1.44):.1f} L {cx+12:.1f},{y_m(1.44):.1f} '
        f'L {cx+13:.1f},{y_m(1.12):.1f} L {cx+15:.1f},{y_m(0.87):.1f} '
        f'L {cx-2:.1f},{y_m(0.87):.1f} L {cx-7:.1f},{y_m(1.12):.1f} Z" '
        f'fill="url(#jacketGrad)" stroke="#64748B" stroke-width="1.4"/>'
    )
    lines.append(
        f'    <line x1="{cx-2:.1f}" y1="{y_m(0.89):.1f}" x2="{cx+15:.1f}" y2="{y_m(0.89):.1f}" '
        f'stroke="{cyan}" stroke-width="2.2" filter="url(#cyanGlow)"/>'
    )
    lines.append(f'    <ellipse cx="{cx+7:.1f}" cy="{y_m(0.81):.1f}" rx="8" ry="14" fill="{skin}" stroke="#7C5A44" stroke-width="1"/>')

    # Neck & side profile head (facing right)
    lines.append(f'    <rect x="{cx-10:.1f}" y="{y_m(1.56):.1f}" width="21" height="{0.09*ppm:.1f}" rx="4" fill="{skin}"/>')
    lines.append(
        f'    <path d="M {cx-22:.1f},{y_m(1.71):.1f} C {cx-23:.1f},{y_m(1.62):.1f} {cx-14:.1f},{y_m(1.55):.1f} {cx+6:.1f},{y_m(1.54):.1f} '
        f'L {cx+20:.1f},{y_m(1.56):.1f} L {cx+22:.1f},{y_m(1.61):.1f} L {cx+26:.1f},{y_m(1.63):.1f} '
        f'L {cx+21:.1f},{y_m(1.67):.1f} C {cx+20:.1f},{y_m(1.75):.1f} {cx+6:.1f},{y_m(1.78):.1f} {cx-8:.1f},{y_m(1.78):.1f} '
        f'C {cx-18:.1f},{y_m(1.77):.1f} {cx-22:.1f},{y_m(1.74):.1f} {cx-22:.1f},{y_m(1.71):.1f} Z" '
        f'fill="{skin}" stroke="#7C5A44" stroke-width="1.2"/>'
    )
    lines.append(
        f'    <path d="M {cx-24:.1f},{y_m(1.63):.1f} C {cx-26:.1f},{y_m(1.76):.1f} {cx-8:.1f},{y_m(1.80):.1f} {cx+12:.1f},{y_m(1.79):.1f} '
        f'C {cx+23:.1f},{y_m(1.77):.1f} {cx+24:.1f},{y_m(1.71):.1f} {cx+16:.1f},{y_m(1.70):.1f} '
        f'C {cx+4:.1f},{y_m(1.72):.1f} {cx-9:.1f},{y_m(1.68):.1f} {cx-14:.1f},{y_m(1.60):.1f} Z" fill="{hair}"/>'
    )
    # Cyber-visor temple arm & lens edge
    lines.append(
        f'    <rect x="{cx+2:.1f}" y="{y_m(1.672):.1f}" width="24" height="9" rx="3" '
        f'fill="url(#visorGrad)" stroke="{cyan}" stroke-width="1.4" filter="url(#cyanGlow)"/>'
    )
    lines.append(
        f'    <line x1="{cx-10:.1f}" y1="{y_m(1.662):.1f}" x2="{cx+3:.1f}" y2="{y_m(1.662):.1f}" stroke="{cyan}" stroke-width="1.8"/>'
    )
    lines.append("  </g>")
    return lines


def _draw_sudeep_back(cx: float, ground_y: float, ppm: float, mats: dict[str, Any]) -> list[str]:
    def y_m(m: float) -> float:
        return ground_y - m * ppm

    skin = mats["head_stylized_skin_placeholder"]["hex"]
    hair = mats["hair_stylized_matte"]["hex"]
    joggers = mats["tailored_joggers"]["hex"]
    sneaker_up = mats["sneakers_upper"]["hex"]
    sneaker_sole = mats["sneakers_midsole"]["hex"]
    cyan = mats["cyber_visor_and_piping"]["hex"]

    lines: list[str] = [f'  <g id="sudeep-back" data-view="back">']
    lines.append(f'    <ellipse cx="{cx:.1f}" cy="{ground_y + 4:.1f}" rx="68" ry="10" fill="#000000" opacity="0.45"/>')

    # Legs back
    lines.append(
        f'    <path d="M {cx-34:.1f},{y_m(0.95):.1f} L {cx-38:.1f},{y_m(0.50):.1f} '
        f'L {cx-31:.1f},{y_m(0.11):.1f} L {cx-11:.1f},{y_m(0.11):.1f} '
        f'L {cx-8:.1f},{y_m(0.50):.1f} L {cx-3:.1f},{y_m(0.84):.1f} '
        f'L {cx+3:.1f},{y_m(0.84):.1f} L {cx+8:.1f},{y_m(0.50):.1f} '
        f'L {cx+11:.1f},{y_m(0.11):.1f} L {cx+31:.1f},{y_m(0.11):.1f} '
        f'L {cx+38:.1f},{y_m(0.50):.1f} L {cx+34:.1f},{y_m(0.95):.1f} Z" '
        f'fill="{joggers}" stroke="#334155" stroke-width="1.5"/>'
    )
    for sign in (-1, 1):
        fx = cx + sign * 21
        lines.append(
            f'    <rect x="{fx-15:.1f}" y="{y_m(0.11):.1f}" width="30" height="{0.08*ppm:.1f}" rx="5" fill="{sneaker_up}" stroke="#475569" stroke-width="1.2"/>'
        )
        lines.append(
            f'    <rect x="{fx-17:.1f}" y="{y_m(0.03):.1f}" width="34" height="{0.03*ppm:.1f}" rx="4" fill="{sneaker_sole}"/>'
        )

    # Arms back
    for sign in (-1, 1):
        lines.append(
            f'    <path d="M {cx+sign*50:.1f},{y_m(1.46):.1f} L {cx+sign*72:.1f},{y_m(1.12):.1f} '
            f'L {cx+sign*77:.1f},{y_m(0.87):.1f} L {cx+sign*61:.1f},{y_m(0.87):.1f} '
            f'L {cx+sign*55:.1f},{y_m(1.13):.1f} L {cx+sign*43:.1f},{y_m(1.36):.1f} Z" '
            f'fill="url(#jacketGrad)" stroke="#3B4559" stroke-width="1.5"/>'
        )
        lines.append(
            f'    <line x1="{cx+sign*61:.1f}" y1="{y_m(0.89):.1f}" x2="{cx+sign*76:.1f}" y2="{y_m(0.89):.1f}" '
            f'stroke="{cyan}" stroke-width="2.2" filter="url(#cyanGlow)"/>'
        )
        lines.append(f'    <ellipse cx="{cx+sign*69:.1f}" cy="{y_m(0.81):.1f}" rx="8.5" ry="15" fill="{skin}" stroke="#7C5A44" stroke-width="1"/>')

    # Back jacket torso
    lines.append(
        f'    <path d="M {cx-50:.1f},{y_m(1.46):.1f} L {cx-20:.1f},{y_m(1.53):.1f} '
        f'L {cx+20:.1f},{y_m(1.53):.1f} L {cx+50:.1f},{y_m(1.46):.1f} '
        f'L {cx+43:.1f},{y_m(1.10):.1f} L {cx+38:.1f},{y_m(0.94):.1f} '
        f'L {cx-38:.1f},{y_m(0.94):.1f} L {cx-43:.1f},{y_m(1.10):.1f} Z" '
        f'fill="url(#jacketGrad)" stroke="#475569" stroke-width="1.6"/>'
    )
    # Integrated Dorsal Cyber-Wings / LightWings Mount Bay
    lines.append(
        f'    <polygon points="{cx-26:.1f},{y_m(1.41):.1f} {cx+26:.1f},{y_m(1.41):.1f} '
        f'{cx+19:.1f},{y_m(1.09):.1f} {cx-19:.1f},{y_m(1.09):.1f}" '
        f'fill="#0F1522" stroke="#475569" stroke-width="1.5"/>'
    )
    lines.append(
        f'    <polyline points="{cx-16:.1f},{y_m(1.36):.1f} {cx:.1f},{y_m(1.27):.1f} {cx+16:.1f},{y_m(1.36):.1f}" '
        f'fill="none" stroke="{cyan}" stroke-width="2.4" filter="url(#cyanGlow)"/>'
    )
    lines.append(
        f'    <polyline points="{cx-12:.1f},{y_m(1.23):.1f} {cx:.1f},{y_m(1.15):.1f} {cx+12:.1f},{y_m(1.23):.1f}" '
        f'fill="none" stroke="{cyan}" stroke-width="1.8" opacity="0.85"/>'
    )

    # Back of neck & full hair volume
    lines.append(f'    <rect x="{cx-11:.1f}" y="{y_m(1.56):.1f}" width="22" height="{0.07*ppm:.1f}" rx="4" fill="{skin}"/>')
    lines.append(
        f'    <ellipse cx="{cx:.1f}" cy="{y_m(1.68):.1f}" rx="23.5" ry="27" fill="{hair}" stroke="#27272A" stroke-width="1.2"/>'
    )
    lines.append("  </g>")
    return lines


def render_sudeep_turnaround(bible: dict[str, Any]) -> str:
    width, height = 1920, 1080
    protagonist = bible["protagonist"]
    props = protagonist["proportions"]
    mats = protagonist["palette_and_materials"]
    lods = protagonist["lod_budgets"]
    vrm = protagonist["vrm_contract"]
    cyan = mats["cyber_visor_and_piping"]["hex"]

    ground_y = 920.0
    ppm = 415.0  # pixels per meter -> 1.78m = 738.7px

    lines = _svg_header(
        width,
        height,
        "Sudeep Protagonist Art Direction Turnaround Sheet (Q1 Stylized GTA-Realism)",
        "Orthographic Front, 3/4, Side, and Back silhouette turnaround with metric proportion grid and PBR material swatches.",
    )
    lines.extend(_sudeep_defs(protagonist))
    lines.append(f'  <rect width="{width}" height="{height}" fill="url(#bgGrad)"/>')

    # Header bar
    lines.append('  <rect x="0" y="0" width="1920" height="84" fill="#070B12" opacity="0.92"/>')
    lines.append(f'  <line x1="0" y1="84" x2="1920" y2="84" stroke="{cyan}" stroke-width="2" opacity="0.7"/>')
    lines.append(
        '  <text x="48" y="38" fill="#F8FAFC" font-family="Segoe UI, Inter, Arial, sans-serif" font-size="24" font-weight="700">'
        "SUDEEP — PROTAGONIST ART DIRECTION &amp; ORTHOGRAPHIC TURNAROUND"
        "</text>"
    )
    lines.append(
        f'  <text x="48" y="64" fill="#94A3B8" font-family="Consolas, monospace" font-size="13">'
        f"SDT-IMG-001 · Q1: {escape(protagonist['style_direction'])} · HEIGHT {props['height_m']:.2f}m "
        f"({props['head_to_body_ratio']:.1f} HEADS · ATHLETIC BUILD) · R15 SOLE HUMAN AVATAR"
        "</text>"
    )
    lines.append(
        '  <rect x="1550" y="20" width="326" height="44" rx="6" fill="#0F172A" stroke="#00E5FF" stroke-width="1.2"/>'
    )
    lines.append(
        '  <text x="1713" y="47" text-anchor="middle" fill="#00E5FF" font-family="Consolas, monospace" font-size="13" font-weight="700">'
        "PRIMARY: PIPELINE B · Q9 GATE ACTIVE"
        "</text>"
    )

    # Blueprint Grid & Metric Elevation Lines (x=110 to x=1380)
    lines.append('  <g id="proportion-grid">')
    for dm in range(0, 20, 2):
        m = dm / 10.0
        y = ground_y - m * ppm
        if y < 110:
            continue
        lines.append(
            f'    <line x1="110" y1="{y:.1f}" x2="1385" y2="{y:.1f}" stroke="#1E293B" stroke-width="1" stroke-dasharray="4 6"/>'
        )
        lines.append(
            f'    <text x="98" y="{y + 4:.1f}" text-anchor="end" fill="#64748B" font-family="Consolas, monospace" font-size="11">'
            f"{m:.2f}m</text>"
        )

    # Named anatomical elevation callouts
    landmarks = [
        (props["height_m"], "CROWN 1.78m", cyan),
        (props["eye_level_m"], "EYE / VISOR 1.65m", "#38BDF8"),
        (props["shoulder_height_m"], "SHOULDER 1.46m", "#94A3B8"),
        (props["waist_height_m"], "WAIST 1.10m", "#94A3B8"),
        (props["hip_height_m"], "HIP 0.94m", "#94A3B8"),
        (props["knee_height_m"], "KNEE 0.50m", "#94A3B8"),
        (0.0, "GROUND 0.00m", "#CBD5E1"),
    ]
    for m, label, color in landmarks:
        y = ground_y - m * ppm
        dash = "" if m in (0.0, props["height_m"]) else ' stroke-dasharray="6 4"'
        sw = "1.8" if m in (0.0, props["height_m"]) else "1.0"
        lines.append(
            f'    <line x1="110" y1="{y:.1f}" x2="1385" y2="{y:.1f}" stroke="{color}" stroke-width="{sw}" opacity="0.55"{dash}/>'
        )
        lines.append(
            f'    <text x="116" y="{y - 5:.1f}" fill="{color}" font-family="Consolas, monospace" font-size="10.5" font-weight="600">'
            f"{escape(label)}</text>"
        )

    # 7.5-Head canon ruler on far left
    head_h = props["head_height_m"]
    lines.append(f'    <line x1="42" y1="{ground_y - props["height_m"]*ppm:.1f}" x2="42" y2="{ground_y:.1f}" stroke="#475569" stroke-width="1.5"/>')
    for idx in range(8):
        m = props["height_m"] - idx * head_h
        if m < -0.01:
            break
        y = ground_y - max(m, 0.0) * ppm
        lines.append(f'    <line x1="34" y1="{y:.1f}" x2="50" y2="{y:.1f}" stroke="#64748B" stroke-width="1.2"/>')
        if idx < 7:
            mid_y = ground_y - (m - head_h * 0.5) * ppm
            lines.append(
                f'    <text x="28" y="{mid_y + 4:.1f}" text-anchor="end" fill="#64748B" font-family="Consolas, monospace" font-size="10">H{idx+1}</text>'
            )
    lines.append("  </g>")

    # Four Orthographic Views
    views = [
        ("FRONT (0°)", 295.0, _draw_sudeep_front),
        ("3/4 HERO (45°)", 610.0, _draw_sudeep_three_quarter),
        ("SIDE PROFILE (90°)", 925.0, _draw_sudeep_side),
        ("BACK (180°)", 1225.0, _draw_sudeep_back),
    ]
    for label, cx, drawer in views:
        lines.append(f'  <line x1="{cx:.1f}" y1="145" x2="{cx:.1f}" y2="{ground_y + 12:.1f}" stroke="#1E293B" stroke-width="1" stroke-dasharray="3 5"/>')
        lines.extend(drawer(cx, ground_y, ppm, mats))
        lines.append(
            f'  <rect x="{cx - 82:.1f}" y="{ground_y + 24:.1f}" width="164" height="28" rx="5" fill="#0F172A" stroke="#334155" stroke-width="1"/>'
        )
        lines.append(
            f'  <text x="{cx:.1f}" y="{ground_y + 43:.1f}" text-anchor="middle" fill="#E2E8F0" '
            f'font-family="Consolas, monospace" font-size="12" font-weight="700">{escape(label)}</text>'
        )

    # Right Sidebar: PBR Material Swatches & GPU/VRM Budgets
    panel_x = 1420
    lines.append('  <g id="material-swatches-panel">')
    lines.append(
        f'    <rect x="{panel_x}" y="112" width="460" height="868" rx="10" fill="#0D1420" stroke="#1E293B" stroke-width="1.5"/>'
    )
    lines.append(
        f'    <text x="{panel_x + 22}" y="144" fill="#F8FAFC" font-family="Segoe UI, Inter, Arial, sans-serif" font-size="16" font-weight="700">'
        "PBR MATERIAL &amp; PALETTE CALLOUTS"
        "</text>"
    )
    lines.append(
        f'    <line x1="{panel_x + 22}" y1="156" x2="{panel_x + 438}" y2="156" stroke="#1E293B" stroke-width="1.2"/>'
    )

    sy = 174
    for key, mat in mats.items():
        hex_val = mat["hex"]
        r_val = mat["roughness"]
        m_val = mat["metalness"]
        e_val = mat["emissive_intensity"]
        lines.append(
            f'    <rect x="{panel_x + 22}" y="{sy}" width="416" height="54" rx="6" fill="#111A29" stroke="#1E293B" stroke-width="1"/>'
        )
        lines.append(
            f'    <rect x="{panel_x + 32}" y="{sy + 9}" width="36" height="36" rx="5" fill="{hex_val}" stroke="#64748B" stroke-width="1"/>'
        )
        lines.append(
            f'    <text x="{panel_x + 80}" y="{sy + 24}" fill="#F1F5F9" font-family="Segoe UI, Inter, Arial, sans-serif" font-size="12.5" font-weight="600">'
            f"{escape(mat['label'])}</text>"
        )
        em_tag = f" · Emissive {e_val:.1f}" if e_val > 0 else ""
        lines.append(
            f'    <text x="{panel_x + 80}" y="{sy + 42}" fill="#94A3B8" font-family="Consolas, monospace" font-size="11">'
            f"{escape(hex_val)} · R {r_val:.2f} · M {m_val:.2f}{em_tag}</text>"
        )
        sy += 62

    # LOD & VRM Budget Card inside right panel
    by = sy + 14
    lines.append(
        f'    <rect x="{panel_x + 22}" y="{by}" width="416" height="196" rx="8" fill="#09101C" stroke="{cyan}" stroke-width="1.2" opacity="0.95"/>'
    )
    lines.append(
        f'    <text x="{panel_x + 36}" y="{by + 26}" fill="{cyan}" font-family="Consolas, monospace" font-size="13" font-weight="700">'
        "GPU / VRM 1.0 PRODUCTION BUDGETS"
        "</text>"
    )
    budget_rows = [
        f"LOD0 Desktop : <= {lods['lod0_desktop']['max_triangles']:,} tris · <= {lods['lod0_desktop']['max_materials']} mats · {lods['lod0_desktop']['texture_resolution']}",
        f"Standard Tier: <= {lods['standard']['max_triangles']:,} tris · <= {lods['standard']['max_materials']} mats · {lods['standard']['texture_resolution']}",
        f"LOD1 Mobile  : <= {lods['lod1_mobile']['max_triangles']:,} tris · {lods['lod1_mobile']['max_materials']} merged atlas · {lods['lod1_mobile']['texture_resolution']}",
        f"VRM Rig      : {vrm['humanoid_bone_names_total']} bone names ({vrm['humanoid_bones_required']} req) · <= {vrm['max_bone_influences_per_vertex']} inf/vtx",
        f"Expressions  : {vrm['preset_expressions_total']} presets incl. visemes ({', '.join(vrm['visemes'])})",
        f"Output Asset : {vrm['output_asset']}",
        "Privacy Gate : Zero raw photos in repo/build; Q9 sign-off",
    ]
    ry = by + 50
    for row in budget_rows:
        lines.append(
            f'    <text x="{panel_x + 36}" y="{ry}" fill="#CBD5E1" font-family="Consolas, monospace" font-size="11.2">'
            f"{escape(row)}</text>"
        )
        ry += 21
    lines.append("  </g>")

    # Footer
    lines.append('  <rect x="0" y="1028" width="1920" height="52" fill="#070B12"/>')
    lines.append('  <line x1="0" y1="1028" x2="1920" y2="1028" stroke="#1E293B" stroke-width="1.2"/>')
    lines.append(
        '  <text x="48" y="1059" fill="#94A3B8" font-family="Consolas, monospace" font-size="12">'
        "Sudeep-DigitalTwin · Art Direction Sheet 01/02 · Source: apps/world/tools/art-direction/art-bible.json · CC0 / Owner-Authored"
        "</text>"
    )
    lines.append(
        '  <text x="1872" y="1059" text-anchor="end" fill="#64748B" font-family="Consolas, monospace" font-size="12">'
        "AGENTS.md R14 (&lt;100 Draw Calls) · R15 (Sole Human) · R16 (Zero Private Data)"
        "</text>"
    )
    lines.append("</svg>")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# 13-Robot Lineup Sheet: Bespoke Non-Human Silhouette Vector Renderers
# ---------------------------------------------------------------------------


def _draw_human_scale_ref(cx: float, ground_y: float, ppm: float, height_m: float) -> list[str]:
    def y_m(m: float) -> float:
        return ground_y - m * ppm

    lines = [f'  <g id="reference-sudeep-scale" opacity="0.62">']
    lines.append(f'    <ellipse cx="{cx:.1f}" cy="{ground_y + 4:.1f}" rx="34" ry="6" fill="#00E5FF" opacity="0.18"/>')
    # Clean ghosted athletic silhouette at exact 1.78m height
    lines.append(f'    <circle cx="{cx:.1f}" cy="{y_m(height_m - 0.115):.1f}" r="{0.115*ppm:.1f}" fill="#1E293B" stroke="#00E5FF" stroke-width="1.5" stroke-dasharray="4 3"/>')
    lines.append(
        f'    <path d="M {cx-24:.1f},{y_m(1.46):.1f} L {cx+24:.1f},{y_m(1.46):.1f} '
        f'L {cx+34:.1f},{y_m(0.86):.1f} L {cx+24:.1f},{y_m(0.86):.1f} '
        f'L {cx+18:.1f},{y_m(1.30):.1f} L {cx+17:.1f},{y_m(0.94):.1f} '
        f'L {cx+19:.1f},{y_m(0.02):.1f} L {cx+6:.1f},{y_m(0.02):.1f} '
        f'L {cx+2:.1f},{y_m(0.82):.1f} L {cx-2:.1f},{y_m(0.82):.1f} '
        f'L {cx-6:.1f},{y_m(0.02):.1f} L {cx-19:.1f},{y_m(0.02):.1f} '
        f'L {cx-17:.1f},{y_m(0.94):.1f} L {cx-18:.1f},{y_m(1.30):.1f} '
        f'L {cx-24:.1f},{y_m(0.86):.1f} L {cx-34:.1f},{y_m(0.86):.1f} Z" '
        f'fill="#162234" stroke="#00E5FF" stroke-width="1.4" stroke-dasharray="4 3"/>'
    )
    lines.append("  </g>")
    return lines


def _draw_robot_silhouette(robot: dict[str, Any], cx: float, ground_y: float, ppm: float) -> list[str]:
    rid = robot["id"]
    p = robot["palette"]["primary_hex"]
    s = robot["palette"]["secondary_hex"]
    a = robot["palette"]["accent_hex"]
    h_m = float(robot["proportions"]["standing_height_m"])
    hover_m = float(robot["proportions"]["hover_clearance_m"])

    def y_m(m: float) -> float:
        return ground_y - m * ppm

    lines: list[str] = [f'  <g id="robot-{escape(rid)}" data-robot-id="{escape(rid)}">']

    # Ground shadow or hover levitation ring
    if hover_m > 0.0:
        lines.append(f'    <ellipse cx="{cx:.1f}" cy="{ground_y + 4:.1f}" rx="34" ry="7" fill="{a}" opacity="0.22"/>')
        lines.append(f'    <ellipse cx="{cx:.1f}" cy="{ground_y + 4:.1f}" rx="20" ry="4" fill="{a}" opacity="0.45"/>')
    else:
        lines.append(f'    <ellipse cx="{cx:.1f}" cy="{ground_y + 4:.1f}" rx="42" ry="7" fill="#000000" opacity="0.48"/>')

    if rid == "opus-01":
        # Heavy Precision Architect Mech (2.15m)
        # Heavy hydraulic legs
        for sign in (-1, 1):
            lines.append(
                f'    <polygon points="{cx+sign*10:.1f},{y_m(0.95):.1f} {cx+sign*34:.1f},{y_m(0.95):.1f} '
                f'{cx+sign*40:.1f},{y_m(0.06):.1f} {cx+sign*14:.1f},{y_m(0.06):.1f}" fill="{s}" stroke="#64748B" stroke-width="1.3"/>'
            )
            lines.append(f'    <rect x="{cx+sign*26-16:.1f}" y="{y_m(0.08):.1f}" width="32" height="{0.08*ppm:.1f}" rx="3" fill="{p}"/>')
        # Massive trapezoidal armored torso
        lines.append(
            f'    <polygon points="{cx-50:.1f},{y_m(1.86):.1f} {cx+50:.1f},{y_m(1.86):.1f} '
            f'{cx+36:.1f},{y_m(0.94):.1f} {cx-36:.1f},{y_m(0.94):.1f}" fill="{p}" stroke="#94A3B8" stroke-width="1.5"/>'
        )
        # Dual shoulder holo-projector pylons & armored pauldrons
        for sign in (-1, 1):
            lines.append(
                f'    <polygon points="{cx+sign*38:.1f},{y_m(2.15):.1f} {cx+sign*52:.1f},{y_m(2.15):.1f} '
                f'{cx+sign*56:.1f},{y_m(1.86):.1f} {cx+sign*34:.1f},{y_m(1.86):.1f}" fill="{s}" stroke="{a}" stroke-width="1.3"/>'
            )
            lines.append(f'    <circle cx="{cx+sign*45:.1f}" cy="{y_m(2.04):.1f}" r="5" fill="{a}" filter="url(#softGlow)"/>')
            # Heavy manipulator arms
            lines.append(
                f'    <polygon points="{cx+sign*46:.1f},{y_m(1.80):.1f} {cx+sign*66:.1f},{y_m(1.66):.1f} '
                f'{cx+sign*62:.1f},{y_m(0.96):.1f} {cx+sign*44:.1f},{y_m(0.96):.1f}" fill="{s}" stroke="#64748B" stroke-width="1.3"/>'
            )
        # Recessed angular brow head + gold horizontal visor slit
        lines.append(
            f'    <polygon points="{cx-22:.1f},{y_m(2.04):.1f} {cx+22:.1f},{y_m(2.04):.1f} '
            f'{cx+18:.1f},{y_m(1.84):.1f} {cx-18:.1f},{y_m(1.84):.1f}" fill="{p}" stroke="#94A3B8" stroke-width="1.4"/>'
        )
        lines.append(f'    <rect x="{cx-15:.1f}" y="{y_m(1.96):.1f}" width="30" height="7" rx="2" fill="{a}" filter="url(#softGlow)"/>')
        # Chest architect core emblem
        lines.append(f'    <polygon points="{cx:.1f},{y_m(1.68):.1f} {cx+14:.1f},{y_m(1.53):.1f} {cx:.1f},{y_m(1.38):.1f} {cx-14:.1f},{y_m(1.53):.1f}" fill="{a}" opacity="0.9"/>')

    elif rid == "sonnet-unit":
        # Agile Bipedal Striker Bot (1.42m)
        # Reverse-joint sprint legs
        for sign in (-1, 1):
            lines.append(
                f'    <polyline points="{cx+sign*12:.1f},{y_m(0.70):.1f} {cx+sign*22:.1f},{y_m(0.42):.1f} '
                f'{cx+sign*12:.1f},{y_m(0.18):.1f} {cx+sign*18:.1f},{y_m(0.02):.1f}" '
                f'fill="none" stroke="{s}" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"/>'
            )
            lines.append(f'    <line x1="{cx+sign*18:.1f}" y1="{y_m(0.02):.1f}" x2="{cx+sign*26:.1f}" y2="{y_m(0.02):.1f}" stroke="{p}" stroke-width="6" stroke-linecap="round"/>')
        # Compact tapered silver torso
        lines.append(
            f'    <polygon points="{cx-24:.1f},{y_m(1.06):.1f} {cx+24:.1f},{y_m(1.06):.1f} '
            f'{cx+15:.1f},{y_m(0.68):.1f} {cx-15:.1f},{y_m(0.68):.1f}" fill="{p}" stroke="#64748B" stroke-width="1.4"/>'
        )
        for sign in (-1, 1):
            lines.append(
                f'    <line x1="{cx+sign*25:.1f}" y1="{y_m(1.02):.1f}" x2="{cx+sign*34:.1f}" y2="{y_m(0.66):.1f}" '
                f'stroke="{s}" stroke-width="8" stroke-linecap="round"/>'
            )
        # Rounded square LED face-screen head + twin antenna ears
        lines.append(f'    <line x1="{cx-14:.1f}" y1="{y_m(1.30):.1f}" x2="{cx-26:.1f}" y2="{y_m(1.42):.1f}" stroke="{a}" stroke-width="3" stroke-linecap="round"/>')
        lines.append(f'    <line x1="{cx+14:.1f}" y1="{y_m(1.30):.1f}" x2="{cx+26:.1f}" y2="{y_m(1.42):.1f}" stroke="{a}" stroke-width="3" stroke-linecap="round"/>')
        lines.append(f'    <rect x="{cx-22:.1f}" y="{y_m(1.34):.1f}" width="44" height="{0.26*ppm:.1f}" rx="10" fill="{p}" stroke="#64748B" stroke-width="1.4"/>')
        lines.append(f'    <rect x="{cx-17:.1f}" y="{y_m(1.30):.1f}" width="34" height="{0.18*ppm:.1f}" rx="5" fill="#09111A"/>')
        lines.append(
            f'    <text x="{cx:.1f}" y="{y_m(1.19):.1f}" text-anchor="middle" fill="{a}" '
            f'font-family="Consolas, monospace" font-size="11" font-weight="700" filter="url(#softGlow)">PASS</text>'
        )

    elif rid == "gemini-scout":
        # Levitating Dual-Gyro Reconnaissance Drone (1.93m top, 0.95m hover)
        mid_y = y_m(1.42)
        # Ion hover plume below
        lines.append(
            f'    <polygon points="{cx-12:.1f},{y_m(1.06):.1f} {cx+12:.1f},{y_m(1.06):.1f} {cx:.1f},{y_m(0.55):.1f}" '
            f'fill="{a}" opacity="0.28" filter="url(#softGlow)"/>'
        )
        # Dorsal telemetry fin
        lines.append(f'    <polygon points="{cx-4:.1f},{y_m(1.93):.1f} {cx+8:.1f},{y_m(1.80):.1f} {cx-4:.1f},{y_m(1.76):.1f}" fill="{a}"/>')
        # Outer tilted gyro rings
        lines.append(
            f'    <ellipse cx="{cx:.1f}" cy="{mid_y:.1f}" rx="52" ry="18" transform="rotate(-24 {cx:.1f} {mid_y:.1f})" '
            f'fill="none" stroke="{p}" stroke-width="6"/>'
        )
        lines.append(
            f'    <ellipse cx="{cx:.1f}" cy="{mid_y:.1f}" rx="52" ry="18" transform="rotate(24 {cx:.1f} {mid_y:.1f})" '
            f'fill="none" stroke="{a}" stroke-width="3.5" filter="url(#softGlow)"/>'
        )
        # Pearlescent central sensor sphere + cobalt lens
        lines.append(f'    <circle cx="{cx:.1f}" cy="{mid_y:.1f}" r="28" fill="{p}" stroke="{s}" stroke-width="2"/>')
        lines.append(f'    <circle cx="{cx:.1f}" cy="{mid_y:.1f}" r="16" fill="{s}"/>')
        lines.append(f'    <circle cx="{cx:.1f}" cy="{mid_y:.1f}" r="10" fill="{a}" filter="url(#softGlow)"/>')
        lines.append(f'    <circle cx="{cx-3:.1f}" cy="{mid_y-3:.1f}" r="3" fill="#FFFFFF" opacity="0.85"/>')

    elif rid == "jarvis-prime":
        # Obsidian Titanium Android Steward (1.88m, hover 0.12m)
        # Dorsal hover repulsor vanes
        for sign in (-1, 1):
            lines.append(
                f'    <polygon points="{cx+sign*22:.1f},{y_m(1.56):.1f} {cx+sign*46:.1f},{y_m(1.72):.1f} '
                f'{cx+sign*40:.1f},{y_m(1.30):.1f} {cx+sign*22:.1f},{y_m(1.34):.1f}" fill="{s}" stroke="{a}" stroke-width="1.2"/>'
            )
        # Hovering articulated legs (floating 0.12m above floor)
        for sign in (-1, 1):
            lines.append(
                f'    <polygon points="{cx+sign*6:.1f},{y_m(0.95):.1f} {cx+sign*21:.1f},{y_m(0.95):.1f} '
                f'{cx+sign*16:.1f},{y_m(0.12):.1f} {cx+sign*6:.1f},{y_m(0.12):.1f}" fill="{p}" stroke="#334155" stroke-width="1.3"/>'
            )
        # Sleek obsidian torso + floating shoulder pauldrons
        lines.append(
            f'    <polygon points="{cx-30:.1f},{y_m(1.52):.1f} {cx+30:.1f},{y_m(1.52):.1f} '
            f'{cx+20:.1f},{y_m(0.94):.1f} {cx-20:.1f},{y_m(0.94):.1f}" fill="{p}" stroke="#475569" stroke-width="1.5"/>'
        )
        for sign in (-1, 1):
            lines.append(f'    <line x1="{cx+sign*34:.1f}" y1="{y_m(1.48):.1f}" x2="{cx+sign*40:.1f}" y2="{y_m(0.88):.1f}" stroke="{s}" stroke-width="9" stroke-linecap="round"/>')
        # Glowing chest arc-core
        lines.append(f'    <circle cx="{cx:.1f}" cy="{y_m(1.32):.1f}" r="11" fill="#082F49" stroke="{a}" stroke-width="2.5" filter="url(#softGlow)"/>')
        lines.append(f'    <circle cx="{cx:.1f}" cy="{y_m(1.32):.1f}" r="4.5" fill="{a}"/>')
        # Featureless obsidian helmet + floating cyan halo-visor ring
        lines.append(f'    <ellipse cx="{cx:.1f}" cy="{y_m(1.72):.1f}" rx="17" ry="22" fill="{p}" stroke="#475569" stroke-width="1.4"/>')
        lines.append(f'    <ellipse cx="{cx:.1f}" cy="{y_m(1.73):.1f}" rx="27" ry="7" fill="none" stroke="{a}" stroke-width="3" filter="url(#softGlow)"/>')
        lines.append(f'    <line x1="{cx-13:.1f}" y1="{y_m(1.73):.1f}" x2="{cx+13:.1f}" y2="{y_m(1.73):.1f}" stroke="{a}" stroke-width="3.5"/>')

    elif rid == "librarian-l5":
        # Brass & Glass Hover-Curator Sphere (1.62m top, 0.68m hover)
        mid_y = y_m(1.12)
        # Spire antenna
        lines.append(f'    <line x1="{cx:.1f}" y1="{y_m(1.42):.1f}" x2="{cx:.1f}" y2="{y_m(1.62):.1f}" stroke="{p}" stroke-width="3.5"/>')
        lines.append(f'    <circle cx="{cx:.1f}" cy="{y_m(1.62):.1f}" r="4.5" fill="{a}" filter="url(#softGlow)"/>')
        # Equatorial brass grav-ring
        lines.append(f'    <ellipse cx="{cx:.1f}" cy="{mid_y:.1f}" rx="50" ry="13" fill="none" stroke="{p}" stroke-width="4.5"/>')
        # Brass sphere core + mono-ocular aperture lens
        lines.append(f'    <circle cx="{cx:.1f}" cy="{mid_y:.1f}" r="31" fill="{p}" stroke="#A16207" stroke-width="2"/>')
        lines.append(f'    <circle cx="{cx:.1f}" cy="{mid_y:.1f}" r="16" fill="{s}" stroke="{a}" stroke-width="1.8"/>')
        lines.append(f'    <circle cx="{cx:.1f}" cy="{mid_y:.1f}" r="8" fill="{a}" filter="url(#softGlow)"/>')
        # Four orbiting crystalline memory prism shards
        for dx, dy in ((-48, -32), (48, -28), (-42, 34), (44, 30)):
            px, py = cx + dx, mid_y + dy
            lines.append(
                f'    <polygon points="{px:.1f},{py-13:.1f} {px+8:.1f},{py:.1f} {px:.1f},{py+13:.1f} {px-8:.1f},{py:.1f}" '
                f'fill="{a}" opacity="0.88" stroke="#FEF9C3" stroke-width="1" filter="url(#softGlow)"/>'
            )

    elif rid == "reel-scout":
        # Video-Memory Drone with Lens & Antenna Mast (1.52m top, 0.85m hover)
        mid_y = y_m(1.06)
        # Tall segmented telemetry mast
        lines.append(f'    <line x1="{cx+14:.1f}" y1="{y_m(1.18):.1f}" x2="{cx+14:.1f}" y2="{y_m(1.52):.1f}" stroke="#94A3B8" stroke-width="3"/>')
        lines.append(f'    <circle cx="{cx+14:.1f}" cy="{y_m(1.52):.1f}" r="5" fill="{a}" filter="url(#softGlow)"/>')
        # Twin shrouded hover rotor ducts
        for sign in (-1, 1):
            lines.append(f'    <ellipse cx="{cx+sign*38:.1f}" cy="{mid_y+4:.1f}" rx="18" ry="8" fill="{s}" stroke="#94A3B8" stroke-width="1.5"/>')
            lines.append(f'    <ellipse cx="{cx+sign*38:.1f}" cy="{mid_y+12:.1f}" rx="12" ry="3.5" fill="{a}" opacity="0.45"/>')
        # Compact cinema drone hull + wide-angle lens barrel
        lines.append(f'    <rect x="{cx-30:.1f}" y="{mid_y-20:.1f}" width="60" height="38" rx="10" fill="{p}" stroke="#64748B" stroke-width="1.5"/>')
        lines.append(f'    <circle cx="{cx:.1f}" cy="{mid_y:.1f}" r="18" fill="{s}" stroke="{a}" stroke-width="3" filter="url(#softGlow)"/>')
        lines.append(f'    <circle cx="{cx:.1f}" cy="{mid_y:.1f}" r="10" fill="#0B1018"/>')
        lines.append(f'    <circle cx="{cx-3:.1f}" cy="{mid_y-3:.1f}" r="3" fill="{a}"/>')

    elif rid == "studio-cam":
        # Tripod-Legged Broadcast Camera Bot (1.68m)
        # Three mechanical tripod legs
        lines.append(f'    <line x1="{cx:.1f}" y1="{y_m(1.12):.1f}" x2="{cx-42:.1f}" y2="{y_m(0.02):.1f}" stroke="{s}" stroke-width="8" stroke-linecap="round"/>')
        lines.append(f'    <line x1="{cx:.1f}" y1="{y_m(1.12):.1f}" x2="{cx+42:.1f}" y2="{y_m(0.02):.1f}" stroke="{s}" stroke-width="8" stroke-linecap="round"/>')
        lines.append(f'    <line x1="{cx:.1f}" y1="{y_m(1.12):.1f}" x2="{cx:.1f}" y2="{y_m(0.08):.1f}" stroke="{p}" stroke-width="7" stroke-linecap="round"/>')
        # Tripod stabilizer hub & yoke
        lines.append(f'    <rect x="{cx-16:.1f}" y="{y_m(1.22):.1f}" width="32" height="22" rx="4" fill="{p}" stroke="#64748B" stroke-width="1.3"/>')
        # Folding boom-light tool arm
        lines.append(f'    <polyline points="{cx+16:.1f},{y_m(1.26):.1f} {cx+46:.1f},{y_m(1.48):.1f} {cx+36:.1f},{y_m(1.68):.1f}" fill="none" stroke="{s}" stroke-width="4"/>')
        lines.append(f'    <circle cx="{cx+36:.1f}" cy="{y_m(1.68):.1f}" r="6" fill="{a}" filter="url(#softGlow)"/>')
        # Boxed cinema camera head + matte box + magenta REC bar
        lines.append(f'    <rect x="{cx-30:.1f}" y="{y_m(1.58):.1f}" width="60" height="44" rx="5" fill="{p}" stroke="#94A3B8" stroke-width="1.5"/>')
        lines.append(f'    <polygon points="{cx-18:.1f},{y_m(1.52):.1f} {cx+18:.1f},{y_m(1.52):.1f} {cx+22:.1f},{y_m(1.30):.1f} {cx-22:.1f},{y_m(1.30):.1f}" fill="{s}" stroke="#64748B" stroke-width="1.2"/>')
        lines.append(f'    <circle cx="{cx:.1f}" cy="{y_m(1.41):.1f}" r="13" fill="#090D16" stroke="{a}" stroke-width="2.5"/>')
        lines.append(f'    <rect x="{cx-22:.1f}" y="{y_m(1.62):.1f}" width="44" height="6" rx="2" fill="{a}" filter="url(#softGlow)"/>')

    elif rid == "radar-owl":
        # Perched Parabolic Dish Sentinel (1.58m)
        # Taloned perch legs
        for sign in (-1, 1):
            lines.append(f'    <line x1="{cx+sign*14:.1f}" y1="{y_m(0.56):.1f}" x2="{cx+sign*18:.1f}" y2="{y_m(0.04):.1f}" stroke="{s}" stroke-width="8" stroke-linecap="round"/>')
            lines.append(f'    <line x1="{cx+sign*8:.1f}" y1="{y_m(0.03):.1f}" x2="{cx+sign*28:.1f}" y2="{y_m(0.03):.1f}" stroke="{a}" stroke-width="4" stroke-linecap="round"/>')
        # Compact avian-mech torso + folded wing baffles
        lines.append(f'    <ellipse cx="{cx:.1f}" cy="{y_m(0.84):.1f}" rx="34" ry="48" fill="{p}" stroke="#64748B" stroke-width="1.5"/>')
        for sign in (-1, 1):
            lines.append(
                f'    <path d="M {cx+sign*24:.1f},{y_m(1.06):.1f} Q {cx+sign*46:.1f},{y_m(0.84):.1f} {cx+sign*22:.1f},{y_m(0.52):.1f}" '
                f'fill="{s}" stroke="#94A3B8" stroke-width="1.3"/>'
            )
        # Rotating parabolic radar dish head + crest antennae
        lines.append(f'    <line x1="{cx-16:.1f}" y1="{y_m(1.40):.1f}" x2="{cx-32:.1f}" y2="{y_m(1.58):.1f}" stroke="{a}" stroke-width="3"/>')
        lines.append(f'    <line x1="{cx+16:.1f}" y1="{y_m(1.40):.1f}" x2="{cx+32:.1f}" y2="{y_m(1.58):.1f}" stroke="{a}" stroke-width="3"/>')
        lines.append(f'    <circle cx="{cx:.1f}" cy="{y_m(1.30):.1f}" r="34" fill="{s}" stroke="{a}" stroke-width="2.5"/>')
        lines.append(f'    <circle cx="{cx:.1f}" cy="{y_m(1.30):.1f}" r="24" fill="{p}" stroke="#475569" stroke-width="1.2"/>')
        # Twin teal rangefinder optics (mechanical lenses)
        for sign in (-1, 1):
            lines.append(f'    <circle cx="{cx+sign*11:.1f}" cy="{y_m(1.30):.1f}" r="7.5" fill="#0B131E" stroke="{a}" stroke-width="2" filter="url(#softGlow)"/>')
            lines.append(f'    <circle cx="{cx+sign*11:.1f}" cy="{y_m(1.30):.1f}" r="3" fill="{a}"/>')

    elif rid == "career-scout":
        # Long-Stride Courier Bot with Document Satchel (1.74m)
        # Elongated carbon spring-blade legs
        for sign in (-1, 1):
            lines.append(
                f'    <path d="M {cx+sign*12:.1f},{y_m(0.92):.1f} Q {cx+sign*22:.1f},{y_m(0.48):.1f} {cx+sign*16:.1f},{y_m(0.02):.1f}" '
                f'fill="none" stroke="{s}" stroke-width="8" stroke-linecap="round"/>'
            )
            lines.append(f'    <line x1="{cx+sign*12:.1f}" y1="{y_m(0.02):.1f}" x2="{cx+sign*26:.1f}" y2="{y_m(0.02):.1f}" stroke="{a}" stroke-width="4" stroke-linecap="round"/>')
        # Side-slung armored document satchel pack
        lines.append(f'    <rect x="{cx+16:.1f}" y="{y_m(1.16):.1f}" width="26" height="44" rx="5" fill="{s}" stroke="{a}" stroke-width="1.8"/>')
        lines.append(f'    <line x1="{cx+20:.1f}" y1="{y_m(1.06):.1f}" x2="{cx+38:.1f}" y2="{y_m(1.06):.1f}" stroke="{a}" stroke-width="2"/>')
        # Lean aerodynamic torso
        lines.append(
            f'    <polygon points="{cx-24:.1f},{y_m(1.42):.1f} {cx+24:.1f},{y_m(1.42):.1f} '
            f'{cx+14:.1f},{y_m(0.90):.1f} {cx-14:.1f},{y_m(0.90):.1f}" fill="{p}" stroke="#71717A" stroke-width="1.4"/>'
        )
        # Dorsal courier beacon antenna
        lines.append(f'    <line x1="{cx-16:.1f}" y1="{y_m(1.42):.1f}" x2="{cx-22:.1f}" y2="{y_m(1.74):.1f}" stroke="#A1A1AA" stroke-width="2.5"/>')
        lines.append(f'    <circle cx="{cx-22:.1f}" cy="{y_m(1.74):.1f}" r="4.5" fill="{a}" filter="url(#softGlow)"/>')
        # Forward-swept aerodynamic visor helmet
        lines.append(
            f'    <polygon points="{cx-18:.1f},{y_m(1.66):.1f} {cx+22:.1f},{y_m(1.62):.1f} '
            f'{cx+18:.1f},{y_m(1.44):.1f} {cx-16:.1f},{y_m(1.44):.1f}" fill="{p}" stroke="#71717A" stroke-width="1.4"/>'
        )
        lines.append(f'    <line x1="{cx-12:.1f}" y1="{y_m(1.56):.1f}" x2="{cx+18:.1f}" y2="{y_m(1.54):.1f}" stroke="{a}" stroke-width="5" stroke-linecap="round" filter="url(#softGlow)"/>')

    elif rid == "founder-board":
        # Three Short Porcelain-and-Gold Pillar-Bots in Council Triad (1.36m center, 1.22m flanks)
        pillars = [(-38, 1.22, 22), (0, 1.36, 26), (38, 1.22, 22)]
        for dx, ph, pw in pillars:
            px = cx + dx
            top_y = y_m(ph)
            bot_y = y_m(0.12)
            # Hover base ring
            lines.append(f'    <ellipse cx="{px:.1f}" cy="{bot_y + 4:.1f}" rx="{pw*0.62:.1f}" ry="4" fill="{s}" opacity="0.8"/>')
            # Octagonal white porcelain pillar body
            lines.append(
                f'    <rect x="{px - pw/2:.1f}" y="{top_y + 20:.1f}" width="{pw}" height="{bot_y - top_y - 20:.1f}" '
                f'rx="6" fill="{p}" stroke="{s}" stroke-width="2"/>'
            )
            # Stepped gold antenna crown
            lines.append(f'    <rect x="{px - pw*0.36:.1f}" y="{top_y + 9:.1f}" width="{pw*0.72:.1f}" height="8" rx="2" fill="{s}"/>')
            lines.append(f'    <line x1="{px:.1f}" y1="{top_y + 9:.1f}" x2="{px:.1f}" y2="{top_y:.1f}" stroke="{s}" stroke-width="2.5"/>')
            lines.append(f'    <circle cx="{px:.1f}" cy="{top_y:.1f}" r="3.5" fill="{a}" filter="url(#softGlow)"/>')
            # Vertical glowing vote-slit
            lines.append(f'    <rect x="{px - 2.5:.1f}" y="{top_y + 34:.1f}" width="5" height="36" rx="2" fill="{a}" filter="url(#softGlow)"/>')

    elif rid == "repo-gardener":
        # Six-Legged Maintenance Hexapod Crawler (1.08m top)
        body_y = y_m(0.54)
        # Six articulated spider-mech legs (3 left, 3 right)
        for sign in (-1, 1):
            for knee_x, knee_y, foot_x in ((38, 0.72, 54), (48, 0.56, 62), (32, 0.42, 42)):
                lines.append(
                    f'    <polyline points="{cx+sign*22:.1f},{body_y:.1f} {cx+sign*knee_x:.1f},{y_m(knee_y):.1f} {cx+sign*foot_x:.1f},{y_m(0.02):.1f}" '
                    f'fill="none" stroke="{s}" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round"/>'
                )
        # Articulated dorsal pruning/welding tool arm
        lines.append(
            f'    <polyline points="{cx-8:.1f},{y_m(0.68):.1f} {cx-24:.1f},{y_m(0.96):.1f} {cx+6:.1f},{y_m(1.08):.1f}" '
            f'fill="none" stroke="{s}" stroke-width="5" stroke-linecap="round"/>'
        )
        lines.append(f'    <circle cx="{cx+6:.1f}" cy="{y_m(1.08):.1f}" r="5.5" fill="{a}" filter="url(#softGlow)"/>')
        # Branching antenna crown
        lines.append(f'    <line x1="{cx+12:.1f}" y1="{y_m(0.68):.1f}" x2="{cx+26:.1f}" y2="{y_m(0.94):.1f}" stroke="{a}" stroke-width="2.5"/>')
        # Low hexagonal carapace
        lines.append(
            f'    <polygon points="{cx-26:.1f},{y_m(0.70):.1f} {cx+26:.1f},{y_m(0.70):.1f} '
            f'{cx+38:.1f},{y_m(0.54):.1f} {cx+26:.1f},{y_m(0.38):.1f} '
            f'{cx-26:.1f},{y_m(0.38):.1f} {cx-38:.1f},{y_m(0.54):.1f}" fill="{p}" stroke="{a}" stroke-width="1.8"/>'
        )
        # Tri-cluster macro inspection optic pods
        for ox in (-13, 0, 13):
            lines.append(f'    <circle cx="{cx+ox:.1f}" cy="{body_y:.1f}" r="5" fill="{a}" filter="url(#softGlow)"/>')

    elif rid == "sentinel":
        # Shielded Vault Door-Guard Bastion (2.04m)
        # Armored omni-wheel base
        lines.append(f'    <rect x="{cx-44:.1f}" y="{y_m(0.24):.1f}" width="88" height="{0.22*ppm:.1f}" rx="8" fill="{s}" stroke="#52525B" stroke-width="1.5"/>')
        for wx in (-28, 0, 28):
            lines.append(f'    <circle cx="{cx+wx:.1f}" cy="{y_m(0.11):.1f}" r="11" fill="#09090B" stroke="#71717A" stroke-width="2"/>')
        # Jammer mast
        lines.append(f'    <line x1="{cx+26:.1f}" y1="{y_m(1.76):.1f}" x2="{cx+26:.1f}" y2="{y_m(2.04):.1f}" stroke="#71717A" stroke-width="3.5"/>')
        lines.append(f'    <circle cx="{cx+26:.1f}" cy="{y_m(2.04):.1f}" r="5" fill="{a}" filter="url(#softGlow)"/>')
        # Heavy monolithic torso
        lines.append(f'    <rect x="{cx-36:.1f}" y="{y_m(1.68):.1f}" width="72" height="{1.44*ppm:.1f}" rx="8" fill="{p}" stroke="#52525B" stroke-width="1.6"/>')
        # Twin integrated tower blast-shields flanking chassis
        for sign in (-1, 1):
            lines.append(
                f'    <polygon points="{cx+sign*34:.1f},{y_m(1.60):.1f} {cx+sign*58:.1f},{y_m(1.48):.1f} '
                f'{cx+sign*54:.1f},{y_m(0.32):.1f} {cx+sign*34:.1f},{y_m(0.26):.1f}" fill="{s}" stroke="{a}" stroke-width="1.6"/>'
            )
            lines.append(f'    <line x1="{cx+sign*45:.1f}" y1="{y_m(1.38):.1f}" x2="{cx+sign*45:.1f}" y2="{y_m(0.52):.1f}" stroke="{a}" stroke-width="2.5" opacity="0.75"/>')
        # Featureless chamfered blast dome + crimson T-slit scanner
        lines.append(
            f'    <polygon points="{cx-22:.1f},{y_m(1.94):.1f} {cx+22:.1f},{y_m(1.94):.1f} '
            f'{cx+26:.1f},{y_m(1.66):.1f} {cx-26:.1f},{y_m(1.66):.1f}" fill="{p}" stroke="#71717A" stroke-width="1.5"/>'
        )
        lines.append(f'    <rect x="{cx-16:.1f}" y="{y_m(1.85):.1f}" width="32" height="6" rx="1.5" fill="{a}" filter="url(#softGlow)"/>')
        lines.append(f'    <rect x="{cx-3:.1f}" y="{y_m(1.85):.1f}" width="6" height="20" rx="1.5" fill="{a}" filter="url(#softGlow)"/>')

    elif rid == "chrono":
        # Hourglass-Core Temporal Hover Unit (1.82m top, 0.28m hover)
        mid_y = y_m(1.00)
        # Tilted counter-rotating temporal gyro rings
        lines.append(
            f'    <ellipse cx="{cx:.1f}" cy="{mid_y:.1f}" rx="48" ry="16" transform="rotate(-22 {cx:.1f} {mid_y:.1f})" '
            f'fill="none" stroke="{a}" stroke-width="2.8" filter="url(#softGlow)"/>'
        )
        lines.append(
            f'    <ellipse cx="{cx:.1f}" cy="{mid_y:.1f}" rx="44" ry="14" transform="rotate(22 {cx:.1f} {mid_y:.1f})" '
            f'fill="none" stroke="#818CF8" stroke-width="2"/>'
        )
        # Twin-cone faceted hourglass chassis
        lines.append(
            f'    <polygon points="{cx-28:.1f},{y_m(1.48):.1f} {cx+28:.1f},{y_m(1.48):.1f} '
            f'{cx+7:.1f},{mid_y:.1f} {cx-7:.1f},{mid_y:.1f}" fill="{p}" stroke="{s}" stroke-width="1.6"/>'
        )
        lines.append(
            f'    <polygon points="{cx-7:.1f},{mid_y:.1f} {cx+7:.1f},{mid_y:.1f} '
            f'{cx+28:.1f},{y_m(0.38):.1f} {cx-28:.1f},{y_m(0.38):.1f}" fill="{p}" stroke="{s}" stroke-width="1.6"/>'
        )
        # Glowing violet temporal sand-core nexus
        lines.append(f'    <circle cx="{cx:.1f}" cy="{mid_y:.1f}" r="9" fill="{a}" filter="url(#softGlow)"/>')
        # Ringed celestial crown + forked chronometer antennae
        lines.append(f'    <ellipse cx="{cx:.1f}" cy="{y_m(1.62):.1f}" rx="20" ry="7" fill="none" stroke="{a}" stroke-width="3" filter="url(#softGlow)"/>')
        lines.append(f'    <line x1="{cx-10:.1f}" y1="{y_m(1.64):.1f}" x2="{cx-14:.1f}" y2="{y_m(1.82):.1f}" stroke="#C084FC" stroke-width="3" stroke-linecap="round"/>')
        lines.append(f'    <line x1="{cx+10:.1f}" y1="{y_m(1.64):.1f}" x2="{cx+14:.1f}" y2="{y_m(1.82):.1f}" stroke="#C084FC" stroke-width="3" stroke-linecap="round"/>')

    lines.append("  </g>")
    return lines


def render_robot_crew_lineup(bible: dict[str, Any]) -> str:
    width, height = 2720, 1120
    robots: list[dict[str, Any]] = bible["robots"]
    protagonist_h = float(bible["protagonist"]["proportions"]["height_m"])
    telemetry = bible["telemetry_status_colors"]
    factory_kit = bible["robot_factory_rules"]["modular_kit_counts"]
    gpu_budget = bible["robot_factory_rules"]["per_robot_gpu_budget"]

    ground_y = 770.0
    ppm = 248.0  # 2.30m -> 570px

    lines = _svg_header(
        width,
        height,
        "13-Robot Crew Concept & Palette Lineup Sheet (AGENTS.md R15)",
        "Orthographic scale lineup of all 13 non-human AI agent robots against the 1.78m Sudeep protagonist reference bar.",
    )
    lines.extend(
        [
            "  <defs>",
            '    <linearGradient id="lineupBg" x1="0%" y1="0%" x2="0%" y2="100%">',
            '      <stop offset="0%" stop-color="#090E16"/>',
            '      <stop offset="100%" stop-color="#111827"/>',
            "    </linearGradient>",
            '    <filter id="softGlow" x="-40%" y="-40%" width="180%" height="180%">',
            '      <feGaussianBlur stdDeviation="3.2" result="blur"/>',
            "      <feMerge>",
            '        <feMergeNode in="blur"/>',
            '        <feMergeNode in="SourceGraphic"/>',
            "      </feMerge>",
            "    </filter>",
            "  </defs>",
        ]
    )
    lines.append(f'  <rect width="{width}" height="{height}" fill="url(#lineupBg)"/>')

    # Header bar
    lines.append(f'  <rect x="0" y="0" width="{width}" height="86" fill="#060A11"/>')
    lines.append(f'  <line x1="0" y1="86" x2="{width}" y2="86" stroke="#38BDF8" stroke-width="2" opacity="0.65"/>')
    lines.append(
        '  <text x="44" y="38" fill="#F8FAFC" font-family="Segoe UI, Inter, Arial, sans-serif" font-size="25" font-weight="700">'
        "SUDEEP-DIGITALTWIN — 13-ROBOT CREW SILHOUETTE &amp; PALETTE BIBLE"
        "</text>"
    )
    lines.append(
        '  <text x="44" y="65" fill="#94A3B8" font-family="Consolas, monospace" font-size="13">'
        "SDT-IMG-001 · AGENTS.md R15 ENFORCED: SUDEEP IS THE SOLE HUMAN AVATAR · ALL 13 AGENTS ARE DISTINCT NON-HUMAN ROBOTS / DRONES / MECHS"
        "</text>"
    )
    lines.append(
        f'  <rect x="{width - 490}" y="20" width="446" height="46" rx="6" fill="#0F172A" stroke="#10B981" stroke-width="1.3"/>'
    )
    lines.append(
        f'  <text x="{width - 267}" y="48" text-anchor="middle" fill="#10B981" font-family="Consolas, monospace" font-size="13" font-weight="700">'
        f"ROBOT FACTORY: {factory_kit['total_combinations']:,} COMBOS · &lt;= {gpu_budget['mobile_max_triangles']:,} TRIS · &lt;= {gpu_budget['max_extra_draw_calls']} DRAW CALL"
        "</text>"
    )

    # Metric height grid (0.00m to 2.25m)
    lines.append('  <g id="scale-grid">')
    for step in range(0, 10):
        m = step * 0.25
        y = ground_y - m * ppm
        lines.append(
            f'    <line x1="88" y1="{y:.1f}" x2="{width - 36}" y2="{y:.1f}" '
            f'stroke="#1E293B" stroke-width="{"1.8" if step == 0 else "1.0"}"{" stroke-dasharray=\"5 7\"" if step > 0 else ""}/>'
        )
        lines.append(
            f'    <text x="78" y="{y + 4:.1f}" text-anchor="end" fill="#64748B" font-family="Consolas, monospace" font-size="11.5">'
            f"{m:.2f}m</text>"
        )

    # Prominent 1.78m Sudeep Reference Line across entire lineup
    ref_y = ground_y - protagonist_h * ppm
    lines.append(
        f'    <line x1="88" y1="{ref_y:.1f}" x2="{width - 36}" y2="{ref_y:.1f}" '
        f'stroke="#00E5FF" stroke-width="1.6" stroke-dasharray="10 6" opacity="0.72"/>'
    )
    lines.append(
        f'    <rect x="94" y="{ref_y - 22:.1f}" width="268" height="18" rx="3" fill="#091524" stroke="#00E5FF" stroke-width="0.9"/>'
    )
    lines.append(
        f'    <text x="228" y="{ref_y - 9:.1f}" text-anchor="middle" fill="#00E5FF" font-family="Consolas, monospace" font-size="10.5" font-weight="700">'
        f"SUDEEP PROTAGONIST REF ({protagonist_h:.2f}m)"
        "</text>"
    )
    lines.append("  </g>")

    # Leftmost Reference Column (Sudeep 1.78m scale bar)
    ref_cx = 165.0
    lines.extend(_draw_human_scale_ref(ref_cx, ground_y, ppm, protagonist_h))
    lines.append(
        f'  <rect x="{ref_cx - 64:.1f}" y="{ground_y + 22:.1f}" width="128" height="148" rx="7" fill="#0A1320" stroke="#00E5FF" stroke-width="1.2" stroke-dasharray="4 3"/>'
    )
    lines.append(f'  <rect x="{ref_cx - 64:.1f}" y="{ground_y + 22:.1f}" width="128" height="8" rx="3" fill="#00E5FF"/>')
    lines.append(
        f'  <text x="{ref_cx:.1f}" y="{ground_y + 52:.1f}" text-anchor="middle" fill="#00E5FF" font-family="Segoe UI, Inter, Arial, sans-serif" font-size="13.5" font-weight="700">SUDEEP (REF)</text>'
    )
    lines.append(
        f'  <text x="{ref_cx:.1f}" y="{ground_y + 70:.1f}" text-anchor="middle" fill="#94A3B8" font-family="Consolas, monospace" font-size="11">1.78m Scale Bar</text>'
    )
    lines.append(
        f'  <text x="{ref_cx:.1f}" y="{ground_y + 92:.1f}" text-anchor="middle" fill="#E2E8F0" font-family="Consolas, monospace" font-size="10.5">SOLE HUMAN</text>'
    )
    lines.append(
        f'  <text x="{ref_cx:.1f}" y="{ground_y + 110:.1f}" text-anchor="middle" fill="#64748B" font-family="Consolas, monospace" font-size="10">AGENTS.md R15</text>'
    )
    lines.append(
        f'  <text x="{ref_cx:.1f}" y="{ground_y + 132:.1f}" text-anchor="middle" fill="#64748B" font-family="Consolas, monospace" font-size="9.5">Q1 GTA-Realism</text>'
    )

    # Vertical separator between Sudeep scale ref and 13 robots
    lines.append(f'  <line x1="252" y1="112" x2="252" y2="{ground_y + 172:.1f}" stroke="#334155" stroke-width="1.5"/>')

    # Workforce group headers
    slot_w = 185.0
    first_robot_cx = 348.0
    builders_count = sum(1 for r in robots if r["workforce"] == "builders")
    operators_count = len(robots) - builders_count

    b_left = first_robot_cx - slot_w / 2 + 6
    b_width = builders_count * slot_w - 12
    o_left = first_robot_cx + builders_count * slot_w - slot_w / 2 + 6
    o_width = operators_count * slot_w - 12

    lines.append(f'  <rect x="{b_left:.1f}" y="106" width="{b_width:.1f}" height="28" rx="5" fill="#172033" stroke="#F59E0B" stroke-width="1.1"/>')
    lines.append(
        f'  <text x="{b_left + b_width/2:.1f}" y="125" text-anchor="middle" fill="#FBBF24" font-family="Consolas, monospace" font-size="12" font-weight="700">'
        f"BUILDER WORKFORCE ({builders_count})</text>"
    )
    lines.append(f'  <rect x="{o_left:.1f}" y="106" width="{o_width:.1f}" height="28" rx="5" fill="#111C2D" stroke="#38BDF8" stroke-width="1.1"/>')
    lines.append(
        f'  <text x="{o_left + o_width/2:.1f}" y="125" text-anchor="middle" fill="#38BDF8" font-family="Consolas, monospace" font-size="12" font-weight="700">'
        f"OPERATOR WORKFORCE ({operators_count})</text>"
    )

    # Draw all 13 robots side-by-side
    for idx, robot in enumerate(robots):
        cx = first_robot_cx + idx * slot_w
        accent = robot["palette"]["accent_hex"]
        h_m = float(robot["proportions"]["standing_height_m"])
        recipe = robot["factory_recipe"]

        # Subtle vertical bay guide
        lines.append(
            f'  <line x1="{cx:.1f}" y1="146" x2="{cx:.1f}" y2="{ground_y + 10:.1f}" stroke="#1E293B" stroke-width="1" stroke-dasharray="3 6"/>'
        )
        # Render custom non-human vector silhouette
        lines.extend(_draw_robot_silhouette(robot, cx, ground_y, ppm))

        # Height tick right above robot crown
        crown_y = ground_y - h_m * ppm
        lines.append(
            f'  <text x="{cx:.1f}" y="{crown_y - 10:.1f}" text-anchor="middle" fill="{accent}" font-family="Consolas, monospace" font-size="11" font-weight="700">'
            f"{h_m:.2f}m</text>"
        )

        # Callout card below ground line
        card_w = 170.0
        card_x = cx - card_w / 2
        card_y = ground_y + 22
        lines.append(
            f'  <rect x="{card_x:.1f}" y="{card_y:.1f}" width="{card_w:.1f}" height="148" rx="7" fill="#0D1420" stroke="#1E293B" stroke-width="1.2"/>'
        )
        lines.append(
            f'  <rect x="{card_x:.1f}" y="{card_y:.1f}" width="{card_w:.1f}" height="8" rx="3" fill="{accent}"/>'
        )
        lines.append(
            f'  <text x="{cx:.1f}" y="{card_y + 30:.1f}" text-anchor="middle" fill="#F8FAFC" font-family="Segoe UI, Inter, Arial, sans-serif" font-size="14" font-weight="700">'
            f"{escape(robot['display_name'])}</text>"
        )
        lines.append(
            f'  <text x="{cx:.1f}" y="{card_y + 47:.1f}" text-anchor="middle" fill="#94A3B8" font-family="Consolas, monospace" font-size="10.5">'
            f"{escape(robot['id'])} · {escape(robot['agent_id'])}</text>"
        )
        # Accent swatch pill
        lines.append(
            f'  <rect x="{cx - 46:.1f}" y="{card_y + 56:.1f}" width="92" height="18" rx="4" fill="#111C2D" stroke="{accent}" stroke-width="1"/>'
        )
        lines.append(
            f'  <circle cx="{cx - 33:.1f}" cy="{card_y + 65:.1f}" r="4.5" fill="{accent}"/>'
        )
        lines.append(
            f'  <text x="{cx + 8:.1f}" y="{card_y + 69:.1f}" text-anchor="middle" fill="#E2E8F0" font-family="Consolas, monospace" font-size="10">'
            f"{escape(accent)}</text>"
        )
        # Factory recipe line
        lines.append(
            f'  <text x="{cx:.1f}" y="{card_y + 94:.1f}" text-anchor="middle" fill="#CBD5E1" font-family="Consolas, monospace" font-size="9.8">'
            f"{escape(recipe['chassis'])} · {escape(recipe['head'])}</text>"
        )
        lines.append(
            f'  <text x="{cx:.1f}" y="{card_y + 109:.1f}" text-anchor="middle" fill="#94A3B8" font-family="Consolas, monospace" font-size="9.5">'
            f"{escape(recipe['locomotion'])} · {escape(recipe['back'])}</text>"
        )
        # Concise role wrap (2 short lines)
        role_short = robot["role"].split(":")[0] if ":" in robot["role"] else robot["role"]
        if len(role_short) > 25:
            role_short = role_short[:24].rstrip() + "…"
        lines.append(
            f'  <text x="{cx:.1f}" y="{card_y + 132:.1f}" text-anchor="middle" fill="#64748B" font-family="Segoe UI, Inter, Arial, sans-serif" font-size="10">'
            f"{escape(role_short)}</text>"
        )

    # Bottom Telemetry Status Legend Bar
    leg_y = 972
    lines.append(f'  <rect x="44" y="{leg_y}" width="{width - 88}" height="74" rx="8" fill="#0A101B" stroke="#1E293B" stroke-width="1.3"/>')
    lines.append(
        f'  <text x="68" y="{leg_y + 28}" fill="#E2E8F0" font-family="Consolas, monospace" font-size="12.5" font-weight="700">'
        "UNIVERSAL EMISSIVE TELEMETRY STATUS CODE (ALL 13 ROBOTS + ROBOT FACTORY):"
        "</text>"
    )
    tx = 68
    for state_key, info in telemetry.items():
        lines.append(f'  <circle cx="{tx + 8}" cy="{leg_y + 52}" r="6.5" fill="{info["hex"]}" filter="url(#softGlow)"/>')
        lines.append(
            f'  <text x="{tx + 22}" y="{leg_y + 56}" fill="#CBD5E1" font-family="Consolas, monospace" font-size="11.5">'
            f"{escape(state_key)}: {escape(info['label'])} ({escape(info['hex'])})</text>"
        )
        tx += 495

    # Footer
    lines.append(f'  <rect x="0" y="1066" width="{width}" height="54" fill="#060A11"/>')
    lines.append(f'  <line x1="0" y1="1066" x2="{width}" y2="1066" stroke="#1E293B" stroke-width="1.2"/>')
    lines.append(
        '  <text x="44" y="1098" fill="#94A3B8" font-family="Consolas, monospace" font-size="12">'
        "Sudeep-DigitalTwin · Art Direction Sheet 02/02 · 13 Distinct Non-Human Robot Archetypes · Source: apps/world/tools/art-direction/art-bible.json"
        "</text>"
    )
    lines.append(
        f'  <text x="{width - 44}" y="1098" text-anchor="end" fill="#64748B" font-family="Consolas, monospace" font-size="12">'
        "AGENTS.md R15 (Zero Human Features on Robots) · R19 (Owner-Authored / CC0) · R20 (agent-recipe.schema.json Aligned)"
        "</text>"
    )
    lines.append("</svg>")
    return "\n".join(lines) + "\n"


def generate_all_sheets(bible_path: Path = ART_BIBLE_PATH, out_dir: Path = DEFAULT_SHEETS_DIR) -> dict[str, Path]:
    bible = load_art_bible(bible_path)
    out_dir.mkdir(parents=True, exist_ok=True)
    outputs = {
        "sudeep-turnaround.svg": render_sudeep_turnaround(bible),
        "robot-crew-lineup.svg": render_robot_crew_lineup(bible),
    }
    written: dict[str, Path] = {}
    for name, content in outputs.items():
        ET.fromstring(content)  # Guarantee valid XML before writing
        target = out_dir / name
        target.write_text(content, encoding="utf-8", newline="\n")
        written[name] = target
    return written


def check_sheets_in_sync(bible_path: Path = ART_BIBLE_PATH, out_dir: Path = DEFAULT_SHEETS_DIR) -> list[str]:
    bible = load_art_bible(bible_path)
    expected = {
        "sudeep-turnaround.svg": render_sudeep_turnaround(bible),
        "robot-crew-lineup.svg": render_robot_crew_lineup(bible),
    }
    drifts: list[str] = []
    for name, content in expected.items():
        target = out_dir / name
        if not target.exists():
            drifts.append(f"missing: {name}")
        elif target.read_text(encoding="utf-8") != content:
            drifts.append(f"out-of-sync: {name}")
    return drifts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate deterministic SVG concept sheets from art-bible.json.")
    parser.add_argument("--bible", type=Path, default=ART_BIBLE_PATH, help="Path to art-bible.json")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_SHEETS_DIR, help="Output directory for SVG sheets")
    parser.add_argument("--check", action="store_true", help="Fail if generated SVG sheets differ from files on disk")
    args = parser.parse_args(argv)

    if args.check:
        drifts = check_sheets_in_sync(args.bible, args.out_dir)
        if drifts:
            for d in drifts:
                print(f"render_sheets: FAIL ({d})", file=sys.stderr)
            return 1
        print("render_sheets: PASS (2 SVG sheets match art-bible.json byte-for-byte)")
        return 0

    written = generate_all_sheets(args.bible, args.out_dir)
    for name, path in written.items():
        size = path.stat().st_size
        print(f"render_sheets: wrote {name} ({size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
