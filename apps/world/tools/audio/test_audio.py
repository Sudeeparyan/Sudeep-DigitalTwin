"""Verification suite for the Sudeep-DigitalTwin procedural audio pack (SDT-GEN-003)."""

from __future__ import annotations

import hashlib
import json
import math
import re
import shutil
import struct
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[4]
AUDIO_DIR = REPO_ROOT / "apps" / "world" / "public" / "audio"
MANIFEST_PATH = AUDIO_DIR / "manifest.json"
LICENCES_PATH = AUDIO_DIR / "licences.json"

MAX_PACK_BYTES = 1_572_864  # 1.5 MiB strict budget

REQUIRED_AMBIENT = {
    "ambient-nexus": 8.0,
    "ambient-archipelago": 8.0,
    "ambient-vault": 6.0,
}

REQUIRED_SFX = {
    "sfx-footstep",
    "sfx-jump",
    "sfx-portal",
    "sfx-door-unlock",
    "sfx-door-deny",
    "sfx-ui-click",
    "sfx-milestone",
    "sfx-coin",
}

ALL_REQUIRED_IDS = set(REQUIRED_AMBIENT) | REQUIRED_SFX


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _ffprobe_info(path: Path) -> dict:
    ffprobe = shutil.which("ffprobe")
    assert ffprobe is not None, "ffprobe is required to validate encoded Ogg streams"
    proc = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


def _decode_pcm_f32(path: Path) -> list[float]:
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None, "ffmpeg is required to decode Ogg audio"
    proc = subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(path),
            "-f",
            "f32le",
            "-ac",
            "2",
            "-ar",
            "44100",
            "pipe:1",
        ],
        capture_output=True,
        check=True,
    )
    raw = proc.stdout
    count = len(raw) // 4
    return list(struct.unpack(f"<{count}f", raw[: count * 4]))


@pytest.fixture(scope="module")
def manifest() -> dict:
    assert MANIFEST_PATH.is_file(), f"Missing manifest: {MANIFEST_PATH}"
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def licences() -> list[dict]:
    assert LICENCES_PATH.is_file(), f"Missing licences file: {LICENCES_PATH}"
    data = json.loads(LICENCES_PATH.read_text(encoding="utf-8"))
    assert isinstance(data, list) and len(data) > 0
    return data


def test_manifest_schema_and_required_tracks(manifest: dict) -> None:
    assert manifest["schema"] == "sdt.audio-manifest/1"
    assert manifest["budget_bytes"] == MAX_PACK_BYTES
    tracks = manifest["tracks"]
    assert isinstance(tracks, list)

    ids = [t["id"] for t in tracks]
    assert len(ids) == len(set(ids)), "Duplicate track IDs in manifest.json"
    assert ALL_REQUIRED_IDS.issubset(set(ids)), f"Missing required tracks: {ALL_REQUIRED_IDS - set(ids)}"

    required_fields = {"id", "file", "category", "duration_s", "bytes", "loop", "gain"}
    for t in tracks:
        missing = required_fields - set(t.keys())
        assert not missing, f"Track {t.get('id')} missing fields: {missing}"
        assert t["category"] in {"ambient", "sfx"}
        assert isinstance(t["duration_s"], (int, float)) and t["duration_s"] > 0
        assert isinstance(t["bytes"], int) and t["bytes"] > 0
        assert isinstance(t["loop"], bool)
        assert isinstance(t["gain"], (int, float)) and 0.0 < t["gain"] <= 1.0
        if t["category"] == "ambient":
            assert t["loop"] is True
        else:
            assert t["loop"] is False


def test_every_manifest_file_exists_valid_ogg_and_duration(manifest: dict) -> None:
    for track in manifest["tracks"]:
        file_path = AUDIO_DIR / track["file"]
        assert file_path.is_file(), f"Missing audio file: {track['file']}"
        assert file_path.suffix == ".ogg"

        # Verify Ogg container magic header ("OggS")
        header = file_path.read_bytes()[:4]
        assert header == b"OggS", f"{track['file']} does not start with OggS magic bytes: {header!r}"

        # Verify exact size and SHA-256 integrity
        actual_size = file_path.stat().st_size
        assert actual_size == track["bytes"], f"{track['file']} size mismatch: {actual_size} != {track['bytes']}"
        assert _sha256(file_path) == track["sha256"], f"{track['file']} sha256 mismatch"

        # Verify real stream metadata and non-zero duration via ffprobe
        info = _ffprobe_info(file_path)
        dur = float(info["format"]["duration"])
        assert math.isfinite(dur) and dur > 0.0, f"{track['file']} invalid duration: {dur}"
        assert abs(dur - track["duration_s"]) < 0.05, f"{track['file']} manifest duration mismatch"

        audio_streams = [s for s in info["streams"] if s.get("codec_type") == "audio"]
        assert len(audio_streams) == 1
        assert audio_streams[0]["codec_name"] in {"vorbis", "opus"}

        if track["id"] in REQUIRED_AMBIENT:
            expected_dur = REQUIRED_AMBIENT[track["id"]]
            assert abs(dur - expected_dur) < 0.05, f"{track['id']} expected {expected_dur}s loop, got {dur}s"


def test_loudness_and_audio_signal_quality(manifest: dict) -> None:
    for track in manifest["tracks"]:
        target = -18.0 if track["category"] == "ambient" else -14.0
        assert track["target_lufs"] == target
        assert abs(track["measured_lufs"] - target) <= 1.5, (
            f"{track['id']} loudness out of tolerance: {track['measured_lufs']} vs {target} LUFS"
        )

        # Decode PCM to confirm audible non-silent signal without NaN
        samples = _decode_pcm_f32(AUDIO_DIR / track["file"])
        assert len(samples) > 100
        peak = max(abs(s) for s in samples)
        rms = math.sqrt(sum(s * s for s in samples) / len(samples))
        assert math.isfinite(peak) and math.isfinite(rms)
        assert rms > 0.01, f"{track['id']} appears silent (rms={rms:.5f})"
        assert peak <= 1.05, f"{track['id']} excessive clipping (peak={peak:.4f})"

        # Ambient loops must wrap cleanly with minimal edge discontinuity
        if track["loop"]:
            # Compare L/R seam discontinuity between final stereo frame and initial stereo frame
            seam_diff_l = abs(samples[-2] - samples[0])
            seam_diff_r = abs(samples[-1] - samples[1])
            assert seam_diff_l < 0.08 and seam_diff_r < 0.08, (
                f"{track['id']} loop seam discontinuity too high: L={seam_diff_l:.4f}, R={seam_diff_r:.4f}"
            )


def test_total_pack_size_within_strict_budget(manifest: dict) -> None:
    all_files = [p for p in AUDIO_DIR.iterdir() if p.is_file()]
    assert len(all_files) >= len(ALL_REQUIRED_IDS) + 2
    total_bytes = sum(p.stat().st_size for p in all_files)
    assert total_bytes <= MAX_PACK_BYTES, (
        f"Audio pack exceeds 1.5 MiB budget: {total_bytes:,} > {MAX_PACK_BYTES:,} bytes"
    )
    assert manifest["total_pack_bytes"] == total_bytes
    assert manifest["total_audio_bytes"] == sum(t["bytes"] for t in manifest["tracks"])

    # Ensure no undeclared orphan .ogg files exist in apps/world/public/audio/
    disk_ogg = {p.name for p in AUDIO_DIR.glob("*.ogg")}
    manifest_ogg = {t["file"] for t in manifest["tracks"]}
    assert disk_ogg == manifest_ogg, f"Orphan or missing .ogg files: disk={disk_ogg} vs manifest={manifest_ogg}"


def test_every_track_listed_in_licences_json(manifest: dict, licences: list[dict]) -> None:
    by_id = {entry["id"]: entry for entry in licences}
    assert len(by_id) == len(licences), "Duplicate track IDs in licences.json"

    for track in manifest["tracks"]:
        tid = track["id"]
        assert tid in by_id, f"Track {tid} missing from licences.json"
        lic = by_id[tid]
        assert lic["file"] == track["file"]
        assert lic["path"] == f"audio/{track['file']}"
        assert lic["bytes"] == track["bytes"]
        assert lic["sha256"] == track["sha256"]
        assert lic["licence"] == "CC0-1.0"
        assert "owner" in lic["author"].lower() or "sudeep" in lic["author"].lower()
        assert "owner-authored" in lic["origin"].lower()


def test_no_local_paths_in_metadata() -> None:
    forbidden_re = re.compile(r"(?:[A-Za-z]:[\\/]Users[\\/]|/(?:Users|home)/)", re.IGNORECASE)
    for path in (MANIFEST_PATH, LICENCES_PATH):
        text = path.read_text(encoding="utf-8")
        assert forbidden_re.search(text) is None, f"Local absolute path found in {path.name}"
