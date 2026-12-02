"""Self-watch quality & privacy review loop for Brag Studio trailers (SDT-JRV-012; doc 14 §5.4 & §7).

Inspects generated clip metadata, keyframe health, captions/readability (~0.3 s/word),
hook timing (<= 2.0 s), duration/frame-count consistency, WebP poster cap (<= 120 KiB),
licence credits (Gate 4), and non-relaxable privacy gates (Gate 1 & 2, R16/R21/R25).

Produces structured ``pass`` / ``revise`` / ``needs_owner`` verdicts with strictly bounded
retries (``MAX_SELF_WATCH_RETRIES = 2``).
"""
from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Literal, Mapping, Sequence

from ...core.settings import REPO_ROOT
from ..pii_scrubber import OutboundPiiScrubber

MAX_SELF_WATCH_RETRIES = 2
MIN_DURATION_S = 15.0
MAX_DURATION_S = 25.0
MAX_HOOK_LATENCY_S = 2.0
SECONDS_PER_READABLE_WORD = 0.3
MAX_POSTER_BYTES = 122_880  # 120 KiB (trailer-manifest.schema.json)
MIN_KEYFRAME_LUMA_VAR = 64.0  # std >= 8.0 (matches tools/brag-studio/gates.py)
MIN_KEYFRAME_ENTROPY_BITS = 1.0
FRAME_COUNT_TOLERANCE = 3

ALLOWED_LICENCES: frozenset[str] = frozenset({
    "CC0",
    "CC BY 4.0",
    "MIT",
    "Apache-2.0",
    "OFL-1.1",
    "own-work",
})

VerdictType = Literal["pass", "revise", "needs_owner"]


@dataclass(frozen=True)
class SelfWatchIssue:
    """One structured finding from the self-watch review loop (never stores raw secrets)."""

    code: str
    gate: Literal["privacy_scan", "self_watch", "file_checks", "licences"]
    severity: Literal["critical", "error", "warning"]
    message: str
    suggested_fix: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "gate": self.gate,
            "severity": self.severity,
            "message": self.message,
            "suggested_fix": self.suggested_fix,
        }


@dataclass(frozen=True)
class ClipArtifact:
    """Rendered clip metadata, captions, frames, credits, and text assets inspected by self-watch."""

    repo: str
    title: str
    duration_s: float
    fps: float
    frame_count: int
    width: int
    height: int
    poster_bytes: int
    poster_is_frame_zero: bool = True
    hook_first_beat_s: float = 1.2
    cuts_per_minute: float = 12.0
    pacing_band: tuple[float, float] = (6.0, 45.0)
    readable_lines: tuple[dict[str, Any], ...] = ()
    captions_text: str = ""
    share_copy: str = ""
    brag_plan_md: str = ""
    frame_metrics: tuple[dict[str, Any], ...] = ()
    frame_ocr_texts: tuple[str, ...] = ()
    credits: tuple[dict[str, Any], ...] = ()
    format: Literal["landscape", "vertical", "square"] = "landscape"
    artifact_dir: str = ""
    text_targets: tuple[Path, ...] = ()

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any]) -> ClipArtifact:
        band_raw = data.get("pacing_band") or (6.0, 45.0)
        if isinstance(band_raw, Mapping):
            band = (
                float(band_raw.get("min_cuts_per_min", 6.0)),
                float(band_raw.get("max_cuts_per_min", 45.0)),
            )
        else:
            seq = list(band_raw)
            band = (float(seq[0]), float(seq[1])) if len(seq) >= 2 else (6.0, 45.0)
        targets = tuple(Path(p) for p in (data.get("text_targets") or ()))
        return cls(
            repo=str(data.get("repo") or ""),
            title=str(data.get("title") or data.get("repo") or ""),
            duration_s=float(data.get("duration_s", 20.0)),
            fps=float(data.get("fps", 30.0)),
            frame_count=int(data.get("frame_count", int(round(float(data.get("duration_s", 20.0)) * float(data.get("fps", 30.0)))))),
            width=int(data.get("width", 1920)),
            height=int(data.get("height", 1080)),
            poster_bytes=int(data.get("poster_bytes", 24_000)),
            poster_is_frame_zero=bool(data.get("poster_is_frame_zero", True)),
            hook_first_beat_s=float(data.get("hook_first_beat_s", 1.2)),
            cuts_per_minute=float(data.get("cuts_per_minute", 12.0)),
            pacing_band=band,
            readable_lines=tuple(dict(x) for x in (data.get("readable_lines") or ())),
            captions_text=str(data.get("captions_text") or ""),
            share_copy=str(data.get("share_copy") or ""),
            brag_plan_md=str(data.get("brag_plan_md") or ""),
            frame_metrics=tuple(dict(x) for x in (data.get("frame_metrics") or ())),
            frame_ocr_texts=tuple(str(x) for x in (data.get("frame_ocr_texts") or ())),
            credits=tuple(dict(x) for x in (data.get("credits") or ())),
            format=data.get("format", "landscape"),
            artifact_dir=str(data.get("artifact_dir") or ""),
            text_targets=targets,
        )


@dataclass(frozen=True)
class SelfWatchVerdict:
    """Outcome of a single self-watch inspection pass."""

    verdict: VerdictType
    passed: bool
    score: float
    attempt: int
    max_retries: int
    gates: dict[str, bool]
    issues: tuple[SelfWatchIssue, ...] = field(default_factory=tuple)
    revisions_requested: tuple[str, ...] = field(default_factory=tuple)
    privacy_categories: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "verdict": self.verdict,
            "passed": self.passed,
            "score": round(self.score, 2),
            "attempt": self.attempt,
            "max_retries": self.max_retries,
            "gates": dict(self.gates),
            "issues": [i.to_dict() for i in self.issues],
            "revisions_requested": list(self.revisions_requested),
            "privacy_categories": dict(self.privacy_categories),
        }


@dataclass(frozen=True)
class SelfWatchLoopResult:
    """Aggregated outcome of the bounded self-watch review + retry loop."""

    final_verdict: SelfWatchVerdict
    final_artifact: ClipArtifact
    attempts: tuple[SelfWatchVerdict, ...]
    retries_used: int
    needs_owner: bool

    @property
    def passed(self) -> bool:
        return self.final_verdict.passed

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "needs_owner": self.needs_owner,
            "retries_used": self.retries_used,
            "total_attempts": len(self.attempts),
            "final_verdict": self.final_verdict.to_dict(),
            "attempts": [a.to_dict() for a in self.attempts],
        }


def _word_count(text: str) -> int:
    return len(re.findall(r"\b\w+(?:'\w+)?\b", text or ""))


def _run_node_privacy_scan(targets: Sequence[Path], repo_root: Path = REPO_ROOT) -> tuple[bool, list[str]]:
    """Optionally invoke ``node scripts/privacy-scan.mjs`` over existing text targets."""
    existing = [p.resolve() for p in targets if Path(p).is_file()]
    if not existing:
        return True, []
    script = repo_root / "scripts" / "privacy-scan.mjs"
    node_bin = shutil.which("node")
    if not script.is_file() or not node_bin:
        return True, []
    proc = subprocess.run(
        [node_bin, str(script), *[str(p) for p in existing]],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode == 0:
        return True, []
    lines = [
        ln.strip()
        for ln in (proc.stdout + "\n" + proc.stderr).splitlines()
        if ln.strip() and not ln.strip().startswith("privacy-scan:")
    ]
    return False, [f"privacy-scan exit {proc.returncode} ({len(lines)} finding(s))"]


class SelfWatchReviewer:
    """Inspects Brag Studio renders against doc 14 §5.4 gates with bounded retries (<= 2)."""

    def __init__(
        self,
        *,
        scrubber: OutboundPiiScrubber | None = None,
        min_duration_s: float = MIN_DURATION_S,
        max_duration_s: float = MAX_DURATION_S,
        max_hook_latency_s: float = MAX_HOOK_LATENCY_S,
        min_seconds_per_word: float = SECONDS_PER_READABLE_WORD,
        run_node_privacy_scan: bool = False,
        repo_root: Path = REPO_ROOT,
    ) -> None:
        self.scrubber = scrubber or OutboundPiiScrubber()
        self.min_duration_s = float(min_duration_s)
        self.max_duration_s = float(max_duration_s)
        self.max_hook_latency_s = float(max_hook_latency_s)
        self.min_seconds_per_word = float(min_seconds_per_word)
        self.run_node_privacy_scan = bool(run_node_privacy_scan)
        self.repo_root = Path(repo_root)

    def inspect(
        self,
        clip: ClipArtifact | Mapping[str, Any],
        *,
        attempt: int = 1,
        max_retries: int = MAX_SELF_WATCH_RETRIES,
    ) -> SelfWatchVerdict:
        """Inspect a single clip render and return a structured ``pass`` / ``revise`` / ``needs_owner`` verdict."""
        artifact = clip if isinstance(clip, ClipArtifact) else ClipArtifact.from_mapping(clip)
        capped_retries = min(max(0, int(max_retries)), MAX_SELF_WATCH_RETRIES)

        issues: list[SelfWatchIssue] = []
        revisions: list[str] = []
        privacy_categories: dict[str, int] = {}

        def _add_issue(
            code: str,
            gate: Literal["privacy_scan", "self_watch", "file_checks", "licences"],
            severity: Literal["critical", "error", "warning"],
            message: str,
            suggested_fix: str,
        ) -> None:
            issues.append(
                SelfWatchIssue(
                    code=code,
                    gate=gate,
                    severity=severity,
                    message=message,
                    suggested_fix=suggested_fix,
                )
            )
            if suggested_fix not in revisions:
                revisions.append(suggested_fix)

        # --- Gate 1 & 2 (Privacy — ALWAYS non-relaxable, R16/R21/R23/R25) ---
        text_surfaces: list[tuple[str, str]] = [
            ("brag_plan_md", artifact.brag_plan_md),
            ("captions_text", artifact.captions_text),
            ("share_copy", artifact.share_copy),
            ("title", artifact.title),
        ]
        for idx, line in enumerate(artifact.readable_lines):
            text_surfaces.append((f"readable_lines[{idx}]", str(line.get("text") or "")))
        for idx, ocr in enumerate(artifact.frame_ocr_texts):
            text_surfaces.append((f"frame_ocr[{idx}]", ocr))

        for surface_name, content in text_surfaces:
            if not content:
                continue
            found = self.scrubber.scan_findings(content)
            for cat, count in found.items():
                privacy_categories[cat] = privacy_categories.get(cat, 0) + count
            if found:
                cats = ", ".join(f"{k}={v}" for k, v in sorted(found.items()))
                _add_issue(
                    code="privacy_violation",
                    gate="privacy_scan",
                    severity="critical",
                    message=f"Privacy gate hit in {surface_name}: {cats}",
                    suggested_fix="scrub_privacy_violation",
                )

        if self.run_node_privacy_scan and artifact.text_targets:
            ok_node, node_msgs = _run_node_privacy_scan(artifact.text_targets, repo_root=self.repo_root)
            if not ok_node:
                _add_issue(
                    code="privacy_scan_script_failed",
                    gate="privacy_scan",
                    severity="critical",
                    message="; ".join(node_msgs),
                    suggested_fix="scrub_privacy_violation",
                )

        # --- Gate 2: Self-watch quality checks (hook, readability, pacing, frames) ---
        if artifact.hook_first_beat_s > self.max_hook_latency_s:
            _add_issue(
                code="hook_too_late",
                gate="self_watch",
                severity="error",
                message=(
                    f"Hook lands at {artifact.hook_first_beat_s:.2f}s "
                    f"(exceeds <= {self.max_hook_latency_s:.1f}s requirement)."
                ),
                suggested_fix="tighten_hook_under_2s",
            )

        for idx, line in enumerate(artifact.readable_lines):
            if bool(line.get("decorative", False)):
                continue  # Decorative texture text is exempt (doc 14 §5.4)
            words = _word_count(str(line.get("text") or ""))
            shown_s = float(line.get("duration_s", 0.0))
            required_s = round(words * self.min_seconds_per_word, 2)
            if words > 0 and shown_s + 1e-6 < required_s:
                _add_issue(
                    code="caption_unreadable_fast",
                    gate="self_watch",
                    severity="error",
                    message=(
                        f"Readable line #{idx} ({words} words) shown for {shown_s:.2f}s "
                        f"(< {required_s:.2f}s at {self.min_seconds_per_word:.1f}s/word)."
                    ),
                    suggested_fix="extend_caption_read_time",
                )

        band_min, band_max = artifact.pacing_band
        if artifact.cuts_per_minute < band_min or artifact.cuts_per_minute > band_max:
            _add_issue(
                code="pacing_out_of_band",
                gate="self_watch",
                severity="warning",
                message=(
                    f"Pacing {artifact.cuts_per_minute:.1f} cuts/min outside target band "
                    f"[{band_min:.1f}, {band_max:.1f}]."
                ),
                suggested_fix="adjust_pacing_to_band",
            )

        if not artifact.captions_text.strip():
            _add_issue(
                code="captions_missing",
                gate="self_watch",
                severity="error",
                message="Captions text is empty; readable captions are required.",
                suggested_fix="add_grounded_captions",
            )

        for idx, fm in enumerate(artifact.frame_metrics):
            var = float(fm.get("luma_variance", MIN_KEYFRAME_LUMA_VAR))
            ent = float(fm.get("entropy_bits", MIN_KEYFRAME_ENTROPY_BITS))
            if var < MIN_KEYFRAME_LUMA_VAR or ent < MIN_KEYFRAME_ENTROPY_BITS:
                _add_issue(
                    code="blank_or_flat_keyframe",
                    gate="self_watch",
                    severity="error",
                    message=(
                        f"Keyframe #{idx} appears blank/flat "
                        f"(luma_variance={var:.1f}, entropy_bits={ent:.2f})."
                    ),
                    suggested_fix="rerender_non_blank_frames",
                )

        # --- Gate 3: File & technical checks ---
        if artifact.duration_s < self.min_duration_s or artifact.duration_s > self.max_duration_s:
            _add_issue(
                code="duration_out_of_range",
                gate="file_checks",
                severity="error",
                message=(
                    f"Duration {artifact.duration_s:.2f}s outside allowed range "
                    f"[{self.min_duration_s:.1f}s, {self.max_duration_s:.1f}s]."
                ),
                suggested_fix="adjust_duration_to_20s",
            )

        expected_frames = int(round(artifact.duration_s * artifact.fps))
        if artifact.fps <= 0 or abs(artifact.frame_count - expected_frames) > FRAME_COUNT_TOLERANCE:
            _add_issue(
                code="frame_count_mismatch",
                gate="file_checks",
                severity="error",
                message=(
                    f"Frame count {artifact.frame_count} mismatches duration*fps "
                    f"({expected_frames} at {artifact.fps:.1f} fps)."
                ),
                suggested_fix="fix_frame_count",
            )

        if not artifact.poster_is_frame_zero:
            _add_issue(
                code="poster_not_frame_zero",
                gate="file_checks",
                severity="error",
                message="Poster image is not aligned with frame 0 / opening hero frame.",
                suggested_fix="bake_poster_frame_zero",
            )

        if artifact.poster_bytes <= 0 or artifact.poster_bytes > MAX_POSTER_BYTES:
            _add_issue(
                code="poster_size_invalid",
                gate="file_checks",
                severity="error",
                message=(
                    f"Poster size {artifact.poster_bytes} bytes must be in (0, {MAX_POSTER_BYTES}] "
                    "(<= 120 KiB cap)."
                ),
                suggested_fix="compress_poster_under_120kb",
            )

        if artifact.width < 360 or artifact.height < 360:
            _add_issue(
                code="dimensions_too_small",
                gate="file_checks",
                severity="error",
                message=f"Video dimensions {artifact.width}x{artifact.height} are below minimum.",
                suggested_fix="set_standard_resolution",
            )

        # --- Gate 4: Licence manifest check (R19) ---
        if not artifact.credits:
            _add_issue(
                code="credits_missing",
                gate="licences",
                severity="error",
                message="Licence credits manifest is empty.",
                suggested_fix="attach_allowed_licence_credits",
            )
        else:
            for idx, cred in enumerate(artifact.credits):
                lic = str(cred.get("licence") or "")
                if lic not in ALLOWED_LICENCES:
                    _add_issue(
                        code="disallowed_licence",
                        gate="licences",
                        severity="critical",
                        message=f"Credit #{idx} has disallowed licence {lic!r}.",
                        suggested_fix="replace_disallowed_licence",
                    )
                elif not cred.get("what") or not cred.get("author"):
                    _add_issue(
                        code="incomplete_credit",
                        gate="licences",
                        severity="error",
                        message=f"Credit #{idx} is missing required 'what' or 'author' field.",
                        suggested_fix="attach_allowed_licence_credits",
                    )

        gates = {
            "privacy_scan": not any(i.gate == "privacy_scan" for i in issues),
            "self_watch": not any(
                i.gate == "self_watch" and i.severity in ("critical", "error") for i in issues
            ),
            "file_checks": not any(i.gate == "file_checks" for i in issues),
            "licences": not any(i.gate == "licences" for i in issues),
        }

        # Score: start at 100, deduct by severity.
        deductions = 0.0
        for iss in issues:
            if iss.severity == "critical":
                deductions += 50.0
            elif iss.severity == "error":
                deductions += 20.0
            else:
                deductions += 7.5
        score = max(0.0, round(100.0 - deductions, 2))

        all_passed = all(gates.values())
        if all_passed:
            verdict: VerdictType = "pass"
        elif attempt <= capped_retries:
            verdict = "revise"
        else:
            verdict = "needs_owner"

        return SelfWatchVerdict(
            verdict=verdict,
            passed=all_passed,
            score=score,
            attempt=attempt,
            max_retries=capped_retries,
            gates=gates,
            issues=tuple(issues),
            revisions_requested=tuple(revisions),
            privacy_categories=privacy_categories,
        )

    def review_with_retries(
        self,
        render_fn: Callable[[int, list[str]], ClipArtifact | Mapping[str, Any]],
        *,
        max_retries: int = MAX_SELF_WATCH_RETRIES,
    ) -> SelfWatchLoopResult:
        """Execute render + self-watch inspection with bounded retries (hard cap ``<= 2``)."""
        capped_retries = min(max(0, int(max_retries)), MAX_SELF_WATCH_RETRIES)
        max_attempts = 1 + capped_retries
        attempts: list[SelfWatchVerdict] = []
        revisions: list[str] = []
        last_artifact: ClipArtifact | None = None

        for attempt in range(1, max_attempts + 1):
            rendered = render_fn(attempt, list(revisions))
            artifact = rendered if isinstance(rendered, ClipArtifact) else ClipArtifact.from_mapping(rendered)
            last_artifact = artifact
            verdict = self.inspect(artifact, attempt=attempt, max_retries=capped_retries)
            attempts.append(verdict)
            if verdict.passed:
                return SelfWatchLoopResult(
                    final_verdict=verdict,
                    final_artifact=artifact,
                    attempts=tuple(attempts),
                    retries_used=attempt - 1,
                    needs_owner=False,
                )
            revisions = list(verdict.revisions_requested)

        assert last_artifact is not None
        final_v = attempts[-1]
        return SelfWatchLoopResult(
            final_verdict=final_v,
            final_artifact=last_artifact,
            attempts=tuple(attempts),
            retries_used=len(attempts) - 1,
            needs_owner=True,
        )
