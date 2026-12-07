"""Comprehensive offline tests for Reel-Scout & Studio-Cam agents (SDT-JRV-012; doc 14 §6–7, R16/R20/R25).

Verifies:
(a) Queued URL is processed by Reel-Scout 01:00 skim job into a private watch note + HookLibrary
    entry before the morning briefing, with SSRF blocking and strict public/owner isolation.
(b) Daily video and token budget caps halt excess nightly items cleanly without losing queued work.
(c) Public non-fork release event triggers Studio-Cam -> HookLibrary consultation -> dry-run render
    -> bounded self-watch review loop (<= 2 retries) -> Owner Approval Tray item.
(d) Private repos, forked repos, and non-owner repos are hard-rejected with RepoEligibilityError.
(e) Attempting to publish before explicit owner approval raises PublishApprovalError and is blocked.
(f) After explicit owner approval in the tray, dry-run publish succeeds cleanly with a validated
    TrailerManifest entry and immutable audit record.
(g) FastAPI routes under /v1/jarvis/reel-scout/* and /v1/jarvis/studio/* enforce owner-only auth
    and wire seamlessly with the shared Approval Tray.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.agents.approval_tray import APPROVAL_TRAY_DB, ApprovalTray
from app.agents.reel_scout import (
    HOOK_LIBRARY_DB,
    BlockedUrlError,
    CaptionFixture,
    HookLibrary,
    HookLibraryOwnerOnlyError,
    ReelScoutJob,
    hook_pattern_model,
)
from app.agents.studio import (
    ClipArtifact,
    PublishApprovalError,
    ReleaseEvent,
    RepoEligibilityError,
    SelfWatchReviewer,
    StudioBudgetExceededError,
    StudioCamJob,
    default_dry_run_renderer,
    register_video_agent_routes,
    trailer_manifest_models,
)
from app.core.budget import DailyLedger
from app.core.launcher import build_app
from app.core.owner import VISITOR, Caller
from app.memory.notes import OWNER
from app.memory.service import Memory
from app.providers.hybrid_router import AGY, CLAUDE, CLOUD, LOCAL, Tier
from app.video.service import VideoMemoryService, parse_watch_frontmatter, watch_note_model
from conftest import FakeEngine

DUBLIN = ZoneInfo("Europe/Dublin")
OWNER_CALLER = Caller(owner=True, via="test-owner")
LOOPBACK = ("127.0.0.1", 50000)
REMOTE = ("203.0.113.42", 50000)

DEMO_VTT = """WEBVTT
Kind: captions
Language: en

00:00:00.400 --> 00:00:02.900
Watch this live demo of hybrid RAG architecture running locally!

00:00:03.000 --> 00:00:08.500
Here is the code walkthrough and benchmark diagram comparing BM25 with vector reranking.

00:00:08.600 --> 00:00:14.000
Every watch note stays local-first inside the owner index with exact timestamps.
"""

QUESTION_VTT = """WEBVTT
Kind: captions
Language: en

00:00:00.200 --> 00:00:02.800
Why do 90% of agent loops fail without hold-out evals?

00:00:03.000 --> 00:00:09.000
Today we inspect deterministic harnesses and rollback fences for operator agents.
"""


class FakeClock:
    """Mutable timezone-aware clock for deterministic 01:00 schedule and day-rollover tests."""

    def __init__(self, iso: str) -> None:
        self.current = datetime.fromisoformat(iso)

    def __call__(self) -> datetime:
        return self.current

    def epoch(self) -> float:
        return self.current.timestamp()

    def set(self, iso: str) -> None:
        self.current = datetime.fromisoformat(iso)

    def advance(self, **kwargs: Any) -> None:
        self.current = self.current + timedelta(**kwargs)


def _test_tiers():
    def _tiers(_settings, _ledger):
        return [
            Tier(LOCAL, FakeEngine(LOCAL, "ok"), lambda policy: f"local-{policy}"),
            Tier(CLAUDE, FakeEngine(CLAUDE, "ok"), lambda policy: f"claude-{policy}"),
            Tier(AGY, FakeEngine(AGY, "ok"), lambda policy: f"agy-{policy}"),
            Tier(CLOUD, FakeEngine(CLOUD, "ok"), lambda policy: f"cloud-{policy}"),
        ]

    return _tiers


def _offline_fetcher_boom(_url: str, _work: Path, _depth: str) -> dict[str, Any]:
    raise AssertionError("network media_fetcher must NEVER be invoked for offline fixture skim or blocked URL")


@pytest.fixture
def env(settings):
    """Isolated offline VideoMemoryService, Memory, HookLibrary, ApprovalTray, and FakeClock."""
    memory = Memory(settings)
    memory.sync()
    ledger = DailyLedger(settings.home / "budget.sqlite3", cap_usd=0.0, tz=settings.timezone)
    video_svc = VideoMemoryService(
        settings,
        memory=memory,
        ledger=ledger,
        media_fetcher=_offline_fetcher_boom,
    )
    clock = FakeClock("2026-12-08T00:45:00+00:00")
    hooks = HookLibrary(settings.home / HOOK_LIBRARY_DB)
    tray = ApprovalTray(settings.home / APPROVAL_TRAY_DB, clock=clock.epoch)
    yield {
        "settings": settings,
        "memory": memory,
        "ledger": ledger,
        "video": video_svc,
        "clock": clock,
        "hooks": hooks,
        "tray": tray,
    }
    memory.close()


# ------------------------------------------------------------------ (a) Reel-Scout 01:00 skim


def test_reel_scout_nightly_skim_creates_private_note_and_hook_before_briefing(env):
    clock: FakeClock = env["clock"]
    video_svc: VideoMemoryService = env["video"]
    memory: Memory = env["memory"]
    hooks: HookLibrary = env["hooks"]

    fixtures_by_vid = {
        "dQw4w9WgXcQ": CaptionFixture(
            captions_text=DEMO_VTT,
            title="Hybrid RAG Live Architecture Walkthrough",
            channel="Systems Lab",
            duration_s=180.0,
            tags=("rag", "architecture", "demo"),
            text_on_screen=True,
        ),
    }

    scout = ReelScoutJob(
        video_service=video_svc,
        hook_library=hooks,
        tz="Europe/Dublin",
        clock=clock,
        caption_provider=lambda item: fixtures_by_vid.get(item.video_id),
    )

    queued = scout.enqueue_url(
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        intent="Study RAG evaluation & hook structure",
        depth="skim",
        caller=OWNER_CALLER,
    )
    assert queued.status == "queued"

    # At 00:45 (before 01:00), scheduled tick must NOT run yet.
    early = scout.tick(caller=OWNER_CALLER)
    assert early.scheduled is False
    assert early.skipped_reason and early.skipped_reason.startswith("before_schedule")
    assert early.processed_count == 0
    assert video_svc.queue.get(queued.id).status == "queued"

    # Advance to 01:00 Europe/Dublin (well before 07:30/08:00 morning briefing).
    clock.set("2026-12-08T01:00:00+00:00")
    assert scout.is_due() is True
    run = scout.tick(caller=OWNER_CALLER)

    assert run.scheduled is True
    assert run.skipped_reason is None
    assert run.processed_count == 1
    assert run.deferred_count == 0
    assert run.blocked_count == 0
    assert run.failed_count == 0
    assert run.worth_watch_count == 1
    assert run.halted_by_budget is False

    # Queue item marked done and private watch note written to owner vault inbox.
    updated_q = video_svc.queue.get(queued.id)
    assert updated_q is not None and updated_q.status == "done"
    assert updated_q.note_path.endswith(".md")
    note_file = memory.vault.root / updated_q.note_path
    assert note_file.is_file()

    # Validate frontmatter against WatchNote Pydantic contract (R20) & owner visibility (R16/R25).
    fm, _, _ = parse_watch_frontmatter(note_file)
    watch_note_model().model_validate(fm)
    vault_note = memory.vault.read(note_file)
    assert vault_note.visibility == OWNER

    # Public index MUST NOT see the watch note; owner recall finds exact timestamp.
    pub_hits = memory.public_view.search("hybrid RAG architecture", 10)
    assert all(h.rel != updated_q.note_path and "watched/" not in h.rel for h in pub_hits)
    assert video_svc.recall("hybrid RAG architecture", caller=VISITOR) == []
    owner_moments = video_svc.recall("BM25 vector reranking", caller=OWNER_CALLER)
    assert len(owner_moments) >= 1
    assert owner_moments[0].video_id == "dQw4w9WgXcQ"

    # HookLibrary entry created, strictly valid against HookPattern contract, and owner-private.
    entries = hooks.list_entries(caller=OWNER_CALLER)
    assert len(entries) == 1
    entry = entries[0]
    hook_pattern_model().model_validate(entry.to_contract_dict())
    assert entry.video_id == "dQw4w9WgXcQ"
    assert entry.pattern == "demo-first"
    assert entry.source_note == updated_q.note_path
    assert "rag" in entry.source_tags
    assert entry.words_first_3s is not None and entry.words_first_3s > 0

    with pytest.raises(HookLibraryOwnerOnlyError):
        hooks.list_entries(caller=VISITOR)

    # Public telemetry returns sanitized aggregate structural stats ONLY (zero watch history).
    pub_stats = hooks.public_stats()
    pub_dump = json.dumps(pub_stats)
    assert pub_stats["audience"] == "public"
    assert pub_stats["total_patterns"] == 1
    assert pub_stats["pattern_distribution"] == {"demo-first": 1}
    assert "dQw4w9WgXcQ" not in pub_dump
    assert "Systems Lab" not in pub_dump
    assert updated_q.note_path not in pub_dump

    # Morning briefing digest is ready before 07:30.
    clock.set("2026-12-08T07:15:00+00:00")
    digest = scout.get_briefing_digest(caller=OWNER_CALLER)
    assert digest["ready"] is True
    assert digest["processed_count"] == 1
    assert digest["worth_watch_count"] == 1
    assert "1 video(s) skimmed overnight" in digest["briefing_summary"]

    # Idempotency: second tick same day skips cleanly.
    again = scout.tick(caller=OWNER_CALLER)
    assert again.scheduled is False
    assert again.skipped_reason == "already_ran:2026-12-08"


def test_reel_scout_blocks_ssrf_and_private_urls(env):
    clock: FakeClock = env["clock"]
    clock.set("2026-12-08T01:05:00+00:00")
    video_svc: VideoMemoryService = env["video"]
    scout = ReelScoutJob(video_service=video_svc, hook_library=env["hooks"], clock=clock)

    for bad_url in (
        "http://127.0.0.1:8080/internal",
        "http://localhost/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5/video.mp4",
        "http://192.168.1.10/cam",
        "file:///etc/passwd",
        "https://user:pass@example.com/watch?v=abcdefghijk",
        "https://metadata.google.internal/computeMetadata/v1/",
    ):
        with pytest.raises(BlockedUrlError):
            scout.enqueue_url(bad_url, caller=OWNER_CALLER)

    # Even if a private/SSRF URL were tampered directly into SQLite, Reel-Scout blocks it at dequeue time.
    with video_svc.queue._db() as db:
        db.execute(
            """
            INSERT INTO video_queue (capture_type, url, video_id, title, channel, intent, depth, status, created_at, updated_at)
            VALUES ('video_url', 'http://169.254.169.254/latest/meta-data', 'url:tampered123', 'bad', '', '', 'skim', 'queued', '2026-12-08T00:00:00+00:00', '2026-12-08T00:00:00+00:00')
            """
        )

    run = scout.tick(caller=OWNER_CALLER)
    assert run.blocked_count == 1
    assert run.processed_count == 0
    assert run.outcomes[0].status == "blocked"


# ------------------------------------------------------------------ (b) Budget cap halts excess cleanly


def test_reel_scout_budget_cap_halts_excess_nightly_items_cleanly(env):
    clock: FakeClock = env["clock"]
    clock.set("2026-12-08T01:00:00+00:00")
    video_svc: VideoMemoryService = env["video"]

    vids = ["vid00000001", "vid00000002", "vid00000003", "vid00000004"]
    scout = ReelScoutJob(
        video_service=video_svc,
        hook_library=env["hooks"],
        tz="Europe/Dublin",
        clock=clock,
        daily_video_cap=2,
        daily_token_cap=50_000,
        caption_provider=lambda item: CaptionFixture(
            captions_text=QUESTION_VTT,
            title=f"Episode {item.video_id}",
            channel="Eval Channel",
            duration_s=120.0,
            tags=("evals",),
        ),
    )

    ids = [
        scout.enqueue_url(f"https://www.youtube.com/watch?v={vid}", intent="nightly", caller=OWNER_CALLER).id
        for vid in vids
    ]

    day1 = scout.tick(caller=OWNER_CALLER)
    assert day1.processed_count == 2
    assert day1.deferred_count == 2
    assert day1.halted_by_budget is True
    assert day1.budget["videos_used"] == 2
    assert day1.budget["videos_remaining"] == 0
    assert day1.budget["exhausted"] is True

    # First two are done; excess two remain cleanly queued (NOT failed).
    assert video_svc.queue.get(ids[0]).status == "done"
    assert video_svc.queue.get(ids[1]).status == "done"
    assert video_svc.queue.get(ids[2]).status == "queued"
    assert video_svc.queue.get(ids[3]).status == "queued"

    # Next day at 01:00: budget resets and remaining two items process cleanly.
    clock.set("2026-12-09T01:00:00+00:00")
    day2 = scout.tick(caller=OWNER_CALLER)
    assert day2.processed_count == 2
    assert day2.deferred_count == 0
    assert day2.halted_by_budget is False
    assert video_svc.queue.get(ids[2]).status == "done"
    assert video_svc.queue.get(ids[3]).status == "done"


def test_reel_scout_token_budget_cap_halts_excess(env):
    clock: FakeClock = env["clock"]
    clock.set("2026-12-08T01:00:00+00:00")
    scout = ReelScoutJob(
        video_service=env["video"],
        hook_library=env["hooks"],
        clock=clock,
        daily_video_cap=10,
        daily_token_cap=2_000,  # allows 1 skim (~1500 tokens), halts 2nd
        caption_provider=lambda item: CaptionFixture(
            captions_text=DEMO_VTT,
            title=f"Token Cap {item.video_id}",
            channel="Lab",
            duration_s=60.0,
        ),
    )
    scout.enqueue_url("https://www.youtube.com/watch?v=tok00000001", caller=OWNER_CALLER)
    scout.enqueue_url("https://www.youtube.com/watch?v=tok00000002", caller=OWNER_CALLER)

    res = scout.tick(caller=OWNER_CALLER)
    assert res.processed_count == 1
    assert res.deferred_count == 1
    assert res.halted_by_budget is True


# ------------------------------------------------------------------ (c) Studio-Cam + self-watch + Approval Tray


def test_studio_cam_public_non_fork_release_creates_approval_tray_item(env):
    clock: FakeClock = env["clock"]
    clock.set("2026-12-08T09:00:00+00:00")
    hooks: HookLibrary = env["hooks"]
    tray: ApprovalTray = env["tray"]

    # Seed HookLibrary via a Reel-Scout skim so Studio-Cam consults real structural patterns.
    scout = ReelScoutJob(
        video_service=env["video"],
        hook_library=hooks,
        clock=clock,
        caption_provider=lambda _it: CaptionFixture(
            captions_text=DEMO_VTT,
            title="Demo First Reference",
            channel="Private Channel Name",
            duration_s=90.0,
            tags=("python", "rag"),
            text_on_screen=True,
        ),
    )
    scout.enqueue_url("https://www.youtube.com/watch?v=refHook0001", caller=OWNER_CALLER)
    scout.run_nightly_skim(force=True, caller=OWNER_CALLER)

    studio = StudioCamJob(
        home_dir=env["settings"].home,
        approval_tray=tray,
        hook_library=hooks,
        clock=clock,
    )

    event = ReleaseEvent(
        repo="DSW-Local-RAG",
        release_tag="v2.1.0",
        owner="Sudeeparyan",
        visibility="public",
        is_fork=False,
        owner_authored=True,
        url="https://github.com/Sudeeparyan/DSW-Local-RAG",
        description="Local hybrid retrieval engine with reranking and evals",
        language="Python",
        languages={"Python": 42000},
        stars=14,
        forks=2,
        dirs=("app", "tests"),
        key_files=("README.md", "pyproject.toml"),
        tags=("python", "rag"),
    )

    result = studio.run_for_release(event, caller=OWNER_CALLER)
    assert result.status == "awaiting_approval"
    assert result.hook_pattern == "demo-first"
    assert result.self_watch.passed is True
    assert result.self_watch.retries_used == 0
    assert result.self_watch.final_verdict.verdict == "pass"
    assert result.self_watch.final_verdict.gates == {
        "privacy_scan": True,
        "self_watch": True,
        "file_checks": True,
        "licences": True,
    }

    # Approval Tray item created as pending (NEVER auto-approved) and leaks zero watch-history channel names.
    item = tray.get(result.approval_item.id, caller=OWNER_CALLER)
    assert item is not None
    assert item.status == "pending"
    assert item.agent_id == "studio_cam"
    assert item.action_type == "publish_video"
    assert item.payload["owner_approved"] is False
    assert "Private Channel Name" not in json.dumps(item.to_dict())


def test_self_watch_retries_and_hard_bounds_at_two(env):
    clock: FakeClock = env["clock"]
    clock.set("2026-12-08T10:00:00+00:00")
    tray: ApprovalTray = env["tray"]

    # Case 1: Attempt 1 fails (late hook + fast caption); Attempt 2 fixes both and passes.
    seen_revisions: list[list[str]] = []

    def revising_renderer(event, hook_plan, out_dir, attempt, revisions):
        seen_revisions.append(list(revisions))
        base = default_dry_run_renderer(event, hook_plan, out_dir, attempt, revisions)
        if attempt == 1:
            return ClipArtifact.from_mapping({
                **base.__dict__,
                "hook_first_beat_s": 3.4,  # violates <= 2.0s
                "readable_lines": [
                    {"text": "This line has ten readable words shown way too briefly", "duration_s": 0.5, "decorative": False},
                ],
            })
        return base

    studio_revise = StudioCamJob(
        home_dir=env["settings"].home / "revise-case",
        approval_tray=tray,
        hook_library=env["hooks"],
        renderer=revising_renderer,
        clock=clock,
    )
    ev = ReleaseEvent(repo="AI-Notebook-Lab", release_tag="v1.1.0", description="Deterministic notebook runner")
    res = studio_revise.run_for_release(ev, caller=OWNER_CALLER)
    assert res.self_watch.passed is True
    assert res.self_watch.retries_used == 1
    assert res.self_watch.attempts[0].verdict == "revise"
    assert "tighten_hook_under_2s" in seen_revisions[1]
    assert "extend_caption_read_time" in seen_revisions[1]

    # Case 2: Persistent privacy leak (dynamically assembled synthetic email) stops strictly at 2 retries (3 attempts).
    synthetic_email = "leak.person" + "@" + "private-corp.example"
    calls = {"n": 0}

    def leaking_renderer(event, hook_plan, out_dir, attempt, revisions):
        calls["n"] += 1
        base = default_dry_run_renderer(event, hook_plan, out_dir, attempt, revisions)
        return ClipArtifact.from_mapping({
            **base.__dict__,
            "share_copy": f"Contact {synthetic_email} for staging access",
        })

    studio_leak = StudioCamJob(
        home_dir=env["settings"].home / "leak-case",
        approval_tray=tray,
        hook_library=env["hooks"],
        renderer=leaking_renderer,
        clock=clock,
    )
    # Even if caller asks for max_retries=99, reviewer hard-clamps to <= 2 retries (max 3 attempts).
    leak_res = studio_leak.run_for_release(ev, max_retries=99, caller=OWNER_CALLER)
    assert calls["n"] == 3
    assert leak_res.self_watch.retries_used == 2
    assert leak_res.self_watch.needs_owner is True
    assert leak_res.self_watch.final_verdict.verdict == "needs_owner"
    assert leak_res.self_watch.final_verdict.gates["privacy_scan"] is False
    assert leak_res.status == "needs_owner"
    # Raw email is NEVER copied into issue messages.
    assert synthetic_email not in json.dumps(leak_res.self_watch.to_dict())

    # Even if someone approves a failed needs_owner tray item, publish MUST still block!
    tray.approve(leak_res.approval_item.id, caller=OWNER_CALLER, decision_note="force test")
    with pytest.raises(PublishApprovalError):
        studio_leak.publish_trailer(leak_res.approval_item.id, caller=OWNER_CALLER, dry_run=True)


def test_studio_cam_daily_video_budget_enforced(env):
    clock: FakeClock = env["clock"]
    clock.set("2026-12-08T11:00:00+00:00")
    studio = StudioCamJob(
        home_dir=env["settings"].home,
        approval_tray=env["tray"],
        hook_library=env["hooks"],
        clock=clock,
        daily_video_cap=2,
    )
    for idx in (1, 2):
        studio.run_for_release(ReleaseEvent(repo=f"Public-Repo-{idx}", release_tag="v1.0.0"), caller=OWNER_CALLER)
    with pytest.raises(StudioBudgetExceededError):
        studio.run_for_release(ReleaseEvent(repo="Public-Repo-3", release_tag="v1.0.0"), caller=OWNER_CALLER)


# ------------------------------------------------------------------ (d) Private or forked repo hard-rejected


@pytest.mark.parametrize(
    "bad_event,expected_fragment",
    [
        (
            {
                "repo": "secret-notes-repo",
                "visibility": "private",
                "private": True,
                "is_fork": False,
                "owner": "Sudeeparyan",
                "owner_authored": True,
            },
            "not public",
        ),
        (
            {
                "repo": "upstream-forked-lib",
                "visibility": "public",
                "is_fork": True,
                "kind": "fork",
                "upstream": "someone/upstream-lib",
                "owner": "Sudeeparyan",
                "owner_authored": True,
            },
            "fork",
        ),
        (
            {
                "repo": "other-dev-project",
                "visibility": "public",
                "is_fork": False,
                "owner": "otherdev",
                "owner_authored": False,
            },
            "not owner-authored",
        ),
    ],
)
def test_studio_cam_rejects_private_forked_and_non_owner_repos(env, bad_event, expected_fragment):
    studio = StudioCamJob(
        home_dir=env["settings"].home,
        approval_tray=env["tray"],
        hook_library=env["hooks"],
        clock=env["clock"],
    )
    with pytest.raises(RepoEligibilityError) as excinfo:
        studio.run_for_release(bad_event, caller=OWNER_CALLER)

    assert expected_fragment in str(excinfo.value).lower()
    # Zero budget spent, zero Approval Tray items created.
    assert studio.budget_status()["videos_used"] == 0
    assert env["tray"].list_items(caller=OWNER_CALLER) == []


# ------------------------------------------------------------------ (e) & (f) Hard publish gate + dry-run publish


def test_studio_cam_publish_blocked_until_owner_approval_then_succeeds_with_audit(env):
    clock: FakeClock = env["clock"]
    clock.set("2026-12-08T12:00:00+00:00")
    tray: ApprovalTray = env["tray"]
    studio = StudioCamJob(
        home_dir=env["settings"].home,
        approval_tray=tray,
        hook_library=env["hooks"],
        clock=clock,
    )

    job_res = studio.run_for_release(
        ReleaseEvent(
            repo="Agent-Hub-Demo",
            release_tag="v1.3.0",
            description="Deterministic skill intake and audit hub",
            language="Python",
            stars=9,
            forks=1,
        ),
        caller=OWNER_CALLER,
    )
    approval_id = job_res.approval_item.id

    # (e) Publishing BEFORE owner approval MUST raise PublishApprovalError (pending, missing, visitor).
    with pytest.raises(PublishApprovalError):
        studio.publish_trailer(approval_id, caller=OWNER_CALLER, dry_run=True)
    with pytest.raises(PublishApprovalError):
        studio.publish_trailer("apr-doesnotexist", caller=OWNER_CALLER, dry_run=True)
    with pytest.raises(PublishApprovalError):
        studio.publish_trailer(approval_id, caller=VISITOR, dry_run=True)
    assert studio.list_audits(caller=OWNER_CALLER) == []

    # Rejected draft is also permanently blocked from publishing.
    rejected_job = studio.run_for_release(
        ReleaseEvent(repo="Rejected-Draft-Repo", release_tag="v0.9.0", description="Experimental draft"),
        caller=OWNER_CALLER,
    )
    tray.reject(rejected_job.approval_item.id, caller=OWNER_CALLER, decision_note="Not ready yet")
    with pytest.raises(PublishApprovalError):
        studio.publish_trailer(rejected_job.approval_item.id, caller=OWNER_CALLER, dry_run=True)

    # (f) Explicit owner approval in the Approval Tray unlocks dry-run publish + audit record.
    approved = tray.approve(approval_id, caller=OWNER_CALLER, decision_note="Approved for trailers-2026.12")
    assert approved.status == "approved"

    # Visitor STILL cannot trigger publish even after owner approved.
    with pytest.raises(PublishApprovalError):
        studio.publish_trailer(approval_id, caller=VISITOR, dry_run=True)

    pub = studio.publish_trailer(
        approval_id,
        caller=OWNER_CALLER,
        dry_run=True,
        release_tag="trailers-2026.12",
    )
    assert pub.dry_run is True
    assert pub.published is False
    assert pub.repo == "Agent-Hub-Demo"
    assert pub.release_tag == "trailers-2026.12"
    assert pub.video_url == "https://github.com/Sudeeparyan/Sudeep-DigitalTwin/releases/download/trailers-2026.12/Agent-Hub-Demo.mp4"
    assert pub.manifest_entry["gates"]["owner_approved"] is True

    # Validate manifest entry against generated TrailerManifest schema (R20).
    TrailerManifest, _ = trailer_manifest_models()
    TrailerManifest.model_validate({
        "schema": "sdt.trailer-manifest/1",
        "trailers": [pub.manifest_entry],
    })

    audits = studio.list_audits(caller=OWNER_CALLER)
    assert len(audits) == 1
    assert audits[0]["audit_id"] == pub.audit_id
    assert audits[0]["approval_item_id"] == approval_id
    assert audits[0]["dry_run"] is True
    assert audits[0]["repo"] == "Agent-Hub-Demo"


# ------------------------------------------------------------------ (g) FastAPI HTTP Routes


def test_http_routes_owner_auth_and_end_to_end_reel_scout_to_studio_publish(settings):
    clock = FakeClock("2026-12-08T01:05:00+00:00")
    app = build_app(settings, tiers=_test_tiers(), clock=clock.epoch, memory=True, watch=False)

    video_svc = VideoMemoryService(
        settings,
        memory=app.state.jarvis_memory,
        public_memory=app.state.jarvis_public_memory,
        ledger=app.state.jarvis_ledger,
        media_fetcher=_offline_fetcher_boom,
    )
    app.state.jarvis_video = video_svc

    hooks = HookLibrary(settings.home / HOOK_LIBRARY_DB)
    scout = ReelScoutJob(
        video_service=video_svc,
        hook_library=hooks,
        tz=settings.timezone,
        clock=clock,
        caption_provider=lambda _item: CaptionFixture(
            captions_text=DEMO_VTT,
            title="HTTP Route Demo Video",
            channel="Private Demo Channel",
            duration_s=120.0,
            tags=("python", "demo"),
            text_on_screen=True,
        ),
    )
    # Reuse the shared ApprovalTray mounted by app.agents.routes (OperatorWorkforce).
    shared_tray = app.state.jarvis_operator_workforce.approval_tray
    studio = StudioCamJob(
        home_dir=settings.home,
        approval_tray=shared_tray,
        hook_library=hooks,
        tz=settings.timezone,
        clock=clock,
    )
    register_video_agent_routes(app, reel_scout=scout, studio_cam=studio, hook_library=hooks)

    token = app.state.jarvis_owner_token
    auth = {"Authorization": f"Bearer {token}"}

    owner_client = TestClient(app, client=LOOPBACK)
    remote_client = TestClient(app, client=REMOTE)

    # Unauthenticated -> 401; remote/visitor -> 403.
    assert owner_client.get("/v1/jarvis/reel-scout/status").status_code == 401
    assert remote_client.get("/v1/jarvis/reel-scout/status", headers=auth).status_code == 403
    assert owner_client.get("/v1/jarvis/reel-scout/hooks?as_visitor=true", headers=auth).status_code == 403
    assert owner_client.get("/v1/jarvis/studio/status?as_visitor=true", headers=auth).status_code == 403

    # Enqueue a video URL and trigger Reel-Scout via HTTP.
    scout.enqueue_url("https://www.youtube.com/watch?v=httpTest001", intent="Check hook", caller=OWNER_CALLER)
    r_run = owner_client.post("/v1/jarvis/reel-scout/run", json={"force": False}, headers=auth)
    assert r_run.status_code == 200, r_run.text
    assert r_run.json()["processed_count"] == 1

    r_brief = owner_client.get("/v1/jarvis/reel-scout/briefing", headers=auth)
    assert r_brief.status_code == 200
    assert r_brief.json()["ready"] is True

    # Public hook stats endpoint (with API key auth) returns sanitized aggregates ONLY.
    r_stats = remote_client.get("/v1/jarvis/reel-scout/hooks/stats", headers=auth)
    assert r_stats.status_code == 200
    assert r_stats.json()["total_patterns"] == 1
    assert "Private Demo Channel" not in r_stats.text
    assert "httpTest001" not in r_stats.text

    # Studio-Cam rejects fork via HTTP 422.
    r_fork = owner_client.post(
        "/v1/jarvis/studio/release",
        json={"repo": "some-fork", "is_fork": True, "visibility": "public"},
        headers=auth,
    )
    assert r_fork.status_code == 422

    # Studio-Cam accepts public original release via HTTP 201.
    r_rel = owner_client.post(
        "/v1/jarvis/studio/release",
        json={
            "repo": "Sudeep-DigitalTwin",
            "release_tag": "v0.6.0",
            "visibility": "public",
            "is_fork": False,
            "owner_authored": True,
            "description": "3D interactive digital twin with operator robots",
            "language": "Python",
            "stars": 21,
            "forks": 3,
        },
        headers=auth,
    )
    assert r_rel.status_code == 201, r_rel.text
    approval_id = r_rel.json()["approval_item"]["id"]

    # Publish BEFORE approval -> HTTP 403 (PublishApprovalError).
    r_pre = owner_client.post(
        "/v1/jarvis/studio/publish",
        json={"approval_item_id": approval_id, "dry_run": True},
        headers=auth,
    )
    assert r_pre.status_code == 403

    # Approve via shared Approval Tray HTTP route -> Publish succeeds with 200 + audit record!
    r_app = owner_client.post(
        f"/v1/jarvis/agents/approvals/{approval_id}/approve",
        json={"decision_note": "Approved in HTTP test"},
        headers=auth,
    )
    assert r_app.status_code == 200

    r_pub = owner_client.post(
        "/v1/jarvis/studio/publish",
        json={"approval_item_id": approval_id, "dry_run": True, "release_tag": "trailers-2026.12"},
        headers=auth,
    )
    assert r_pub.status_code == 200, r_pub.text
    assert r_pub.json()["dry_run"] is True
    assert r_pub.json()["repo"] == "Sudeep-DigitalTwin"

    r_aud = owner_client.get("/v1/jarvis/studio/audits", headers=auth)
    assert r_aud.status_code == 200
    assert r_aud.json()["count"] == 1


def test_build_app_auto_mounts_reel_scout_and_studio_routes(settings) -> None:
    """Regression test: build_app() auto-discovers app.agents.studio.routes without manual registration."""
    def tiers(_s, _ledger):
        return [
            Tier(LOCAL, FakeEngine(LOCAL), lambda p: f"local-{p}"),
            Tier(CLAUDE, FakeEngine(CLAUDE), lambda p: f"claude-{p}"),
            Tier(AGY, FakeEngine(AGY), lambda p: f"agy-{p}"),
            Tier(CLOUD, FakeEngine(CLOUD), lambda p: f"cloud-{p}"),
        ]

    app = build_app(settings, tiers=tiers, memory=False)
    openapi_paths = app.openapi()["paths"]
    assert "/v1/jarvis/reel-scout/hooks/stats" in openapi_paths
    assert "/v1/jarvis/studio/status" in openapi_paths

    token = app.state.jarvis_owner_token
    auth = {"Authorization": f"Bearer {token}"}
    owner_client = TestClient(app, client=LOOPBACK)

    r_stats = owner_client.get("/v1/jarvis/reel-scout/hooks/stats", headers=auth)
    assert r_stats.status_code == 200, r_stats.text
    assert "total_patterns" in r_stats.json()

    r_status = owner_client.get("/v1/jarvis/studio/status", headers=auth)
    assert r_status.status_code == 200, r_status.text
    assert r_status.json()["agent_id"] == "studio_cam"

