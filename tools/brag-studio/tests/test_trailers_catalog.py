"""Verification tests for the first 13 Brag Studio trailer posters & catalog (SDT-GEN-005, R19/R25)."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

BRAG_STUDIO_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
if str(BRAG_STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(BRAG_STUDIO_DIR))

from gates import (  # noqa: E402
    DEFAULT_OWNER,
    MAX_POSTER_BYTES,
    MIN_KEYFRAME_ENTROPY_BITS,
    MIN_KEYFRAME_LUMA_STD,
    authorship_gate,
    load_repos_catalog,
    privacy_gate,
)
from generate_trailers import (  # noqa: E402
    DEFAULT_OUT_DIR,
    EXPECTED_FLAGSHIP_COUNT,
    EXPECTED_TOTAL_COUNT,
    POSTER_HEIGHT,
    POSTER_WIDTH,
    WORLD_BRAG_MILESTONE,
    WORLD_BRAG_REPO,
    WORLD_BRAG_SLUG,
    TrailerCatalogError,
    derive_title_and_tagline,
    release_mp4_url,
    render_poster_webp,
    select_first_13_entries,
    sha256_file,
    verify_entry_gates,
    verify_poster_webp,
)

TRAILERS_DIR = DEFAULT_OUT_DIR
POSTERS_DIR = TRAILERS_DIR / "posters"
TRAILERS_JSON = TRAILERS_DIR / "trailers.json"
LICENCES_JSON = TRAILERS_DIR / "licences.json"

_POSTER_REL_RE = re.compile(r"^trailers/posters/[a-z0-9-]+\.webp$")
_RELEASE_MP4_RE = re.compile(
    r"^https://github\.com/Sudeeparyan/Sudeep-DigitalTwin/releases/download/"
    r"trailers-[0-9]{4}\.[0-9]{2}/[A-Za-z0-9_.-]+\.mp4$"
)
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _read_normalized(path: Path) -> str:
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def test_select_first_13_entries_matches_flagships_plus_sdt_m1() -> None:
    selected, catalog_owner = select_first_13_entries()
    assert catalog_owner == DEFAULT_OWNER
    assert len(selected) == EXPECTED_TOTAL_COUNT

    flagships = [item for item in selected if item["trailer_kind"] == "flagship"]
    milestones = [item for item in selected if item["trailer_kind"] == "world_milestone"]
    assert len(flagships) == EXPECTED_FLAGSHIP_COUNT
    assert len(milestones) == 1
    assert milestones[0]["repo"] == WORLD_BRAG_REPO
    assert milestones[0]["slug"] == WORLD_BRAG_SLUG
    assert milestones[0]["milestone"] == WORLD_BRAG_MILESTONE

    slugs = [item["slug"] for item in selected]
    ids = [item["id"] for item in selected]
    assert len(set(slugs)) == EXPECTED_TOTAL_COUNT
    assert len(set(ids)) == EXPECTED_TOTAL_COUNT


def test_all_13_entries_pass_gates_1_to_3_and_are_public_non_fork_owner() -> None:
    selected, catalog_owner = select_first_13_entries()
    for item in selected:
        entry = item["entry"]
        assert entry.get("visibility") == "public", item["repo"]
        assert entry.get("kind") == "original", item["repo"]
        assert entry.get("upstream") is None, item["repo"]

        g1 = authorship_gate(entry, catalog_owner=catalog_owner)
        assert g1.passed is True, f"{item['repo']}: {g1.reasons}"
        assert g1.details["owner"] == DEFAULT_OWNER

        title, tagline = derive_title_and_tagline(
            entry, is_world_brag=(item["trailer_kind"] == "world_milestone")
        )
        mp4_url = release_mp4_url(item["repo"])
        gate_bundle = verify_entry_gates(
            item,
            catalog_owner=catalog_owner,
            title=title,
            tagline=tagline,
            mp4_url=mp4_url,
        )
        assert gate_bundle["authorship_gate"]["passed"] is True
        assert gate_bundle["privacy_gate"]["passed"] is True
        assert gate_bundle["fact_gate"]["passed"] is True


def test_verify_entry_gates_refuses_fork_and_private_repo() -> None:
    catalog = load_repos_catalog()
    fork_entry = next(r for r in catalog["repos"] if r.get("kind") == "fork")
    fork_item = {
        "id": "fork-test",
        "slug": "fork-test",
        "repo": fork_entry["name"],
        "trailer_kind": "flagship",
        "milestone": None,
        "entry": fork_entry,
    }
    with pytest.raises(TrailerCatalogError, match="authorship_gate"):
        verify_entry_gates(
            fork_item,
            catalog_owner=DEFAULT_OWNER,
            title=fork_entry["name"],
            tagline="Fork test",
            mp4_url=release_mp4_url(fork_entry["name"]),
        )

    private_entry = dict(fork_entry)
    private_entry.update(
        {
            "name": "PrivateVaultRepo",
            "kind": "original",
            "upstream": None,
            "visibility": "private",
            "url": "https://github.com/Sudeeparyan/PrivateVaultRepo",
        }
    )
    priv_item = {
        "id": "private-test",
        "slug": "private-test",
        "repo": "PrivateVaultRepo",
        "trailer_kind": "flagship",
        "milestone": None,
        "entry": private_entry,
    }
    with pytest.raises(TrailerCatalogError, match="authorship_gate"):
        verify_entry_gates(
            priv_item,
            catalog_owner=DEFAULT_OWNER,
            title="PrivateVaultRepo",
            tagline="Private test",
            mp4_url=release_mp4_url("PrivateVaultRepo"),
        )


def test_committed_trailers_json_structure_and_no_binary_mp4s() -> None:
    assert TRAILERS_JSON.is_file(), "Missing apps/world/public/trailers/trailers.json"
    doc = json.loads(_read_normalized(TRAILERS_JSON))

    assert doc["schema"] == "sdt.trailer-catalog/1"
    assert doc["owner"] == DEFAULT_OWNER
    assert doc["count"] == EXPECTED_TOTAL_COUNT
    assert isinstance(doc["trailers"], list)
    assert len(doc["trailers"]) == EXPECTED_TOTAL_COUNT

    required_fields = {
        "id",
        "repo",
        "title",
        "tagline",
        "poster",
        "release_mp4_url",
        "duration_s",
        "gates_passed",
        "approval_status",
        "poster_sha256",
        "poster_bytes",
    }

    flagship_repos = []
    world_brags = []

    for rec in doc["trailers"]:
        missing = required_fields - set(rec.keys())
        assert not missing, f"{rec.get('repo')} missing required fields: {missing}"

        assert isinstance(rec["id"], str) and rec["id"]
        assert isinstance(rec["repo"], str) and rec["repo"]
        assert isinstance(rec["title"], str) and 1 <= len(rec["title"]) <= 120
        assert isinstance(rec["tagline"], str) and 10 <= len(rec["tagline"]) <= 160
        assert _POSTER_REL_RE.match(rec["poster"]), f"Bad poster path: {rec['poster']}"
        assert _RELEASE_MP4_RE.match(rec["release_mp4_url"]), (
            f"Bad Q18 release MP4 URL: {rec['release_mp4_url']}"
        )
        assert rec["duration_s"] == 20.0
        assert rec["approval_status"] == "pending_owner_release"
        assert _SHA256_RE.match(rec["poster_sha256"])
        assert isinstance(rec["poster_bytes"], int)
        assert 1 <= rec["poster_bytes"] <= MAX_POSTER_BYTES

        gates = rec["gates_passed"]
        assert isinstance(gates, dict)
        assert gates.get("authorship_gate") is True
        assert gates.get("privacy_gate") is True
        assert gates.get("fact_gate") is True
        assert gates.get("poster_non_blank") is True

        if rec.get("kind") == "world_milestone":
            world_brags.append(rec)
        else:
            flagship_repos.append(rec)

    assert len(flagship_repos) == EXPECTED_FLAGSHIP_COUNT
    assert len(world_brags) == 1
    assert world_brags[0]["repo"] == WORLD_BRAG_REPO
    assert world_brags[0]["milestone"] == WORLD_BRAG_MILESTONE

    # Q18: binary MP4 trailers must live on GitHub Releases, never committed into public/trailers/
    committed_mp4s = list(TRAILERS_DIR.rglob("*.mp4"))
    assert committed_mp4s == [], f"Binary MP4s must not be committed: {committed_mp4s}"


def test_all_13_posters_exist_dimensions_cap_sha256_and_non_blank() -> None:
    doc = json.loads(_read_normalized(TRAILERS_JSON))
    public_root = REPO_ROOT / "apps" / "world" / "public"

    poster_files = sorted(POSTERS_DIR.glob("*.webp"))
    assert len(poster_files) == EXPECTED_TOTAL_COUNT

    seen_files: set[Path] = set()
    for rec in doc["trailers"]:
        poster_abs = public_root / rec["poster"]
        assert poster_abs.is_file(), f"Missing poster file: {rec['poster']}"
        seen_files.add(poster_abs.resolve())

        actual_bytes = poster_abs.stat().st_size
        assert actual_bytes == rec["poster_bytes"]
        assert 0 < actual_bytes <= MAX_POSTER_BYTES

        actual_sha = sha256_file(poster_abs)
        assert actual_sha == rec["poster_sha256"]

        metrics = verify_poster_webp(poster_abs)
        assert metrics["width"] == POSTER_WIDTH
        assert metrics["height"] == POSTER_HEIGHT
        assert metrics["codec"].lower() == "webp"
        assert metrics["non_blank"] is True
        assert metrics["luma_std"] >= MIN_KEYFRAME_LUMA_STD
        assert metrics["entropy_bits"] >= MIN_KEYFRAME_ENTROPY_BITS

    assert seen_files == {p.resolve() for p in poster_files}


def test_licences_json_covers_all_13_posters_with_matching_sha256() -> None:
    assert LICENCES_JSON.is_file(), "Missing apps/world/public/trailers/licences.json"
    trailers_doc = json.loads(_read_normalized(TRAILERS_JSON))
    licences = json.loads(_read_normalized(LICENCES_JSON))

    assert isinstance(licences, list)
    assert len(licences) == EXPECTED_TOTAL_COUNT

    by_path = {entry["path"]: entry for entry in licences}
    assert len(by_path) == EXPECTED_TOTAL_COUNT

    for rec in trailers_doc["trailers"]:
        lic = by_path.get(rec["poster"])
        assert lic is not None, f"Missing licence entry for {rec['poster']}"
        assert lic["repo"] == rec["repo"]
        assert lic["bytes"] == rec["poster_bytes"]
        assert lic["sha256"] == rec["poster_sha256"]
        assert "CC0-1.0" in lic["licence"] and "MIT" in lic["licence"]
        assert "owner-authored" in lic["author"].lower()
        assert lic["source_url"] == "tools/brag-studio/generate_trailers.py"
        # No local Windows or home paths in metadata
        assert ":\\" not in json.dumps(lic)


def test_privacy_scan_clean_on_trailers_and_generator() -> None:
    res = privacy_gate(
        [
            TRAILERS_DIR,
            BRAG_STUDIO_DIR / "generate_trailers.py",
            Path(__file__).resolve(),
        ]
    )
    assert res.passed is True, res.reasons


def test_render_poster_webp_to_tmp_dir_is_valid_and_reproducible(tmp_path: Path) -> None:
    selected, _ = select_first_13_entries()
    sdt_item = next(i for i in selected if i["repo"] == WORLD_BRAG_REPO)
    title, tagline = derive_title_and_tagline(sdt_item["entry"], is_world_brag=True)

    p1 = tmp_path / "m1_a.webp"
    p2 = tmp_path / "m1_b.webp"
    m1 = render_poster_webp(
        entry=sdt_item["entry"],
        repo_name=WORLD_BRAG_REPO,
        title=title,
        tagline=tagline,
        is_world_brag=True,
        poster_path=p1,
    )
    m2 = render_poster_webp(
        entry=sdt_item["entry"],
        repo_name=WORLD_BRAG_REPO,
        title=title,
        tagline=tagline,
        is_world_brag=True,
        poster_path=p2,
    )
    assert m1["width"] == POSTER_WIDTH and m1["height"] == POSTER_HEIGHT
    assert 0 < m1["bytes"] <= MAX_POSTER_BYTES
    assert m1["sha256"] == m2["sha256"]
