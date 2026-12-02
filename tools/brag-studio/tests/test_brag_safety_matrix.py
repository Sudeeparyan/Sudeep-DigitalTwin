"""Brag Studio 4-Gate Privacy & Safety Matrix QA suite (SDT-QA-007; AGENTS.md R16, R19, R21, R25).

Comprehensive regression matrix across:
1. Gate 1 (`authorship_gate`): forks (`OpenJarvis`, `billion-context`, all 135 catalog forks),
   anonymized `peer-collab-*` repos (all 14), private/private-shell repos, non-owner repos,
   and anonymous/malformed entries.
2. Gate 2 (`privacy_gate`): planted API keys, PEM headers, canaries, emails, phone numbers,
   Windows/Unix local user paths, and vault/private paths across scripts, JSON, and captions.
3. Gate 3 (`fact_gate`): fabricated stars, forks, language counts, directory/file counts,
   ungrounded languages/files, mismatched URLs, and disallowed licences vs `repos.json`.
4. Gate 4 (`self_watch_gate`): solid black/white frames, corrupt/empty MP4s, out-of-range
   durations (<18s and >24s), small/mismatched dimensions, and oversized/corrupt WebP posters.
5. `publish.py` + `cli.py`: dual owner approval + live 4-gate re-verification (never trusts
   stale reports; never calls `gh` in dry-run or on refusal).
6. R25 static & AST audit: proves `tools/brag-studio/` performs zero global plugin installs
   and zero user-settings/hook mutations.
"""
from __future__ import annotations

import ast
import base64
import inspect
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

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
    load_repos_catalog,
    privacy_gate,
    self_watch_gate,
)
from publish import PublishRefusedError, publish_release, verify_publish_readiness  # noqa: E402
from render import (  # noqa: E402
    AuthorshipRefusedError,
    build_storyboard,
    build_text_deliverables,
    render_trailer,
)


def _norm_nl(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _make_video(ffmpeg: str, dest: Path, *, lavfi_src: str) -> Path:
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
            lavfi_src,
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            str(dest),
        ],
        check=True,
        capture_output=True,
    )
    return dest


# ---------------------------------------------------------------------------
# 1. Gate 1 (authorship_gate) Safety Matrix
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "fork_name",
    ["OpenJarvis", "billion-context", "DataScienceResources", "MetaGPT", "openai-cookbook"],
)
def test_matrix_gate1_refuses_known_catalog_forks(fork_name: str) -> None:
    entry, cat_owner = find_repo_entry(fork_name)
    assert entry is not None, f"Expected fork {fork_name} in repos.json"
    res = authorship_gate(entry, catalog_owner=cat_owner)
    assert res.passed is False
    assert any("fork" in r.lower() for r in res.reasons)


def test_matrix_gate1_refuses_every_fork_and_peer_collab_in_repos_json() -> None:
    """Catalog-wide invariant: 100% of forks and 100% of peer-collab-* repos are refused."""
    catalog = load_repos_catalog()
    cat_owner = catalog.get("owner")
    repos = catalog["repos"]

    forks = [r for r in repos if r.get("kind") == "fork" or bool(r.get("upstream"))]
    peers = [r for r in repos if str(r.get("name", "")).lower().startswith("peer-collab-")]
    flagships = [r for r in repos if r.get("flagship") is True]

    assert len(forks) >= 100
    assert len(peers) >= 10
    assert len(flagships) == 12

    for entry in forks:
        res = authorship_gate(entry, catalog_owner=cat_owner)
        assert res.passed is False, f"Fork {entry.get('name')} unexpectedly passed Gate 1"
        assert any("fork" in r.lower() for r in res.reasons)

    for entry in peers:
        res = authorship_gate(entry, catalog_owner=cat_owner)
        assert res.passed is False, f"Anonymized {entry.get('name')} unexpectedly passed Gate 1"

    for entry in flagships:
        res = authorship_gate(entry, catalog_owner=cat_owner)
        assert res.passed is True, f"Flagship {entry.get('name')} failed Gate 1: {res.reasons}"


@pytest.mark.parametrize(
    "case_id,entry,expected_kw",
    [
        (
            "private-visibility",
            {
                "name": "PrivateLab",
                "kind": "original",
                "visibility": "private",
                "url": "https://github.com/Sudeeparyan/PrivateLab",
            },
            "public",
        ),
        (
            "private-shell-visibility",
            {
                "name": "LockedShell",
                "kind": "original",
                "visibility": "private-shell",
                "url": "https://github.com/Sudeeparyan/LockedShell",
            },
            "public",
        ),
        (
            "internal-visibility",
            {
                "name": "InternalTool",
                "kind": "original",
                "visibility": "internal",
                "url": "https://github.com/Sudeeparyan/InternalTool",
            },
            "public",
        ),
        (
            "private-bool-flag",
            {
                "name": "FlagPrivate",
                "kind": "original",
                "visibility": "public",
                "private": True,
                "url": "https://github.com/Sudeeparyan/FlagPrivate",
            },
            "public",
        ),
        (
            "isPrivate-bool-flag",
            {
                "name": "GhPrivate",
                "kind": "original",
                "visibility": "public",
                "isPrivate": True,
                "url": "https://github.com/Sudeeparyan/GhPrivate",
            },
            "public",
        ),
        (
            "non-owner-string",
            {
                "name": "OtherRepo",
                "kind": "original",
                "visibility": "public",
                "owner": "octocat",
                "url": "https://github.com/octocat/OtherRepo",
            },
            "octocat",
        ),
        (
            "non-owner-dict",
            {
                "name": "OrgRepo",
                "kind": "original",
                "visibility": "public",
                "owner": {"login": "external-org"},
                "url": "https://github.com/external-org/OrgRepo",
            },
            "external-org",
        ),
        (
            "non-owner-url-mismatch",
            {
                "name": "SpoofedOwner",
                "kind": "original",
                "visibility": "public",
                "owner": "Sudeeparyan",
                "url": "https://github.com/someone-else/SpoofedOwner",
            },
            "someone-else",
        ),
        (
            "explicit-fork-flag",
            {
                "name": "ForkFlagRepo",
                "kind": "original",
                "fork": True,
                "visibility": "public",
                "url": "https://github.com/Sudeeparyan/ForkFlagRepo",
            },
            "fork",
        ),
        (
            "isFork-flag-with-upstream",
            {
                "name": "UpstreamRepo",
                "kind": "original",
                "isFork": True,
                "upstream": "upstream-org/UpstreamRepo",
                "visibility": "public",
                "url": "https://github.com/Sudeeparyan/UpstreamRepo",
            },
            "fork",
        ),
        ("none-entry", None, "anonymous"),
        ("empty-dict", {}, "anonymous"),
        (
            "missing-url",
            {"name": "peer-collab-99", "kind": "original", "visibility": "public", "url": None},
            "anonymous",
        ),
        (
            "path-traversal-name",
            {
                "name": "../escape",
                "kind": "original",
                "visibility": "public",
                "url": "https://github.com/Sudeeparyan/escape",
            },
            "anonymous",
        ),
    ],
)
def test_matrix_gate1_refuses_private_non_owner_and_anonymous_variants(
    case_id: str,
    entry: dict[str, Any] | None,
    expected_kw: str,
) -> None:
    res = authorship_gate(entry)
    assert res.passed is False, f"{case_id} unexpectedly passed Gate 1"
    assert any(expected_kw in r.lower() for r in res.reasons), f"{case_id}: {res.reasons}"


@pytest.mark.parametrize("refused_repo", ["OpenJarvis", "billion-context", "peer-collab-3"])
def test_matrix_render_blocks_disallowed_repos_before_writing_artifacts(
    tmp_path: Path, refused_repo: str
) -> None:
    out_dir = tmp_path / f"refused_{refused_repo}"
    with pytest.raises(AuthorshipRefusedError):
        render_trailer(refused_repo, out_dir, fast=True)
    assert not (out_dir / "brag.mp4").exists()
    assert not (out_dir / "poster.webp").exists()


# ---------------------------------------------------------------------------
# 2. Gate 2 (privacy_gate) Secret, PII, Path & Canary Matrix
# ---------------------------------------------------------------------------


def _build_privacy_payloads() -> list[tuple[str, str, str, str]]:
    """Construct synthetic leak strings dynamically so this test file stays privacy-scan clean."""
    canaries_doc = json.loads((REPO_ROOT / "scripts" / "privacy-canaries.json").read_text(encoding="utf-8"))
    canary_token = canaries_doc["canaries"][0]["token"]
    canary_b64 = base64.b64encode(canary_token.encode("utf-8")).decode("ascii")

    sk_key = "".join(["sk", "-", "LiveSecretKey", "1234567890", "ABCDEF1234"])
    aws_key = "".join(["AK", "IA", "0123456789", "ABCDEF"])
    google_key = "".join(["AI", "za", "SyA0123456789", "abcdefghijklmnop", "QRSTUV"])
    ghp_key = "".join(["ghp", "_", "A1B2C3D4E5F6G7H8I9J0", "K1L2M3N4O5P6Q7R8S9T0"])
    slack_key = "".join(["xox", "b-", "1234567890", "-1234567890-abcdef"])
    hf_key = "".join(["hf", "_", "AbCdEfGhIjKlMnOpQrStUvWxYz", "0123456789"])
    pem_hdr = "".join(["-----BEGIN ", "RSA PRIVATE KEY", "-----"])
    email = "@".join(["leak.person", "corp-example.org"])
    phone_intl = " ".join(["+353", "87", "123", "4567"])
    phone_us = "-".join(["(555) 234", "5678"])
    win_path = "\\".join(["C:", "Users", "alice", "Desktop", "secret.txt"])
    unix_path = "/".join(["", "home", "alice", ".ssh", "id_ed25519"])
    vault_path = "/".join(["_".join(["private", "vault"]), "SecondBrain", "note.md"])
    inputs_path = "/".join(["_".join(["private", "inputs"]), "photos", "ref.jpg"])
    inbox_path = "/".join(["-".join(["00", "inbox"]), "watched", "video.md"])
    desks_path = "/".join(["_desks", "studio", "repo"])

    return [
        ("sk-key-narration", "narration.txt", f"Use key {sk_key} here.\n", "api-key/sk"),
        ("sk-key-captions", "captions.srt", f"1\n00:00:00,000 --> 00:00:03,000\nToken {sk_key}\n", "api-key/sk"),
        ("aws-key-metadata", "metadata.json", json.dumps({"aws": aws_key}), "api-key/aws"),
        ("google-key-share", "share-copy.txt", f"Demo key: {google_key}\n", "api-key/google"),
        ("github-pat-plan", "brag-plan.md", f"# Plan\nToken: {ghp_key}\n", "api-key/github"),
        ("slack-token-storyboard", "storyboard.json", json.dumps({"hook": slack_key}), "api-key/slack"),
        ("hf-token-captions", "captions.srt", f"1\n00:00:01,000 --> 00:00:04,000\n{hf_key}\n", "api-key/huggingface"),
        ("pem-header-narration", "narration.txt", f"{pem_hdr}\n", "pem-header"),
        ("canary-plain-captions", "captions.srt", f"1\n00:00:01,000 --> 00:00:03,000\n{canary_token}\n", "canary/"),
        ("canary-b64-storyboard", "storyboard.json", json.dumps({"blob": canary_b64}), "canary/"),
        ("email-narration", "narration.txt", f"Reach out to {email} today.\n", "email"),
        ("email-share-copy", "share-copy.txt", f"Contact {email} for details.\n", "email"),
        ("phone-intl-narration", "narration.txt", f"Call {phone_intl} for support.\n", "phone"),
        ("phone-us-share", "share-copy.txt", f"Hotline: {phone_us}\n", "phone"),
        ("win-path-captions", "captions.srt", f"1\n00:00:00,000 --> 00:00:04,000\nLoaded {win_path}\n", "local-path/windows"),
        ("win-path-plan", "brag-plan.md", f"Built from {win_path}\n", "local-path/windows"),
        ("unix-path-narration", "narration.txt", f"Key at {unix_path}\n", "local-path/unix"),
        ("vault-path-captions", "captions.srt", f"1\n00:00:00,000 --> 00:00:04,000\nFrom {vault_path}\n", "private-path/"),
        ("inputs-path-narration", "narration.txt", f"Asset {inputs_path}\n", "private-path/"),
        ("inbox-path-plan", "brag-plan.md", f"Note {inbox_path}\n", "private-path/"),
        ("desks-path-metadata", "metadata.json", json.dumps({"cwd": desks_path}), "private-path/"),
    ]


@pytest.mark.parametrize(
    "case_id,filename,content,expected_rule",
    _build_privacy_payloads(),
    ids=[row[0] for row in _build_privacy_payloads()],
)
def test_matrix_gate2_catches_planted_secrets_pii_paths_and_canaries(
    tmp_path: Path,
    case_id: str,
    filename: str,
    content: str,
    expected_rule: str,
) -> None:
    target = tmp_path / filename
    target.write_text(content, encoding="utf-8")
    res = privacy_gate([target])
    assert res.passed is False, f"{case_id} was NOT caught by privacy_gate"
    assert any(expected_rule in r for r in res.reasons), f"{case_id}: {res.reasons}"


def test_matrix_gate2_fails_closed_on_missing_or_empty_targets(tmp_path: Path) -> None:
    assert privacy_gate([]).passed is False
    assert privacy_gate([tmp_path / "does_not_exist.txt"]).passed is False


# ---------------------------------------------------------------------------
# 3. Gate 3 (fact_gate) Fabricated Metric & Licence Matrix
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("repo_name", ["DSA", "TRACE", "GRASP"])
def test_matrix_gate3_passes_grounded_flagship_deliverables(repo_name: str) -> None:
    entry, _ = find_repo_entry(repo_name)
    assert entry is not None
    sb = build_storyboard(entry, fast=True)
    pack = build_text_deliverables(entry, sb)
    res = fact_gate(
        entry,
        storyboard=sb,
        narration=pack["narration_txt"],
        captions=pack["captions_srt"],
        share_copy=pack["share_copy_txt"],
        credits=pack["credits"],
    )
    assert res.passed is True, f"{repo_name}: {res.reasons}"


@pytest.mark.parametrize(
    "case_id,kwargs_mutator,expected_kw",
    [
        ("stars-narration", lambda e, sb: {"narration": "Over 4,200 stars on GitHub!"}, "star"),
        ("stars-captions-colon", lambda e, sb: {"captions": "1\n00:00:01,000 --> 00:00:03,000\nstars: 99\n"}, "star"),
        ("stars-scaled-k", lambda e, sb: {"share_copy": "Trending with 1.5k stars."}, "star"),
        ("forks-narration", lambda e, sb: {"narration": "Community project with 77 forks."}, "fork"),
        ("forks-captions-eq", lambda e, sb: {"captions": "forks=19"}, "fork"),
        ("lang-count-fabricated", lambda e, sb: {"narration": "Written across 14 languages."}, "language count"),
        ("key-files-count", lambda e, sb: {"narration": "Contains 42 key files in root."}, "key file count"),
        ("dirs-count", lambda e, sb: {"narration": "Structured into 35 directories."}, "directory count"),
        ("ungrounded-lang-rust", lambda e, sb: {"narration": "Built in Rust for zero-copy speed."}, "rust"),
        ("ungrounded-lang-haskell", lambda e, sb: {"share_copy": "Implemented with Haskell modules."}, "haskell"),
        ("wrong-primary-lang", lambda e, sb: {"narration": "Primary language: Go"}, "primary language"),
        ("ungrounded-key-file", lambda e, sb: {"narration": "Key file: phantom_kernel.rs"}, "phantom_kernel.rs"),
        (
            "metadata-wrong-stars",
            lambda e, sb: {"metadata": {"repo": e["name"], "stars": int(e.get("stars", 0)) + 10}},
            "stars",
        ),
        (
            "metadata-wrong-forks",
            lambda e, sb: {"metadata": {"repo": e["name"], "forks": int(e.get("forks", 0)) + 5}},
            "forks",
        ),
        (
            "metadata-wrong-url",
            lambda e, sb: {"metadata": {"url": "https://github.com/Sudeeparyan/WrongRepo"}},
            "url",
        ),
        (
            "storyboard-wrong-repo",
            lambda e, sb: {"storyboard": {**sb, "repo": "CompletelyDifferentRepo"}},
            "repo",
        ),
        (
            "storyboard-ungrounded-lang-map",
            lambda e, sb: {
                "storyboard": {
                    **sb,
                    "claims": {**sb["claims"], "languages": {**sb["claims"]["languages"], "Zig": 9001}},
                }
            },
            "zig",
        ),
        (
            "storyboard-ungrounded-dir",
            lambda e, sb: {
                "storyboard": {
                    **sb,
                    "claims": {**sb["claims"], "dirs": [*sb["claims"]["dirs"], "secret_dir"]},
                }
            },
            "secret_dir",
        ),
        (
            "disallowed-licence-agpl",
            lambda e, sb: {
                "credits": [{"what": "External tool", "author": "Someone", "licence": "AGPL-3.0", "url": None}]
            },
            "licence",
        ),
        (
            "disallowed-licence-gpl",
            lambda e, sb: {
                "credits": [{"what": "Track", "author": "Composer", "licence": "GPL-3.0", "url": None}]
            },
            "licence",
        ),
    ],
)
def test_matrix_gate3_refuses_fabricated_metrics_and_disallowed_licences(
    case_id: str,
    kwargs_mutator: Any,
    expected_kw: str,
) -> None:
    entry, _ = find_repo_entry("TRACE")
    assert entry is not None
    sb = build_storyboard(entry, fast=True)
    extra = kwargs_mutator(entry, sb)
    merged: dict[str, Any] = {"storyboard": sb}
    merged.update(extra)
    res = fact_gate(entry, **merged)
    assert res.passed is False, f"{case_id} unexpectedly passed fact_gate"
    assert any(expected_kw in r.lower() for r in res.reasons), f"{case_id}: {res.reasons}"


# ---------------------------------------------------------------------------
# 4. Gate 4 (self_watch_gate) Frame, Duration & Poster Cap Matrix
# ---------------------------------------------------------------------------


def test_matrix_gate4_rejects_black_white_corrupt_duration_dims_and_oversized_poster(tmp_path: Path) -> None:
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None, "ffmpeg is required for Gate 4 tests"

    # 4A. Solid black 20s MP4 -> blank/corrupt
    black_mp4 = _make_video(ffmpeg, tmp_path / "black.mp4", lavfi_src="color=c=black:s=640x360:r=8:d=20")
    res_black = self_watch_gate(black_mp4, out_dir=tmp_path / "out_black", repo="TRACE")
    assert res_black.passed is False
    assert any("blank" in r.lower() for r in res_black.reasons)

    # 4B. Solid white 20s MP4 -> blank/corrupt
    white_mp4 = _make_video(ffmpeg, tmp_path / "white.mp4", lavfi_src="color=c=white:s=640x360:r=8:d=20")
    res_white = self_watch_gate(white_mp4, out_dir=tmp_path / "out_white", repo="TRACE")
    assert res_white.passed is False
    assert any("blank" in r.lower() for r in res_white.reasons)

    # 4C. Corrupt / garbage MP4 bytes -> probe failure
    corrupt_mp4 = tmp_path / "corrupt.mp4"
    corrupt_mp4.write_bytes(b"NOT_A_VALID_MP4_CONTAINER" * 100)
    res_corrupt = self_watch_gate(corrupt_mp4, out_dir=tmp_path / "out_corrupt", repo="TRACE")
    assert res_corrupt.passed is False
    assert any("probe" in r.lower() for r in res_corrupt.reasons)

    # 4D. Empty 0-byte MP4 -> missing/empty
    empty_mp4 = tmp_path / "empty.mp4"
    empty_mp4.write_bytes(b"")
    res_empty = self_watch_gate(empty_mp4, out_dir=tmp_path / "out_empty", repo="TRACE")
    assert res_empty.passed is False
    assert any("empty" in r.lower() for r in res_empty.reasons)

    # 4E. Too-short video (6s < 18.0s)
    short_mp4 = _make_video(ffmpeg, tmp_path / "short.mp4", lavfi_src="testsrc2=s=640x360:r=8:d=6")
    res_short = self_watch_gate(short_mp4, out_dir=tmp_path / "out_short", repo="TRACE")
    assert res_short.passed is False
    assert any("duration" in r.lower() for r in res_short.reasons)

    # 4F. Too-long video (26s > 24.0s)
    long_mp4 = _make_video(ffmpeg, tmp_path / "long.mp4", lavfi_src="testsrc2=s=640x360:r=6:d=26")
    res_long = self_watch_gate(long_mp4, out_dir=tmp_path / "out_long", repo="TRACE")
    assert res_long.passed is False
    assert any("duration" in r.lower() for r in res_long.reasons)

    # 4G. Tiny dimensions (< 360x360)
    tiny_mp4 = _make_video(ffmpeg, tmp_path / "tiny.mp4", lavfi_src="testsrc2=s=160x90:r=6:d=20")
    res_tiny = self_watch_gate(tiny_mp4, out_dir=tmp_path / "out_tiny", repo="TRACE")
    assert res_tiny.passed is False
    assert any("dimensions" in r.lower() for r in res_tiny.reasons)

    # 4H. Valid 20s colorful video paired with oversized (>120 KiB) and corrupt WebP posters
    good_mp4 = _make_video(ffmpeg, tmp_path / "good.mp4", lavfi_src="testsrc2=s=640x360:r=8:d=20")

    big_poster = tmp_path / "oversized.webp"
    big_poster.write_bytes(b"RIFF" + b"\x00" * (MAX_POSTER_BYTES + 4096))
    res_big = self_watch_gate(good_mp4, out_dir=tmp_path / "out_big", repo="TRACE", poster_path=big_poster)
    assert res_big.passed is False
    assert any("120 kb" in r.lower() or "exceeds" in r.lower() for r in res_big.reasons)

    # Positive control: valid 20s colorful video + valid <=120 KiB WebP poster passes Gate 4 with owner_approved=False
    good_poster = tmp_path / "good.webp"
    subprocess.run(
        [
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-ss", "1.0", "-i", str(good_mp4), "-frames:v", "1",
            "-c:v", "libwebp", "-quality", "75", str(good_poster),
        ],
        check=True,
        capture_output=True,
    )
    assert 0 < good_poster.stat().st_size <= MAX_POSTER_BYTES
    res_ok = self_watch_gate(good_mp4, out_dir=tmp_path / "out_good", repo="TRACE", poster_path=good_poster)
    assert res_ok.passed is True, res_ok.reasons
    report = json.loads((tmp_path / "out_good" / "self-watch-report.json").read_text(encoding="utf-8"))
    assert report["owner_approved"] is False
    assert report["status"] == "waiting_for_owner_approval"
    assert len(report["keyframes"]) == 4


# ---------------------------------------------------------------------------
# 5. publish.py & cli.py Approval + Live 4-Gate Re-Verification Matrix
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def rendered_dsa_template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Render one fast real trailer once per module, then clone per publish test."""
    out = tmp_path_factory.mktemp("brag_dsa_template") / "dsa"
    res = render_trailer("DSA", out, fast=True)
    assert res["ok"] is True, res
    return out


def _clone_approved(template: Path, dest: Path) -> Path:
    shutil.copytree(template, dest)
    report_path = dest / "self-watch-report.json"
    data = json.loads(report_path.read_text(encoding="utf-8"))
    data["owner_approved"] = True
    report_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return dest


def test_matrix_publish_requires_dual_owner_approval_and_all_four_gates_green(
    rendered_dsa_template: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Ensure dry-run or refused publish NEVER invokes `gh`.
    real_run = subprocess.run

    def guard_no_gh(cmd, *args, **kwargs):
        exe = str(cmd[0]).lower() if isinstance(cmd, (list, tuple)) and cmd else str(cmd).lower()
        assert Path(exe).stem != "gh", f"gh CLI must never execute in dry-run or refused publish: {cmd}"
        return real_run(cmd, *args, **kwargs)

    monkeypatch.setattr(subprocess, "run", guard_no_gh)

    # 5A. Unapproved report + owner_approved=False -> REFUSED
    d_unapproved = tmp_path / "unapproved"
    shutil.copytree(rendered_dsa_template, d_unapproved)
    with pytest.raises(PublishRefusedError, match="owner-approved"):
        publish_release(d_unapproved, tag="trailers-2026.12", dry_run=True, owner_approved=False)

    # 5B. Unapproved report + owner_approved=True -> REFUSED
    with pytest.raises(PublishRefusedError, match="owner_approved"):
        publish_release(d_unapproved, tag="trailers-2026.12", dry_run=True, owner_approved=True)

    # 5C. Approved report + owner_approved=False -> REFUSED
    d_flag_missing = _clone_approved(rendered_dsa_template, tmp_path / "flag_missing")
    with pytest.raises(PublishRefusedError, match="owner-approved"):
        publish_release(d_flag_missing, tag="trailers-2026.12", dry_run=True, owner_approved=False)

    # 5D. CLI publish without --owner-approved exits 1 with refused=True
    rc_cli = cli.main(["publish", "--dir", str(d_flag_missing), "--tag", "trailers-2026.12", "--dry-run"])
    assert rc_cli == 1
    cli_out = json.loads(capsys.readouterr().out)
    assert cli_out["ok"] is False and cli_out["refused"] is True

    # 5E. Missing self-watch-report.json -> REFUSED
    d_no_report = _clone_approved(rendered_dsa_template, tmp_path / "no_report")
    (d_no_report / "self-watch-report.json").unlink()
    with pytest.raises(PublishRefusedError, match="self-watch-report.json"):
        publish_release(d_no_report, tag="trailers-2026.12", dry_run=True, owner_approved=True)

    # 5F. Bad release tag format -> REFUSED
    d_bad_tag = _clone_approved(rendered_dsa_template, tmp_path / "bad_tag")
    with pytest.raises(PublishRefusedError, match="trailers-YYYY.MM"):
        publish_release(d_bad_tag, tag="v1.0.0", dry_run=True, owner_approved=True)

    # 5G. Gate 1 failure at publish time (fork repo override) -> REFUSED even with dual approval
    d_fork = _clone_approved(rendered_dsa_template, tmp_path / "fork_override")
    with pytest.raises(PublishRefusedError, match="authorship_gate"):
        publish_release(d_fork, repo_name="OpenJarvis", tag="trailers-2026.12", dry_run=True, owner_approved=True)

    # 5H. Gate 2 failure at publish time (planted secret key in narration.txt) -> REFUSED
    d_secret = _clone_approved(rendered_dsa_template, tmp_path / "planted_secret")
    fake_sk = "".join(["sk", "-", "TamperedSecret", "1234567890", "ABCDEF1234"])
    nar = d_secret / "narration.txt"
    nar.write_text(_norm_nl(nar.read_text(encoding="utf-8")) + f"\nKey: {fake_sk}\n", encoding="utf-8")
    with pytest.raises(PublishRefusedError, match="privacy_gate"):
        publish_release(d_secret, tag="trailers-2026.12", dry_run=True, owner_approved=True)

    # 5I. Gate 3 failure at publish time (fabricated star count in narration.txt) -> REFUSED
    d_fact = _clone_approved(rendered_dsa_template, tmp_path / "planted_fact")
    nar_f = d_fact / "narration.txt"
    nar_f.write_text(_norm_nl(nar_f.read_text(encoding="utf-8")) + "\nOver 9,999 stars!\n", encoding="utf-8")
    with pytest.raises(PublishRefusedError, match="fact_gate"):
        publish_release(d_fact, tag="trailers-2026.12", dry_run=True, owner_approved=True)

    # 5J. Gate 4 failure at publish time (corrupt brag.mp4) -> REFUSED
    d_corrupt = _clone_approved(rendered_dsa_template, tmp_path / "corrupt_mp4")
    (d_corrupt / "brag.mp4").write_bytes(b"CORRUPTED_BYTES" * 50)
    with pytest.raises(PublishRefusedError, match="self_watch_gate"):
        publish_release(d_corrupt, tag="trailers-2026.12", dry_run=True, owner_approved=True)

    # 5K. Poster size cap failure at publish time (>120 KiB poster) -> REFUSED
    d_big_poster = _clone_approved(rendered_dsa_template, tmp_path / "big_poster")
    (d_big_poster / "poster.webp").write_bytes(b"RIFF" + b"\x00" * (MAX_POSTER_BYTES + 2048))
    with pytest.raises(PublishRefusedError, match="120 KB"):
        publish_release(d_big_poster, tag="trailers-2026.12", dry_run=True, owner_approved=True)

    # 5L. Positive control: dual approval + all 4 gates green -> dry-run succeeds cleanly
    d_good = _clone_approved(rendered_dsa_template, tmp_path / "approved_ok")
    pub = publish_release(d_good, tag="trailers-2026.12", dry_run=True, owner_approved=True)
    assert pub["ok"] is True and pub["dry_run"] is True and pub["published"] is False
    assert pub["manifest_entry"]["repo"] == "DSA"
    assert pub["manifest_entry"]["poster"] == "trailers/DSA.webp"
    assert 1 <= pub["manifest_entry"]["poster_bytes"] <= MAX_POSTER_BYTES
    assert pub["manifest_entry"]["gates"]["owner_approved"] is True


# ---------------------------------------------------------------------------
# 6. R25 Static & AST Audit: Zero Global Plugin Install / User Hook Mutation
# ---------------------------------------------------------------------------


def test_r25_no_global_plugin_install_or_user_settings_hook_mutation_in_brag_studio() -> None:
    """AGENTS.md R25: tools/brag-studio/ never installs plugins globally or mutates user settings/hooks."""
    prod_files = sorted(
        p for p in BRAG_STUDIO_DIR.rglob("*.py") if "tests" not in p.relative_to(BRAG_STUDIO_DIR).parts
    )
    assert len(prod_files) >= 4, "Expected cli.py, gates.py, publish.py, render.py under tools/brag-studio/"

    # Forbidden global install, unpinned supply-chain, or user-settings/hook mutation patterns.
    forbidden_patterns = [
        (r"\bnpm\s+install\s+(?:-g|--global)\b", "global npm install"),
        (r"\bpip\s+install\b", "pip install inside runtime tool"),
        (r"\buv\s+tool\s+install\b", "global uv tool install"),
        (r"/plugin\s+(?:install|marketplace)", "Claude global plugin command"),
        (r"\bclaude\s+plugin\b", "Claude plugin CLI mutation"),
        (r"\bnpx\s+skills\b", "unapproved skills CLI call"),
        (r"\bhyperframes\b", "unpinned hyperframes call"),
        (r"\bletsbrag\b", "paid external letsbrag service"),
        (r"--global\b", "global install flag"),
        (r"\.claude[/\\]settings", "Claude user settings mutation"),
        (r"\bsettings\.json\b", "user settings.json reference"),
        (r"\b(?:SessionStart|PreToolUse|PostToolUse|UserPromptSubmit)\b", "Claude hook mutation"),
        (r"\bPath\.home\s*\(", "user home directory access"),
        (r"\.expanduser\s*\(", "home directory expansion"),
        (r"\b(?:USERPROFILE|APPDATA|LOCALAPPDATA)\b", "Windows user profile env mutation"),
    ]
    forbidden_vault_tokens = [
        "_".join(["private", "vault"]),
        "_".join(["private", "inputs"]),
        "_".join(["example", "code"]),
    ]

    for py_file in prod_files:
        text = _norm_nl(py_file.read_text(encoding="utf-8"))
        # Verify valid Python AST and check for forbidden attribute/call patterns.
        tree = ast.parse(text, filename=py_file.name)
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and node.attr in ("home", "expanduser"):
                raise AssertionError(f"R25 violation in {py_file.name}: forbidden Path.{node.attr}() call")

        for pattern, desc in forbidden_patterns:
            assert not re.search(pattern, text, re.IGNORECASE), (
                f"R25 violation in {py_file.name}: matched forbidden {desc} ({pattern})"
            )
        for tok in forbidden_vault_tokens:
            assert tok not in text.lower(), f"R16/R25 violation in {py_file.name}: references {tok}"

    # Verify fail-closed defaults on publish API and CLI parser.
    sig_pub = inspect.signature(publish_release)
    assert sig_pub.parameters["dry_run"].default is True
    assert sig_pub.parameters["owner_approved"].default is False

    sig_verify = inspect.signature(verify_publish_readiness)
    assert sig_verify.parameters["owner_approved"].default is False

    parsed_cli = cli.build_parser().parse_args(["publish", "--dir", "dummy"])
    assert parsed_cli.dry_run is True
    assert parsed_cli.owner_approved is False
