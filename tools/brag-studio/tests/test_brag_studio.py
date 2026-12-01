"""End-to-end and unit tests for the Brag Studio pipeline (SDT-GEN-004, AGENTS.md R25)."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

BRAG_STUDIO_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
if str(BRAG_STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(BRAG_STUDIO_DIR))

import cli  # noqa: E402
from gates import (  # noqa: E402
    MAX_POSTER_BYTES,
    authorship_gate,
    fact_gate,
    find_repo_entry,
    privacy_gate,
    run_all_gates,
    self_watch_gate,
)
from publish import PublishRefusedError, publish_release  # noqa: E402
from render import AuthorshipRefusedError, build_storyboard, build_text_deliverables, render_trailer  # noqa: E402


# ---------------------------------------------------------------------------
# Gate 1: Authorship & Visibility Gate
# ---------------------------------------------------------------------------


def test_gate1_accepts_public_original_owner_repo() -> None:
    entry, cat_owner = find_repo_entry("DSA")
    assert entry is not None
    res = authorship_gate(entry, catalog_owner=cat_owner)
    assert res.passed is True, res.reasons
    assert res.details["repo"] == "DSA"
    assert res.details["owner"] == "Sudeeparyan"


def test_gate1_rejects_fork_from_repos_json_and_explicit_flag() -> None:
    fork_entry, cat_owner = find_repo_entry("DataScienceResources")
    assert fork_entry is not None
    res_catalog = authorship_gate(fork_entry, catalog_owner=cat_owner)
    assert res_catalog.passed is False
    assert any("fork" in r.lower() for r in res_catalog.reasons)

    explicit_fork = {
        "name": "BorrowedLib",
        "kind": "original",
        "fork": True,
        "visibility": "public",
        "url": "https://github.com/Sudeeparyan/BorrowedLib",
    }
    res_flag = authorship_gate(explicit_fork)
    assert res_flag.passed is False
    assert any("fork" in r.lower() for r in res_flag.reasons)


def test_gate1_rejects_private_repos() -> None:
    for variant in (
        {
            "name": "SecretLab",
            "kind": "original",
            "visibility": "private",
            "url": "https://github.com/Sudeeparyan/SecretLab",
        },
        {
            "name": "PrivateShellLab",
            "kind": "original",
            "visibility": "private-shell",
            "url": "https://github.com/Sudeeparyan/PrivateShellLab",
        },
        {
            "name": "FlagPrivate",
            "kind": "original",
            "visibility": "public",
            "private": True,
            "url": "https://github.com/Sudeeparyan/FlagPrivate",
        },
    ):
        res = authorship_gate(variant)
        assert res.passed is False
        assert any("public" in r.lower() or "private" in r.lower() for r in res.reasons)


def test_gate1_rejects_anonymous_and_other_owner_repos() -> None:
    res_none = authorship_gate(None)
    assert res_none.passed is False
    assert any("anonymous" in r.lower() for r in res_none.reasons)

    res_anon = authorship_gate({"kind": "original", "visibility": "public"})
    assert res_anon.passed is False
    assert any("anonymous" in r.lower() for r in res_anon.reasons)

    other_owner = {
        "name": "hello-world",
        "kind": "original",
        "visibility": "public",
        "owner": "octocat",
        "url": "https://github.com/octocat/hello-world",
    }
    res_other = authorship_gate(other_owner)
    assert res_other.passed is False
    assert any("octocat" in r.lower() for r in res_other.reasons)


# ---------------------------------------------------------------------------
# Gate 2: Privacy Scan Gate
# ---------------------------------------------------------------------------


def test_gate2_passes_clean_artifacts(tmp_path: Path) -> None:
    sb = tmp_path / "storyboard.json"
    nar = tmp_path / "narration.txt"
    sb.write_text(json.dumps({"repo": "TRACE", "title": "TRACE Agentic Engine"}), encoding="utf-8")
    nar.write_text("Meet TRACE by Sudeeparyan. Explore the public repository.\n", encoding="utf-8")
    res = privacy_gate([sb, nar])
    assert res.passed is True, res.reasons


def test_gate2_rejects_leaked_email_and_api_key(tmp_path: Path) -> None:
    # Build synthetic leak strings at runtime so neither source nor bytecode contains literals.
    fake_email = "@".join(["leaked.user", "corp-domain.org"])
    fake_sk = "".join(["sk", "-", "LiveSecretToken", "9876543210", "9876543210"])
    fake_aws = "".join(["AK", "IA", "0123456789", "ABCDEF"])

    nar = tmp_path / "narration.txt"
    nar.write_text(f"Contact {fake_email} for demo access.\n", encoding="utf-8")
    res_email = privacy_gate([nar])
    assert res_email.passed is False
    assert any("email" in r.lower() for r in res_email.reasons)

    meta = tmp_path / "metadata.json"
    meta.write_text(json.dumps({"token": fake_sk, "aws": fake_aws}), encoding="utf-8")
    res_key = privacy_gate([meta])
    assert res_key.passed is False
    assert any("api-key" in r.lower() for r in res_key.reasons)


# ---------------------------------------------------------------------------
# Gate 3: Fact-Grounding Gate (R19)
# ---------------------------------------------------------------------------


def test_gate3_passes_grounded_storyboard_and_copy() -> None:
    entry, _ = find_repo_entry("TRACE")
    assert entry is not None
    sb = build_storyboard(entry, fast=True)
    text_pack = build_text_deliverables(entry, sb)
    res = fact_gate(
        entry,
        storyboard=sb,
        narration=text_pack["narration_txt"],
        captions=text_pack["captions_srt"],
        share_copy=text_pack["share_copy_txt"],
        credits=text_pack["credits"],
    )
    assert res.passed is True, res.reasons


def test_gate3_rejects_fabricated_metrics_languages_and_files() -> None:
    entry, _ = find_repo_entry("TRACE")
    assert entry is not None
    sb = build_storyboard(entry, fast=True)

    # Fabricated star count in narration
    res_stars = fact_gate(entry, storyboard=sb, narration="TRACE has 4,200 stars on GitHub.")
    assert res_stars.passed is False
    assert any("star" in r.lower() for r in res_stars.reasons)

    # Fabricated fork count in share copy
    res_forks = fact_gate(entry, storyboard=sb, share_copy="Forked by developers with 88 forks.")
    assert res_forks.passed is False
    assert any("fork" in r.lower() for r in res_forks.reasons)

    # Fabricated language in prose
    res_lang = fact_gate(entry, storyboard=sb, narration="TRACE is built in Rust for zero-copy routing.")
    assert res_lang.passed is False
    assert any("rust" in r.lower() for r in res_lang.reasons)

    # Fabricated key file in structured claims
    bad_sb = json.loads(json.dumps(sb))
    bad_sb["claims"]["key_files"].append("nonexistent_kernel_driver.rs")
    res_file = fact_gate(entry, storyboard=bad_sb)
    assert res_file.passed is False
    assert any("nonexistent_kernel_driver.rs" in r for r in res_file.reasons)

    # Disallowed licence in credits
    bad_credits = [{"what": "Music", "author": "Unknown", "licence": "GPL-3.0", "url": None}]
    res_lic = fact_gate(entry, storyboard=sb, credits=bad_credits)
    assert res_lic.passed is False
    assert any("licence" in r.lower() for r in res_lic.reasons)


# ---------------------------------------------------------------------------
# End-to-End Real ffmpeg Render + Gate 4 Self-Watch + Publish Guard
# ---------------------------------------------------------------------------


def test_e2e_render_fast_mp4_webp_and_all_four_gates(tmp_path: Path) -> None:
    out_dir = tmp_path / "trace_render"
    result = render_trailer("TRACE", out_dir, fast=True)

    assert result["ok"] is True, result
    assert result["status"] == "waiting_for_owner_approval"
    assert result["width"] == 1280
    assert result["height"] == 720
    assert 18.0 <= float(result["duration_s"]) <= 24.0

    # Binary deliverables
    mp4_path = out_dir / "brag.mp4"
    poster_path = out_dir / "poster.webp"
    assert mp4_path.is_file() and mp4_path.stat().st_size > 10_000
    assert poster_path.is_file()
    assert 0 < poster_path.stat().st_size <= MAX_POSTER_BYTES

    # Text & metadata deliverables
    for fname in (
        "storyboard.json",
        "brag-plan.md",
        "narration.txt",
        "captions.srt",
        "share-copy.txt",
        "credits.json",
        "metadata.json",
        "self-watch-report.json",
    ):
        assert (out_dir / fname).is_file(), f"Missing deliverable {fname}"

    # Gate 4 keyframes & self-watch-report.json
    sw_report = json.loads((out_dir / "self-watch-report.json").read_text(encoding="utf-8"))
    assert sw_report["schema"] == "sdt.brag-self-watch/1"
    assert sw_report["all_automated_gates_passed"] is True
    assert sw_report["owner_approved"] is False
    assert sw_report["status"] == "waiting_for_owner_approval"
    assert len(sw_report["keyframes"]) == 4
    for kf in sw_report["keyframes"]:
        assert (out_dir / kf["file"]).is_file()
        assert kf["width"] == 1280 and kf["height"] == 720
        assert kf["non_blank"] is True
        assert kf["luma_std"] >= 8.0
        assert kf["entropy_bits"] >= 1.0

    # Ensure privacy scan also passes on self-watch-report.json itself (no local paths)
    report_priv = privacy_gate([out_dir / "self-watch-report.json"])
    assert report_priv.passed is True, report_priv.reasons

    # --- publish.py approval enforcement (R25) ---
    # 1. Refused when neither --owner-approved nor report approval is set
    with pytest.raises(PublishRefusedError, match="owner-approved"):
        publish_release(out_dir, dry_run=True, owner_approved=False)

    # 2. Refused when --owner-approved flag is passed but report still has owner_approved: false
    with pytest.raises(PublishRefusedError, match="owner_approved"):
        publish_release(out_dir, dry_run=True, owner_approved=True)

    # 3. Mark owner_approved: true in report, but omit --owner-approved flag -> still refused!
    sw_report["owner_approved"] = True
    (out_dir / "self-watch-report.json").write_text(json.dumps(sw_report, indent=2) + "\n", encoding="utf-8")
    with pytest.raises(PublishRefusedError, match="owner-approved"):
        publish_release(out_dir, dry_run=True, owner_approved=False)

    # 4. Both report owner_approved: true AND --owner-approved flag -> dry-run succeeds!
    pub = publish_release(out_dir, tag="trailers-2026.12", dry_run=True, owner_approved=True)
    assert pub["ok"] is True
    assert pub["dry_run"] is True
    assert pub["published"] is False
    manifest = pub["manifest_entry"]
    assert manifest["repo"] == "TRACE"
    assert manifest["poster"] == "trailers/TRACE.webp"
    assert 1 <= manifest["poster_bytes"] <= MAX_POSTER_BYTES
    assert re.match(
        r"^https://github\.com/Sudeeparyan/Sudeep-DigitalTwin/releases/download/trailers-[0-9]{4}\.[0-9]{2}/TRACE\.mp4$",
        manifest["video_url"],
    )
    assert manifest["gates"] == {
        "privacy_scan": True,
        "self_watch": True,
        "file_checks": True,
        "licences": True,
        "owner_approved": True,
    }

    # 5. Tampering narration with a fabricated star count causes publish re-check to REFUSE!
    nar_path = out_dir / "narration.txt"
    nar_path.write_text(nar_path.read_text(encoding="utf-8") + "\nNow with 9999 stars!\n", encoding="utf-8")
    with pytest.raises(PublishRefusedError, match="fact_gate"):
        publish_release(out_dir, tag="trailers-2026.12", dry_run=True, owner_approved=True)


def test_gate4_rejects_blank_black_and_short_videos(tmp_path: Path) -> None:
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None

    # Blank 20s black video -> must fail luma variance / entropy check
    black_mp4 = tmp_path / "black.mp4"
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=black:s=640x360:r=10:d=20",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            str(black_mp4),
        ],
        check=True,
    )
    res_black = self_watch_gate(black_mp4, out_dir=tmp_path / "black_out", repo="TRACE")
    assert res_black.passed is False
    assert any("blank" in r.lower() for r in res_black.reasons)

    # Short 5s colorful video -> must fail 18s <= d <= 24s duration check
    short_mp4 = tmp_path / "short.mp4"
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=s=640x360:r=10:d=5",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            str(short_mp4),
        ],
        check=True,
    )
    res_short = self_watch_gate(short_mp4, out_dir=tmp_path / "short_out", repo="TRACE")
    assert res_short.passed is False
    assert any("duration" in r.lower() for r in res_short.reasons)


def test_render_refuses_fork_before_creating_video(tmp_path: Path) -> None:
    out_dir = tmp_path / "fork_out"
    with pytest.raises(AuthorshipRefusedError):
        render_trailer("DataScienceResources", out_dir, fast=True)
    assert not (out_dir / "brag.mp4").exists()


def test_cli_smoke_fork_refusal_and_list_eligible(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    rc_fork = cli.main(["render", "--repo", "DataScienceResources", "--out", str(tmp_path / "f"), "--fast"])
    assert rc_fork == 1
    out_fork = json.loads(capsys.readouterr().out)
    assert out_fork["ok"] is False

    rc_list = cli.main(["list-eligible", "--flagship-only"])
    assert rc_list == 0
    out_list = json.loads(capsys.readouterr().out)
    assert out_list["count"] == 12
    assert any(r["name"] == "DSA" for r in out_list["repos"])
