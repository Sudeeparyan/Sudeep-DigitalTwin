"""Studio-Cam Brag Studio release-triggered job with hard R25 publish gate (SDT-JRV-012).

Implements doc 14 §5–7 & AGENTS.md R16/R19/R20/R23/R25:
- Accepts ONLY **public, owner-authored, non-fork** repositories; private repos, forks, or
  non-owner repos are hard-rejected with :class:`RepoEligibilityError` BEFORE any render work.
- Enforces Studio-Cam daily video cap (default **2 videos/day**, doc 14 §5.3) and token cap.
- Consults :class:`HookLibrary` for structural hook pattern and target pacing band (sanitized
  aggregate structure only — NEVER copies private watch notes or other creators' lines).
- Invokes the Brag Studio dry-run render pipeline (or injected fixture renderer) and runs the
  bounded :class:`SelfWatchReviewer` loop (``<= 2`` retries) + privacy gate.
- Creates a **pending Owner Approval Tray** item (never auto-approves).
- **Hard Publish Gate (:class:`PublishApprovalError`)**: attempting to publish before an
  explicit owner approval record exists in :class:`ApprovalTray` is ALWAYS blocked!
- After explicit owner approval, dry-run publish validates the ``TrailerManifest`` entry
  (``packages/world-data/generated/py/trailer_manifest.py``, R20) and writes an immutable
  publish audit record.
"""
from __future__ import annotations

import contextlib
import importlib.util
import json
import re
import secrets
import sqlite3
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Literal, Mapping
from zoneinfo import ZoneInfo

from ...core.owner import VISITOR, Caller
from ...core.settings import REPO_ROOT
from ..approval_tray import (
    APPROVAL_TRAY_DB,
    ApprovalItem,
    ApprovalTray,
    ApprovalTrayError,
)
from ..pii_scrubber import OutboundPiiScrubber
from ..policy import AgentBudgetExceededError
from ..reel_scout.hooks import HOOK_LIBRARY_DB, HookLibrary
from .self_watch import (
    MAX_SELF_WATCH_RETRIES,
    ClipArtifact,
    SelfWatchLoopResult,
    SelfWatchReviewer,
)

STUDIO_CAM_DB = "studio_cam.sqlite3"
DEFAULT_OWNER_LOGIN = "Sudeeparyan"
DEFAULT_TARGET_REPO = "Sudeeparyan/Sudeep-DigitalTwin"
DEFAULT_DAILY_VIDEO_CAP = 2
DEFAULT_DAILY_TOKEN_CAP = 35_000
DEFAULT_CLOUD_USD_CAP = 0.0
ESTIMATED_TOKENS_PER_RENDER = 3_500

_REPO_NAME_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
_GITHUB_URL_RE = re.compile(
    r"^https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$"
)
_RELEASE_TAG_RE = re.compile(r"^trailers-[0-9]{4}\.[0-9]{2}$")
_TRAILER_MANIFEST_MODEL_PATH = (
    REPO_ROOT / "packages" / "world-data" / "generated" / "py" / "trailer_manifest.py"
)


class StudioCamError(Exception):
    """Base error for Studio-Cam Brag Studio operations."""


class RepoEligibilityError(ValueError, StudioCamError):
    """Raised when a repo is private, a fork, anonymous, or not owner-authored (R25)."""


class PublishApprovalError(PermissionError, StudioCamError):
    """Raised whenever publishing is attempted without verified explicit owner approval (R25)."""


class StudioBudgetExceededError(AgentBudgetExceededError, StudioCamError):
    """Raised when Studio-Cam daily video or token caps are exhausted."""


@lru_cache(maxsize=1)
def trailer_manifest_models() -> tuple[type[Any], type[Any]]:
    """Load generated ``TrailerManifest`` and ``Trailer`` Pydantic contracts (R20)."""
    mod_name = "sdt_generated_trailer_manifest"
    if mod_name in sys.modules:
        mod = sys.modules[mod_name]
        return mod.TrailerManifest, mod.Trailer
    spec = importlib.util.spec_from_file_location(mod_name, _TRAILER_MANIFEST_MODEL_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"TrailerManifest model not found at {_TRAILER_MANIFEST_MODEL_PATH}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod.TrailerManifest, mod.Trailer


def _coerce_datetime(clock: Callable[[], datetime | float], zone: ZoneInfo) -> datetime:
    raw = clock()
    if isinstance(raw, datetime):
        dt = raw if raw.tzinfo is not None else raw.replace(tzinfo=timezone.utc)
        return dt.astimezone(zone)
    return datetime.fromtimestamp(float(raw), tz=timezone.utc).astimezone(zone)


def _owner_from_url(url: str | None) -> str | None:
    if not url or not isinstance(url, str):
        return None
    m = _GITHUB_URL_RE.match(url.strip())
    return m.group(1) if m else None


@dataclass(frozen=True)
class ReleaseEvent:
    """Release or milestone trigger describing a candidate repository for Brag Studio."""

    repo: str
    release_tag: str = "v1.0.0"
    owner: str = DEFAULT_OWNER_LOGIN
    visibility: str = "public"
    is_fork: bool = False
    owner_authored: bool = True
    private: bool = False
    kind: str = "original"
    upstream: str | None = None
    url: str = ""
    description: str = ""
    language: str = "Python"
    languages: dict[str, int] = field(default_factory=dict)
    stars: int = 0
    forks: int = 0
    dirs: tuple[str, ...] = ()
    key_files: tuple[str, ...] = ()
    format: Literal["landscape", "vertical", "square"] = "landscape"
    tags: tuple[str, ...] = ()

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any]) -> ReleaseEvent:
        repo = str(data.get("repo") or data.get("name") or "").strip()
        owner = str(data.get("owner") or "").strip()
        url = str(data.get("url") or "").strip()
        if not owner and url:
            owner = _owner_from_url(url) or ""
        if not owner and data.get("owner_authored", True) and repo and not data.get("anonymous"):
            owner = DEFAULT_OWNER_LOGIN
        if not url and owner and repo:
            url = f"https://github.com/{owner}/{repo}"

        tree = data.get("tree") if isinstance(data.get("tree"), Mapping) else {}
        dirs = tuple(str(d) for d in (data.get("dirs") or tree.get("dirs") or ()))
        key_files = tuple(str(f) for f in (data.get("key_files") or tree.get("key_files") or ()))
        raw_langs = data.get("languages")
        langs = {str(k): int(v) for k, v in raw_langs.items()} if isinstance(raw_langs, Mapping) else {}

        is_fork = bool(
            data.get("is_fork") is True
            or data.get("fork") is True
            or data.get("isFork") is True
            or str(data.get("kind") or "").strip().lower() == "fork"
            or bool(data.get("upstream"))
        )
        is_private = bool(
            data.get("private") is True
            or data.get("isPrivate") is True
            or str(data.get("visibility") or "").strip().lower() == "private"
        )
        visibility = str(data.get("visibility") or ("private" if is_private else "public")).strip().lower()
        return cls(
            repo=repo,
            release_tag=str(data.get("release_tag") or data.get("tag") or "v1.0.0").strip(),
            owner=owner,
            visibility=visibility,
            is_fork=is_fork,
            owner_authored=bool(data.get("owner_authored", True)),
            private=is_private,
            kind=str(data.get("kind") or ("fork" if is_fork else "original")).strip().lower(),
            upstream=str(data["upstream"]).strip() if data.get("upstream") else None,
            url=url,
            description=str(data.get("description") or data.get("milestone") or "").strip(),
            language=str(data.get("language") or "Python").strip(),
            languages=langs,
            stars=int(data.get("stars", 0)),
            forks=int(data.get("forks", 0)),
            dirs=dirs,
            key_files=key_files,
            format=data.get("format", "landscape"),
            tags=tuple(str(t) for t in (data.get("tags") or ())),
        )


def validate_repo_eligibility(
    event: ReleaseEvent,
    *,
    expected_owner: str = DEFAULT_OWNER_LOGIN,
) -> None:
    """Enforce R25: Brag Studio accepts ONLY public, owner-authored, non-fork repositories."""
    reasons: list[str] = []

    if not event.repo or not _REPO_NAME_RE.match(event.repo):
        reasons.append("missing or invalid repository name")

    if event.private or event.visibility.lower() != "public":
        reasons.append(
            f"repository '{event.repo or '<unknown>'}' is not public (visibility={event.visibility!r}, R25)"
        )

    if event.is_fork or event.kind == "fork" or bool(event.upstream):
        suffix = f" (upstream={event.upstream})" if event.upstream else ""
        reasons.append(
            f"repository '{event.repo or '<unknown>'}' is a fork{suffix}; Brag Studio covers original repos only (R25)"
        )

    if not event.owner_authored:
        reasons.append(
            f"repository '{event.repo or '<unknown>'}' is not owner-authored (R25)"
        )

    if not event.owner or event.owner.lower() != expected_owner.lower():
        reasons.append(
            f"repository owner {event.owner!r} does not match expected owner {expected_owner!r} (R25)"
        )

    url_owner = _owner_from_url(event.url)
    if event.url and url_owner and url_owner.lower() != expected_owner.lower():
        reasons.append(
            f"repository URL owner {url_owner!r} does not match expected owner {expected_owner!r} (R25)"
        )

    if reasons:
        raise RepoEligibilityError("Refused by R25 eligibility gate: " + "; ".join(reasons))


StudioRenderer = Callable[
    [ReleaseEvent, Mapping[str, Any], Path, int, list[str]],
    ClipArtifact | Mapping[str, Any],
]

StudioPublisher = Callable[[dict[str, Any], bool], dict[str, Any]]


def default_dry_run_renderer(
    event: ReleaseEvent,
    hook_plan: Mapping[str, Any],
    out_dir: Path,
    attempt: int,
    revisions: list[str],
) -> ClipArtifact:
    """Deterministic offline dry-run Brag Studio renderer grounded strictly in ``ReleaseEvent``.

    Writes ``brag-plan.md``, ``storyboard.json``, ``captions.srt``, ``share-copy.txt``,
    ``credits.json``, and ``metadata.json`` into ``out_dir`` and responds cleanly to
    self-watch revision directives.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    pattern = str(hook_plan.get("pattern") or "demo-first")
    pacing_band = hook_plan.get("pacing_band") or {"min_cuts_per_min": 10.0, "max_cuts_per_min": 28.0}
    min_cpm = float(pacing_band.get("min_cuts_per_min", 10.0))
    max_cpm = float(pacing_band.get("max_cuts_per_min", 28.0))
    target_cpm = round((min_cpm + max_cpm) / 2.0, 2)
    target_first_cut = min(2.0, float(hook_plan.get("target_first_cut_s", 1.5)))

    duration_s = 20.0
    fps = 30.0
    frame_count = int(round(duration_s * fps))
    width, height = (
        (1920, 1080)
        if event.format == "landscape"
        else (1080, 1920)
        if event.format == "vertical"
        else (1080, 1080)
    )

    hook_summary = (
        event.description
        or f"Public original {event.language} project ({event.release_tag})"
    )[:96]
    url = event.url or f"https://github.com/{event.owner}/{event.repo}"

    readable_lines = [
        {"text": f"{event.repo} {event.release_tag}", "duration_s": 4.5, "decorative": False},
        {"text": hook_summary, "duration_s": 5.5, "decorative": False},
        {"text": f"Built with {event.language} ({event.stars} stars)", "duration_s": 5.0, "decorative": False},
        {"text": f"Inspect source at {url}", "duration_s": 5.0, "decorative": False},
    ]

    brag_plan_md = "\n".join([
        f"# Brag Plan — {event.repo} ({event.release_tag})",
        "",
        f"- **Repo:** `{event.owner}/{event.repo}` ({url})",
        f"- **Hook Pattern (Hook Library):** `{pattern}` (target first beat <= {target_first_cut:.2f}s)",
        f"- **Target Pacing Band:** {min_cpm:.1f}–{max_cpm:.1f} cuts/min (planned {target_cpm:.1f} cuts/min)",
        f"- **Visual Beats:** {', '.join(hook_plan.get('visual_beats') or ['opening:' + pattern])}",
        f"- **Attempt:** {attempt} (revisions applied: {', '.join(revisions) or 'none'})",
        f"- **Format:** `{event.format}` ({width}x{height} @ {int(fps)} fps, {duration_s:.1f}s)",
        "",
        "## Scenes",
        f"1. 0.0s–4.5s: {event.repo} — {hook_summary}",
        f"2. 4.5s–10.0s: Architecture ({len(event.dirs)} dirs, {len(event.key_files)} key files)",
        f"3. 10.0s–15.0s: Verified Stack ({event.language}, {event.stars} stars, {event.forks} forks)",
        f"4. 15.0s–20.0s: Open-source CTA ({url})",
        "",
    ])
    captions_srt = "\n".join([
        "1",
        "00:00:00,000 --> 00:00:04,500",
        f"Meet {event.repo} {event.release_tag}: {hook_summary}.",
        "",
        "2",
        "00:00:04,500 --> 00:00:10,000",
        f"Public original {event.language} repository by {event.owner}.",
        "",
        "3",
        "00:00:10,000 --> 00:00:15,000",
        f"Tracked with {event.stars} stars and {event.forks} forks on GitHub.",
        "",
        "4",
        "00:00:15,000 --> 00:00:20,000",
        f"Inspect the public source code at {url}.",
        "",
    ])
    share_copy = (
        f"{event.repo} ({event.release_tag}): {hook_summary}. "
        f"Public original {event.language} project. Code: {url}\n"
    )
    credits = [
        {
            "what": "Kinetic visuals and architecture cards",
            "author": f"{event.owner} (Brag Studio dry-run renderer)",
            "licence": "own-work",
            "url": url,
        },
        {
            "what": "Synthesised ambient soundtrack",
            "author": f"{event.owner} (Brag Studio synth)",
            "licence": "own-work",
            "url": None,
        },
    ]

    plan_path = out_dir / "brag-plan.md"
    captions_path = out_dir / "captions.srt"
    share_path = out_dir / "share-copy.txt"
    credits_path = out_dir / "credits.json"
    storyboard_path = out_dir / "storyboard.json"
    metadata_path = out_dir / "metadata.json"

    plan_path.write_text(brag_plan_md, encoding="utf-8")
    captions_path.write_text(captions_srt, encoding="utf-8")
    share_path.write_text(share_copy, encoding="utf-8")
    credits_path.write_text(json.dumps(credits, indent=2) + "\n", encoding="utf-8")
    storyboard_path.write_text(
        json.dumps(
            {
                "schema": "sdt.brag-storyboard/1",
                "repo": event.repo,
                "release_tag": event.release_tag,
                "hook_pattern": pattern,
                "pacing_band": {"min_cuts_per_min": min_cpm, "max_cuts_per_min": max_cpm},
                "duration_s": duration_s,
                "fps": fps,
                "format": event.format,
                "attempt": attempt,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    metadata_path.write_text(
        json.dumps(
            {
                "schema": "sdt.brag-metadata/1",
                "repo": event.repo,
                "release_tag": event.release_tag,
                "dry_run": True,
                "owner_approved": False,
                "duration_s": duration_s,
                "fps": fps,
                "format": event.format,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    frame_metrics = (
        {"fraction": 0.10, "luma_variance": 420.0, "entropy_bits": 4.2},
        {"fraction": 0.35, "luma_variance": 510.0, "entropy_bits": 4.6},
        {"fraction": 0.65, "luma_variance": 480.0, "entropy_bits": 4.5},
        {"fraction": 0.90, "luma_variance": 390.0, "entropy_bits": 4.1},
    )

    return ClipArtifact(
        repo=event.repo,
        title=f"{event.repo} - {hook_summary}"[:120],
        duration_s=duration_s,
        fps=fps,
        frame_count=frame_count,
        width=width,
        height=height,
        poster_bytes=28_400,
        poster_is_frame_zero=True,
        hook_first_beat_s=target_first_cut,
        cuts_per_minute=target_cpm,
        pacing_band=(min_cpm, max_cpm),
        readable_lines=tuple(readable_lines),
        captions_text=captions_srt,
        share_copy=share_copy,
        brag_plan_md=brag_plan_md,
        frame_metrics=frame_metrics,
        credits=tuple(credits),
        format=event.format,
        artifact_dir=out_dir.name,
        text_targets=(plan_path, captions_path, share_path, credits_path, storyboard_path, metadata_path),
    )


@dataclass(frozen=True)
class StudioJobResult:
    job_id: str
    repo: str
    release_tag: str
    hook_pattern: str
    hook_plan: dict[str, Any]
    self_watch: SelfWatchLoopResult
    approval_item: ApprovalItem
    status: Literal["awaiting_approval", "needs_owner"]
    created_at: str
    budget: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "job_id": self.job_id,
            "repo": self.repo,
            "release_tag": self.release_tag,
            "hook_pattern": self.hook_pattern,
            "hook_plan": dict(self.hook_plan),
            "self_watch": self.self_watch.to_dict(),
            "approval_item": self.approval_item.to_dict(),
            "status": self.status,
            "created_at": self.created_at,
            "budget": dict(self.budget),
        }


@dataclass(frozen=True)
class PublishResult:
    audit_id: str
    approval_item_id: str
    job_id: str
    repo: str
    release_tag: str
    dry_run: bool
    published: bool
    video_url: str
    approved_on: str
    published_at: str
    manifest_entry: dict[str, Any]
    commands: list[list[str]]

    def to_dict(self) -> dict[str, Any]:
        return {
            "audit_id": self.audit_id,
            "approval_item_id": self.approval_item_id,
            "job_id": self.job_id,
            "repo": self.repo,
            "release_tag": self.release_tag,
            "dry_run": self.dry_run,
            "published": self.published,
            "video_url": self.video_url,
            "approved_on": self.approved_on,
            "published_at": self.published_at,
            "manifest_entry": dict(self.manifest_entry),
            "commands": [list(c) for c in self.commands],
        }


class StudioCamJob:
    """Release-triggered Brag Studio orchestrator with Hook Library, self-watch, and hard publish gate."""

    agent_id = "studio_cam"
    telemetry_id = "studio-cam"
    robot_name = "Studio-Cam"

    def __init__(
        self,
        *,
        home_dir: Path,
        approval_tray: ApprovalTray | None = None,
        hook_library: HookLibrary | None = None,
        reviewer: SelfWatchReviewer | None = None,
        renderer: StudioRenderer | None = None,
        scrubber: OutboundPiiScrubber | None = None,
        tz: str = "Europe/Dublin",
        clock: Callable[[], datetime | float] | None = None,
        expected_owner: str = DEFAULT_OWNER_LOGIN,
        target_repo: str = DEFAULT_TARGET_REPO,
        daily_video_cap: int = DEFAULT_DAILY_VIDEO_CAP,
        daily_token_cap: int = DEFAULT_DAILY_TOKEN_CAP,
        cloud_usd_cap: float = DEFAULT_CLOUD_USD_CAP,
        artifacts_root: Path | None = None,
    ) -> None:
        self.home_dir = Path(home_dir).resolve()
        self.home_dir.mkdir(parents=True, exist_ok=True)
        self.tz_name = tz
        self.zone = ZoneInfo(tz)
        self.clock: Callable[[], datetime | float] = clock or time.time
        self.expected_owner = expected_owner
        self.target_repo = target_repo
        self.daily_video_cap = max(0, int(daily_video_cap))
        self.daily_token_cap = max(0, int(daily_token_cap))
        self.cloud_usd_cap = max(0.0, float(cloud_usd_cap))
        self.artifacts_root = Path(artifacts_root) if artifacts_root is not None else (self.home_dir / "studio_artifacts")
        self.artifacts_root.mkdir(parents=True, exist_ok=True)

        tray_clock: Callable[[], float] = lambda: _coerce_datetime(self.clock, timezone.utc).timestamp()
        self.approval_tray = approval_tray or ApprovalTray(self.home_dir / APPROVAL_TRAY_DB, clock=tray_clock)
        self.hook_library = hook_library or HookLibrary(self.home_dir / HOOK_LIBRARY_DB)
        self.scrubber = scrubber or OutboundPiiScrubber()
        self.reviewer = reviewer or SelfWatchReviewer(scrubber=self.scrubber)
        self.renderer: StudioRenderer = renderer or default_dry_run_renderer
        self.db_path = self.home_dir / STUDIO_CAM_DB
        self._init_db()

    def _init_db(self) -> None:
        with self._db() as db:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS studio_usage (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    day TEXT NOT NULL,
                    videos INTEGER NOT NULL DEFAULT 0,
                    tokens INTEGER NOT NULL DEFAULT 0,
                    cloud_usd REAL NOT NULL DEFAULT 0.0,
                    repo TEXT NOT NULL DEFAULT '',
                    ts TEXT NOT NULL
                )
                """
            )
            db.execute("CREATE INDEX IF NOT EXISTS idx_studio_usage_day ON studio_usage (day)")
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS studio_jobs (
                    job_id TEXT PRIMARY KEY,
                    approval_item_id TEXT NOT NULL UNIQUE,
                    repo TEXT NOT NULL,
                    release_tag TEXT NOT NULL,
                    hook_pattern TEXT NOT NULL,
                    status TEXT NOT NULL,
                    self_watch_passed INTEGER NOT NULL,
                    self_watch_score REAL NOT NULL,
                    retries_used INTEGER NOT NULL,
                    needs_owner INTEGER NOT NULL,
                    event_json TEXT NOT NULL,
                    artifact_json TEXT NOT NULL,
                    gates_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS studio_publish_audit (
                    audit_id TEXT PRIMARY KEY,
                    approval_item_id TEXT NOT NULL,
                    job_id TEXT NOT NULL,
                    repo TEXT NOT NULL,
                    release_tag TEXT NOT NULL,
                    dry_run INTEGER NOT NULL,
                    published INTEGER NOT NULL,
                    approved_by TEXT NOT NULL,
                    approved_at TEXT NOT NULL,
                    published_at TEXT NOT NULL,
                    video_url TEXT NOT NULL,
                    manifest_json TEXT NOT NULL
                )
                """
            )

    @contextlib.contextmanager
    def _db(self):
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def now(self) -> datetime:
        return _coerce_datetime(self.clock, self.zone)

    def _usage_totals(self, day: str) -> tuple[int, int, float]:
        with self._db() as db:
            row = db.execute(
                """
                SELECT COALESCE(SUM(videos), 0), COALESCE(SUM(tokens), 0), COALESCE(SUM(cloud_usd), 0.0)
                FROM studio_usage
                WHERE day = ?
                """,
                (day,),
            ).fetchone()
        return int(row[0]), int(row[1]), float(row[2])

    def _check_and_debit_budget(self, day: str, *, repo: str, tokens: int, ts_iso: str) -> dict[str, Any]:
        used_videos, used_tokens, _ = self._usage_totals(day)
        if used_videos + 1 > self.daily_video_cap:
            raise StudioBudgetExceededError(
                f"Studio-Cam daily video cap exhausted: used={used_videos} + 1 > cap={self.daily_video_cap}"
            )
        if used_tokens + tokens > self.daily_token_cap:
            raise StudioBudgetExceededError(
                f"Studio-Cam daily token cap exhausted: used={used_tokens} + {tokens} > cap={self.daily_token_cap}"
            )
        with self._db() as db:
            db.execute(
                """
                INSERT INTO studio_usage (day, videos, tokens, cloud_usd, repo, ts)
                VALUES (?, 1, ?, 0.0, ?, ?)
                """,
                (day, int(tokens), repo, ts_iso),
            )
        return self.budget_status()

    def budget_status(self) -> dict[str, Any]:
        local_now = self.now()
        day = local_now.date().isoformat()
        used_videos, used_tokens, used_usd = self._usage_totals(day)
        exhausted = (used_videos >= self.daily_video_cap) or (used_tokens >= self.daily_token_cap)
        return {
            "agent_id": self.agent_id,
            "day": day,
            "timezone": self.tz_name,
            "videos_used": used_videos,
            "daily_video_cap": self.daily_video_cap,
            "videos_remaining": max(0, self.daily_video_cap - used_videos),
            "tokens_used": used_tokens,
            "daily_token_cap": self.daily_token_cap,
            "tokens_remaining": max(0, self.daily_token_cap - used_tokens),
            "cloud_usd_used": round(used_usd, 6),
            "cloud_usd_cap": round(self.cloud_usd_cap, 6),
            "exhausted": exhausted,
        }

    def run_for_release(
        self,
        release_event: ReleaseEvent | Mapping[str, Any],
        *,
        max_retries: int = MAX_SELF_WATCH_RETRIES,
        caller: Caller = Caller(owner=True, via="studio-cam-trigger"),
    ) -> StudioJobResult:
        """Process a release event -> R25 eligibility gate -> Hook Library -> render -> self-watch -> Approval Tray."""
        if not caller.owner:
            raise PermissionError("Studio-Cam release job is owner-only (R25)")

        event = (
            release_event
            if isinstance(release_event, ReleaseEvent)
            else ReleaseEvent.from_mapping(release_event)
        )

        # 1. Hard R25 repo eligibility gate BEFORE budget debit, HookLibrary, or rendering.
        validate_repo_eligibility(event, expected_owner=self.expected_owner)

        local_now = self.now()
        day = local_now.date().isoformat()
        created_at = local_now.isoformat(timespec="seconds")

        # 2. Enforce Studio-Cam daily budget cap (default 2 videos/day).
        budget_snap = self._check_and_debit_budget(
            day,
            repo=event.repo,
            tokens=ESTIMATED_TOKENS_PER_RENDER,
            ts_iso=created_at,
        )

        # 3. Consult HookLibrary for sanitized structural blueprint.
        primary_tag = event.tags[0] if event.tags else (event.language.lower() if event.language else None)
        hook_plan = self.hook_library.recommend_for_studio(tag=primary_tag)

        # 4. Run bounded self-watch review loop (<= 2 retries) around renderer.
        job_id = f"stu-{secrets.token_hex(6)}"
        job_dir = self.artifacts_root / f"{event.repo}-{job_id}"

        def _render_attempt(attempt: int, revisions: list[str]) -> ClipArtifact | Mapping[str, Any]:
            attempt_dir = job_dir / f"attempt-{attempt}"
            return self.renderer(event, hook_plan, attempt_dir, attempt, revisions)

        loop_result = self.reviewer.review_with_retries(
            _render_attempt,
            max_retries=max_retries,
        )
        final_verdict = loop_result.final_verdict
        final_artifact = loop_result.final_artifact

        # 5. Enqueue pending item in Owner Approval Tray (NEVER auto-approved!).
        needs_owner = loop_result.needs_owner
        title_prefix = "[Needs Owner] " if needs_owner else ""
        tray_title = f"{title_prefix}Brag Studio Trailer ({event.release_tag}): {event.repo}"
        tray_preview = (
            f"Public original repo '{event.owner}/{event.repo}' ({event.release_tag}). "
            f"Hook='{hook_plan['pattern']}', self-watch={final_verdict.verdict} "
            f"({final_verdict.score:.1f}/100, retries={loop_result.retries_used}). "
            "Explicit owner approval required before publishing."
        )
        payload = {
            "job_id": job_id,
            "repo": event.repo,
            "owner": event.owner,
            "visibility": "public",
            "is_fork": False,
            "owner_authored": True,
            "release_tag": event.release_tag,
            "hook_pattern": hook_plan["pattern"],
            "pacing_band": hook_plan["pacing_band"],
            "self_watch_verdict": final_verdict.verdict,
            "self_watch_score": final_verdict.score,
            "retries_used": loop_result.retries_used,
            "needs_owner": needs_owner,
            "gates": dict(final_verdict.gates),
            "duration_s": final_artifact.duration_s,
            "format": final_artifact.format,
            "poster_bytes": final_artifact.poster_bytes,
            "owner_approved": False,
        }
        approval_item = self.approval_tray.queue_draft(
            agent_id=self.agent_id,
            action_type="publish_video",
            title=tray_title,
            preview=tray_preview,
            payload=payload,
        )

        job_status: Literal["awaiting_approval", "needs_owner"] = (
            "needs_owner" if needs_owner else "awaiting_approval"
        )
        artifact_snapshot = {
            "repo": final_artifact.repo,
            "title": final_artifact.title,
            "duration_s": final_artifact.duration_s,
            "fps": final_artifact.fps,
            "frame_count": final_artifact.frame_count,
            "width": final_artifact.width,
            "height": final_artifact.height,
            "poster_bytes": final_artifact.poster_bytes,
            "format": final_artifact.format,
            "credits": list(final_artifact.credits),
            "captions_text": final_artifact.captions_text,
            "share_copy": final_artifact.share_copy,
            "brag_plan_md": final_artifact.brag_plan_md,
        }
        event_snapshot = {
            "repo": event.repo,
            "release_tag": event.release_tag,
            "owner": event.owner,
            "visibility": event.visibility,
            "is_fork": event.is_fork,
            "owner_authored": event.owner_authored,
            "private": event.private,
            "kind": event.kind,
            "upstream": event.upstream,
            "url": event.url,
        }

        with self._db() as db:
            db.execute(
                """
                INSERT INTO studio_jobs (
                    job_id, approval_item_id, repo, release_tag, hook_pattern,
                    status, self_watch_passed, self_watch_score, retries_used,
                    needs_owner, event_json, artifact_json, gates_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job_id,
                    approval_item.id,
                    event.repo,
                    event.release_tag,
                    str(hook_plan["pattern"]),
                    job_status,
                    1 if final_verdict.passed else 0,
                    float(final_verdict.score),
                    int(loop_result.retries_used),
                    1 if needs_owner else 0,
                    json.dumps(event_snapshot, ensure_ascii=False),
                    json.dumps(artifact_snapshot, ensure_ascii=False),
                    json.dumps(final_verdict.gates, ensure_ascii=False),
                    created_at,
                ),
            )

        return StudioJobResult(
            job_id=job_id,
            repo=event.repo,
            release_tag=event.release_tag,
            hook_pattern=str(hook_plan["pattern"]),
            hook_plan=dict(hook_plan),
            self_watch=loop_result,
            approval_item=approval_item,
            status=job_status,
            created_at=created_at,
            budget=budget_snap,
        )

    def publish_trailer(
        self,
        approval_item_id: str,
        *,
        caller: Caller = VISITOR,
        dry_run: bool = True,
        release_tag: str | None = None,
        publisher: StudioPublisher | None = None,
    ) -> PublishResult:
        """Hard R25 publish gate: refuses to publish unless explicit owner approval exists in the Approval Tray."""
        if not caller.owner:
            raise PublishApprovalError(
                f"Publishing requires an authenticated owner caller (got via={caller.via!r})"
            )

        if not approval_item_id or not approval_item_id.strip():
            raise PublishApprovalError("Missing approval_item_id: explicit owner approval in tray is required (R25).")

        # 1. Verify explicit owner approval record in ApprovalTray.
        try:
            approved_item = self.approval_tray.verify_approved_receipt(
                approval_item_id.strip(),
                agent_id=self.agent_id,
                action_type="publish_video",
            )
        except ApprovalTrayError as exc:
            raise PublishApprovalError(
                f"Publish blocked (R25): approval tray item {approval_item_id!r} is not explicitly approved ({exc})"
            ) from None

        # 2. Load Studio-Cam job record and re-verify R25 repo eligibility + all 4 automated gates.
        with self._db() as db:
            row = db.execute(
                "SELECT * FROM studio_jobs WHERE approval_item_id = ?",
                (approved_item.id,),
            ).fetchone()
        if row is None:
            raise PublishApprovalError(
                f"Publish blocked: no Studio-Cam render job found for approval item {approved_item.id!r}"
            )

        event = ReleaseEvent.from_mapping(json.loads(row["event_json"]))
        try:
            validate_repo_eligibility(event, expected_owner=self.expected_owner)
        except RepoEligibilityError as exc:
            raise PublishApprovalError(f"Publish blocked: {exc}") from None

        gates = json.loads(row["gates_json"])
        if not bool(int(row["self_watch_passed"])) or not all(bool(gates.get(k)) for k in ("privacy_scan", "self_watch", "file_checks", "licences")):
            raise PublishApprovalError(
                f"Publish blocked: automated gates did not all pass for job {row['job_id']!r} (gates={gates})"
            )

        artifact_data = json.loads(row["artifact_json"])
        # 3. Live privacy re-check before publishing (never trust stale records).
        for field_name in ("title", "captions_text", "share_copy", "brag_plan_md"):
            findings = self.scrubber.scan_findings(str(artifact_data.get(field_name) or ""))
            if findings:
                cats = ", ".join(f"{k}={v}" for k, v in sorted(findings.items()))
                raise PublishApprovalError(
                    f"Publish blocked: live privacy re-check failed on {field_name} ({cats})"
                )

        local_now = self.now()
        pub_tag = release_tag or f"trailers-{local_now.year:04d}.{local_now.month:02d}"
        if not _RELEASE_TAG_RE.match(pub_tag):
            raise PublishApprovalError(
                f"Publish blocked: release tag {pub_tag!r} must match trailers-YYYY.MM"
            )

        approved_on = (approved_item.decided_at or local_now.isoformat())[:10]
        video_url = (
            f"https://github.com/{self.target_repo}/releases/download/{pub_tag}/{event.repo}.mp4"
        )
        manifest_entry: dict[str, Any] = {
            "repo": event.repo,
            "title": str(artifact_data.get("title") or event.repo)[:120],
            "poster": f"trailers/{event.repo}.webp",
            "poster_bytes": int(artifact_data.get("poster_bytes") or 1),
            "video_url": video_url,
            "duration_s": round(float(artifact_data.get("duration_s") or 20.0), 3),
            "format": str(artifact_data.get("format") or "landscape"),
            "credits": list(artifact_data.get("credits") or []),
            "approved_on": approved_on,
            "gates": {
                "privacy_scan": True,
                "self_watch": True,
                "file_checks": True,
                "licences": True,
                "owner_approved": True,
            },
        }
        # Validate strictly against generated TrailerManifest contract (R20).
        TrailerManifest, _ = trailer_manifest_models()
        TrailerManifest.model_validate({
            "schema": "sdt.trailer-manifest/1",
            "trailers": [manifest_entry],
        })

        commands = [
            ["gh", "release", "view", pub_tag, "--repo", self.target_repo],
            [
                "gh",
                "release",
                "upload",
                pub_tag,
                f"brag.mp4#{event.repo}.mp4",
                "--clobber",
                "--repo",
                self.target_repo,
            ],
        ]

        published_flag = False
        if publisher is not None:
            pub_out = publisher(manifest_entry, dry_run)
            published_flag = bool(pub_out.get("published", not dry_run))
        elif not dry_run:
            raise PublishApprovalError(
                "Live GitHub Release upload requires an explicit publisher hook or tools/brag-studio/publish.py CLI run."
            )

        audit_id = f"pub-{secrets.token_hex(6)}"
        published_at = local_now.isoformat(timespec="seconds")
        with self._db() as db:
            db.execute(
                """
                INSERT INTO studio_publish_audit (
                    audit_id, approval_item_id, job_id, repo, release_tag,
                    dry_run, published, approved_by, approved_at, published_at,
                    video_url, manifest_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    audit_id,
                    approved_item.id,
                    str(row["job_id"]),
                    event.repo,
                    pub_tag,
                    1 if dry_run else 0,
                    1 if published_flag else 0,
                    caller.via,
                    approved_item.decided_at or published_at,
                    published_at,
                    video_url,
                    json.dumps(manifest_entry, ensure_ascii=False),
                ),
            )
            db.execute(
                "UPDATE studio_jobs SET status = ? WHERE job_id = ?",
                ("dry_run_published" if dry_run else "published", str(row["job_id"])),
            )

        return PublishResult(
            audit_id=audit_id,
            approval_item_id=approved_item.id,
            job_id=str(row["job_id"]),
            repo=event.repo,
            release_tag=pub_tag,
            dry_run=dry_run,
            published=published_flag,
            video_url=video_url,
            approved_on=approved_on,
            published_at=published_at,
            manifest_entry=manifest_entry,
            commands=commands,
        )

    def list_jobs(self, *, caller: Caller = VISITOR, limit: int = 50) -> list[dict[str, Any]]:
        if not caller.owner:
            raise PermissionError("Studio-Cam job list is owner-only (R25)")
        lim = max(1, min(int(limit), 200))
        with self._db() as db:
            rows = db.execute(
                "SELECT * FROM studio_jobs ORDER BY created_at DESC, rowid DESC LIMIT ?",
                (lim,),
            ).fetchall()
        return [
            {
                "job_id": str(r["job_id"]),
                "approval_item_id": str(r["approval_item_id"]),
                "repo": str(r["repo"]),
                "release_tag": str(r["release_tag"]),
                "hook_pattern": str(r["hook_pattern"]),
                "status": str(r["status"]),
                "self_watch_passed": bool(int(r["self_watch_passed"])),
                "self_watch_score": float(r["self_watch_score"]),
                "retries_used": int(r["retries_used"]),
                "needs_owner": bool(int(r["needs_owner"])),
                "gates": json.loads(r["gates_json"]),
                "created_at": str(r["created_at"]),
            }
            for r in rows
        ]

    def list_audits(self, *, caller: Caller = VISITOR, limit: int = 50) -> list[dict[str, Any]]:
        if not caller.owner:
            raise PermissionError("Studio-Cam publish audit list is owner-only (R25)")
        lim = max(1, min(int(limit), 200))
        with self._db() as db:
            rows = db.execute(
                "SELECT * FROM studio_publish_audit ORDER BY published_at DESC, rowid DESC LIMIT ?",
                (lim,),
            ).fetchall()
        return [
            {
                "audit_id": str(r["audit_id"]),
                "approval_item_id": str(r["approval_item_id"]),
                "job_id": str(r["job_id"]),
                "repo": str(r["repo"]),
                "release_tag": str(r["release_tag"]),
                "dry_run": bool(int(r["dry_run"])),
                "published": bool(int(r["published"])),
                "approved_by": str(r["approved_by"]),
                "approved_at": str(r["approved_at"]),
                "published_at": str(r["published_at"]),
                "video_url": str(r["video_url"]),
                "manifest_entry": json.loads(r["manifest_json"]),
            }
            for r in rows
        ]

    def status(self) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "telemetry_id": self.telemetry_id,
            "robot": self.robot_name,
            "expected_owner": self.expected_owner,
            "budget": self.budget_status(),
            "hook_recommendation": self.hook_library.recommend_for_studio(),
            "pending_approvals": self.approval_tray.pending_count(self.agent_id),
        }
