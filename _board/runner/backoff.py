"""Quota / HTTP 429 backoff state machine for the Always-On Builder Workforce (SDT-OPS-007).

Parses:
- Claude CLI ``rate_limit_event`` NDJSON / dicts (verified live in ``SDT-RES-003``:
  ``status="rejected"``, ``rateLimitType="five_hour"``, ``resetsAt=<epoch>``),
- Claude CLI ``result`` error payloads with ``api_error_status=429`` or quota wording,
- Antigravity / generic HTTP 429 / ``RESOURCE_EXHAUSTED`` responses,
- ``Retry-After`` delta seconds, RFC-7231 HTTP dates, ISO-8601 timestamps, and ``HH:MM`` UTC.

Switches lanes cleanly (``claude`` -> ``gemini`` -> ``sonnet``) or computes a clean sleep
duration until the earliest reset timestamp — never tight-loop hammering.
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Mapping, Sequence

DEFAULT_LANES: tuple[str, ...] = ("claude", "gemini", "sonnet")
DEFAULT_BASE_BACKOFF_S = 60.0
DEFAULT_MAX_BACKOFF_S = 900.0
DEFAULT_MIN_SLEEP_S = 5.0
DEFAULT_RESET_BUFFER_S = 5.0
DEFAULT_UTILIZATION_RESERVE = 0.80  # Matches HybridRouter claude_reserve (SDT-RES-003)

LIMIT_WORDS_RE = re.compile(
    r"usage limit|rate limit|limit reached|hit your limit|out of (?:extra )?usage|"
    r"resource_exhausted|quota|\b429\b",
    re.I,
)
RETRY_AFTER_LINE_RE = re.compile(r"retry[-_ ]after\s*[:=]\s*([^\r\n,;]+)", re.I)
RESETS_AT_LINE_RE = re.compile(r"resets?[_-]?at\s*[:=]\s*([0-9TZ:.\-+]+)", re.I)
HHMM_RE = re.compile(r"^(\d{1,2}):(\d{2})$")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _format_iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_iso(raw: str | None) -> datetime | None:
    if not raw:
        return None
    text = raw.strip()
    if not text:
        return None
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def parse_timestamp(value: Any, *, now: datetime | None = None) -> datetime | None:
    """Parse epoch seconds/milliseconds, ISO-8601, HTTP-date, or HH:MM UTC."""
    if value is None or isinstance(value, bool):
        return None
    current = (now or _utc_now()).astimezone(timezone.utc)

    if isinstance(value, (int, float)):
        ts = float(value)
        if ts <= 0:
            return None
        if ts > 1e12:  # epoch milliseconds
            ts /= 1000.0
        return datetime.fromtimestamp(ts, tz=timezone.utc)

    text = str(value).strip()
    if not text:
        return None

    # Pure numeric string -> epoch seconds (or milliseconds).
    if re.fullmatch(r"\d+(?:\.\d+)?", text):
        ts = float(text)
        if ts <= 0:
            return None
        if ts > 1e12:
            ts /= 1000.0
        return datetime.fromtimestamp(ts, tz=timezone.utc)

    # HH:MM UTC format (used by board.py pause --until HH:MM)
    m = HHMM_RE.match(text)
    if m:
        h, minute = int(m.group(1)), int(m.group(2))
        if 0 <= h <= 23 and 0 <= minute <= 59:
            candidate = current.replace(hour=h, minute=minute, second=0, microsecond=0)
            if candidate <= current:
                candidate += timedelta(days=1)
            return candidate

    iso = _parse_iso(text)
    if iso is not None:
        return iso

    try:
        parsed = parsedate_to_datetime(text)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except (TypeError, ValueError, IndexError):
        return None


def parse_retry_after(value: Any, *, now: datetime | None = None) -> tuple[datetime | None, float | None]:
    """Parse HTTP ``Retry-After`` (delta seconds, HTTP-date, or ISO-8601).

    Returns ``(reset_at, retry_after_seconds)``.
    """
    if value is None or isinstance(value, bool):
        return None, None
    current = (now or _utc_now()).astimezone(timezone.utc)

    if isinstance(value, (int, float)):
        secs = max(0.0, float(value))
        return current + timedelta(seconds=secs), secs

    text = str(value).strip()
    if not text:
        return None, None

    # Delta-seconds per RFC 9110 §10.2.3 (e.g. "120" or "45.5")
    if re.fullmatch(r"\d+(?:\.\d+)?", text):
        secs = float(text)
        # Guard against passing a raw epoch timestamp into retry_after (> 10 years in seconds).
        if secs > 315_360_000:
            dt = parse_timestamp(secs, now=current)
            return dt, max(0.0, (dt - current).total_seconds()) if dt else None
        return current + timedelta(seconds=secs), secs

    dt = parse_timestamp(text, now=current)
    if dt is not None:
        return dt, max(0.0, (dt - current).total_seconds())
    return None, None


@dataclass(frozen=True)
class QuotaSignal:
    is_rate_limited: bool
    resets_at: datetime | None = None
    retry_after_s: float | None = None
    window: str | None = None
    utilization: float | None = None
    status_code: int | None = None
    reason: str = ""


def _extract_claude_rate_info(
    info: Mapping[str, Any],
    *,
    now: datetime,
    automated_reserve: float | None = None,
) -> QuotaSignal | None:
    status = str(info.get("status") or "").lower()
    window = info.get("rateLimitType") or info.get("window")
    windows = info.get("unifiedWindows") or {}

    utilization: float | None = None
    resets_raw = info.get("resetsAt") or info.get("resets_at")
    if window and isinstance(windows, Mapping) and isinstance(windows.get(window), Mapping):
        win_obj = windows[window]
        if win_obj.get("utilization") is not None:
            utilization = float(win_obj["utilization"])
        if resets_raw is None:
            resets_raw = win_obj.get("resetsAt") or win_obj.get("resets_at")
    if utilization is None and isinstance(windows, Mapping) and windows:
        vals = [
            float(w["utilization"])
            for w in windows.values()
            if isinstance(w, Mapping) and w.get("utilization") is not None
        ]
        if vals:
            utilization = max(vals)

    resets_at = parse_timestamp(resets_raw, now=now)
    retry_s = max(0.0, (resets_at - now).total_seconds()) if resets_at else None

    if status == "rejected":
        return QuotaSignal(
            is_rate_limited=True,
            resets_at=resets_at,
            retry_after_s=retry_s,
            window=str(window) if window else None,
            utilization=utilization,
            status_code=429,
            reason=f"rate_limit_event rejected ({window or 'unknown'})",
        )
    if (
        automated_reserve is not None
        and utilization is not None
        and utilization >= automated_reserve
        and resets_at is not None
        and resets_at > now
    ):
        return QuotaSignal(
            is_rate_limited=True,
            resets_at=resets_at,
            retry_after_s=retry_s,
            window=str(window) if window else None,
            utilization=utilization,
            status_code=429,
            reason=f"automated utilization reserve reached ({utilization:.2f} >= {automated_reserve:.2f})",
        )
    return QuotaSignal(
        is_rate_limited=False,
        resets_at=resets_at,
        retry_after_s=retry_s,
        window=str(window) if window else None,
        utilization=utilization,
        reason="allowed",
    )


def _ndjson_events(text: str) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for line in text.splitlines():
        s = line.strip()
        if not s.startswith("{"):
            continue
        try:
            obj = json.loads(s)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            events.append(obj)
    return events


def parse_quota_signal(
    payload: str | Mapping[str, Any] | Sequence[Mapping[str, Any]],
    *,
    headers: Mapping[str, Any] | None = None,
    status_code: int | None = None,
    now: datetime | None = None,
    automated_reserve: float | None = None,
) -> QuotaSignal | None:
    """Inspect CLI NDJSON, dicts, HTTP headers, or error text for quota/429 signals."""
    current = (now or _utc_now()).astimezone(timezone.utc)

    # 1. Inspect HTTP headers first if provided.
    header_reset: datetime | None = None
    header_retry_s: float | None = None
    if headers:
        lowered = {str(k).lower(): v for k, v in headers.items()}
        if "retry-after" in lowered:
            header_reset, header_retry_s = parse_retry_after(lowered["retry-after"], now=current)
        elif "x-ratelimit-reset" in lowered:
            header_reset = parse_timestamp(lowered["x-ratelimit-reset"], now=current)
            if header_reset:
                header_retry_s = max(0.0, (header_reset - current).total_seconds())

    events: list[Mapping[str, Any]] = []
    raw_text = ""
    if isinstance(payload, Mapping):
        events = [payload]
    elif isinstance(payload, str):
        raw_text = payload
        events = _ndjson_events(payload)
    elif isinstance(payload, Sequence):
        events = [e for e in payload if isinstance(e, Mapping)]

    # 2. Check structured events (Claude CLI stream-json or structured dict).
    last_quota: QuotaSignal | None = None
    for event in events:
        if event.get("type") == "rate_limit_event" and isinstance(event.get("rate_limit_info"), Mapping):
            sig = _extract_claude_rate_info(
                event["rate_limit_info"], now=current, automated_reserve=automated_reserve
            )
            if sig and sig.is_rate_limited:
                return sig
            last_quota = sig
        elif "rate_limit_info" in event and isinstance(event["rate_limit_info"], Mapping):
            sig = _extract_claude_rate_info(
                event["rate_limit_info"], now=current, automated_reserve=automated_reserve
            )
            if sig and sig.is_rate_limited:
                return sig
            last_quota = sig
        elif "resetsAt" in event or "rateLimitType" in event:
            sig = _extract_claude_rate_info(event, now=current, automated_reserve=automated_reserve)
            if sig and sig.is_rate_limited:
                return sig
            last_quota = sig

        # Direct retry_after / resets_at fields on dict payloads
        ev_status = event.get("api_error_status") or event.get("status_code") or status_code
        ev_text = str(event.get("result") or event.get("error") or event.get("message") or "")
        is_err = bool(event.get("is_error") or event.get("type") == "error")
        if ev_status == 429 or (is_err and LIMIT_WORDS_RE.search(ev_text)):
            ra_val = event.get("retry_after") or event.get("Retry-After")
            ra_reset, ra_s = parse_retry_after(ra_val, now=current)
            resets_at = (
                parse_timestamp(event.get("resets_at") or event.get("resetsAt"), now=current)
                or ra_reset
                or (last_quota.resets_at if last_quota else None)
                or header_reset
            )
            retry_s = (
                ra_s
                if ra_s is not None
                else (
                    max(0.0, (resets_at - current).total_seconds())
                    if resets_at is not None
                    else header_retry_s
                )
            )
            return QuotaSignal(
                is_rate_limited=True,
                resets_at=resets_at,
                retry_after_s=retry_s,
                window=last_quota.window if last_quota else event.get("window"),
                utilization=last_quota.utilization if last_quota else None,
                status_code=int(ev_status) if isinstance(ev_status, int) else 429,
                reason=ev_text[:160] or "HTTP 429 rate limit",
            )

    # 3. Inspect raw text / HTTP 429 fallback.
    if status_code == 429 or (raw_text and LIMIT_WORDS_RE.search(raw_text)):
        ra_reset, ra_s = header_reset, header_retry_s
        m_ra = RETRY_AFTER_LINE_RE.search(raw_text)
        if m_ra:
            ra_reset, ra_s = parse_retry_after(m_ra.group(1).strip(), now=current)
        if ra_reset is None:
            m_res = RESETS_AT_LINE_RE.search(raw_text)
            if m_res:
                ra_reset = parse_timestamp(m_res.group(1).strip(), now=current)
                if ra_reset:
                    ra_s = max(0.0, (ra_reset - current).total_seconds())
        return QuotaSignal(
            is_rate_limited=True,
            resets_at=ra_reset,
            retry_after_s=ra_s,
            status_code=status_code or 429,
            reason=raw_text.strip().splitlines()[0][:160] if raw_text.strip() else "HTTP 429",
        )

    if last_quota is not None:
        return last_quota
    return None


@dataclass
class LaneBackoffState:
    lane: str
    status: str = "ready"  # "ready" | "backing_off"
    reset_at: str | None = None
    consecutive_hits: int = 0
    last_reason: str | None = None
    window: str | None = None
    last_hit_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> LaneBackoffState:
        return cls(
            lane=str(data["lane"]),
            status=str(data.get("status", "ready")),
            reset_at=data.get("reset_at"),
            consecutive_hits=int(data.get("consecutive_hits", 0)),
            last_reason=data.get("last_reason"),
            window=data.get("window"),
            last_hit_at=data.get("last_hit_at"),
        )


@dataclass(frozen=True)
class BackoffDecision:
    action: str  # "run" | "switch_lane" | "sleep"
    lane: str | None
    sleep_seconds: float
    wake_at: str | None
    reason: str


class QuotaBackoffManager:
    """State machine managing per-lane quota cooldowns, lane switching, and clean sleeps."""

    def __init__(
        self,
        *,
        lanes: Sequence[str] = DEFAULT_LANES,
        state_path: Path | None = None,
        base_backoff_s: float = DEFAULT_BASE_BACKOFF_S,
        max_backoff_s: float = DEFAULT_MAX_BACKOFF_S,
        min_sleep_s: float = DEFAULT_MIN_SLEEP_S,
        reset_buffer_s: float = DEFAULT_RESET_BUFFER_S,
    ) -> None:
        self.lanes = tuple(lanes) or DEFAULT_LANES
        self.state_path = Path(state_path) if state_path else None
        self.base_backoff_s = max(1.0, float(base_backoff_s))
        self.max_backoff_s = max(self.base_backoff_s, float(max_backoff_s))
        self.min_sleep_s = max(1.0, float(min_sleep_s))
        self.reset_buffer_s = max(0.0, float(reset_buffer_s))
        self._states: dict[str, LaneBackoffState] = {
            lane: LaneBackoffState(lane=lane) for lane in self.lanes
        }
        self._load()

    def _load(self) -> None:
        if not self.state_path or not self.state_path.exists():
            return
        try:
            raw = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        for lane, item in (raw.get("lanes") or {}).items():
            if isinstance(item, Mapping):
                self._states[lane] = LaneBackoffState.from_dict({"lane": lane, **item})

    def save(self) -> None:
        if not self.state_path:
            return
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema": "sdt.runner-backoff/1",
            "lanes": {k: v.to_dict() for k, v in self._states.items()},
        }
        tmp = self.state_path.with_name(f"{self.state_path.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        for _ in range(20):
            try:
                os.replace(tmp, self.state_path)
                return
            except PermissionError:
                time.sleep(0.05)
        tmp.unlink(missing_ok=True)

    def state_for(self, lane: str) -> LaneBackoffState:
        if lane not in self._states:
            self._states[lane] = LaneBackoffState(lane=lane)
        return self._states[lane]

    def refresh(self, *, now: datetime | None = None) -> None:
        """Clear any lane whose backoff reset timestamp has passed."""
        current = (now or _utc_now()).astimezone(timezone.utc)
        changed = False
        for st in self._states.values():
            if st.status != "backing_off":
                continue
            reset_dt = _parse_iso(st.reset_at)
            if reset_dt is None or current >= reset_dt:
                st.status = "ready"
                st.reset_at = None
                changed = True
        if changed:
            self.save()

    def is_available(self, lane: str, *, now: datetime | None = None) -> bool:
        self.refresh(now=now)
        return self.state_for(lane).status == "ready"

    def record_success(self, lane: str) -> None:
        st = self.state_for(lane)
        st.status = "ready"
        st.reset_at = None
        st.consecutive_hits = 0
        st.last_reason = None
        st.window = None
        self.save()

    def record_quota_hit(
        self,
        lane: str,
        signal: QuotaSignal | None = None,
        *,
        now: datetime | None = None,
    ) -> LaneBackoffState:
        """Transition ``lane`` into backing_off with an exact reset or exponential fallback."""
        current = (now or _utc_now()).astimezone(timezone.utc)
        st = self.state_for(lane)
        st.consecutive_hits += 1
        st.status = "backing_off"
        st.last_hit_at = _format_iso(current)
        st.last_reason = (signal.reason if signal else "") or "quota/429 backoff"
        st.window = signal.window if signal else None

        exp_wait = min(
            self.max_backoff_s,
            self.base_backoff_s * (2 ** min(st.consecutive_hits - 1, 6)),
        )

        reset_dt: datetime | None = None
        if signal is not None:
            if signal.resets_at is not None:
                candidate = signal.resets_at.astimezone(timezone.utc) + timedelta(
                    seconds=self.reset_buffer_s
                )
                # Guard against past timestamps / clock skew causing 0s tight loops.
                if (candidate - current).total_seconds() >= self.min_sleep_s:
                    reset_dt = candidate
            elif signal.retry_after_s is not None:
                wait_s = max(self.min_sleep_s, float(signal.retry_after_s) + self.reset_buffer_s)
                reset_dt = current + timedelta(seconds=wait_s)

        if reset_dt is None:
            reset_dt = current + timedelta(seconds=max(self.min_sleep_s, exp_wait))

        st.reset_at = _format_iso(reset_dt)
        self.save()
        return st

    def next_decision(
        self,
        *,
        current_lane: str | None = None,
        candidate_lanes: Sequence[str] | None = None,
        now: datetime | None = None,
    ) -> BackoffDecision:
        """Choose the next ready lane (switching cleanly) or return a clean sleep interval."""
        current = (now or _utc_now()).astimezone(timezone.utc)
        self.refresh(now=current)

        ordered = tuple(candidate_lanes) if candidate_lanes else self.lanes
        if not ordered:
            return BackoffDecision(
                action="sleep",
                lane=None,
                sleep_seconds=self.min_sleep_s,
                wake_at=_format_iso(current + timedelta(seconds=self.min_sleep_s)),
                reason="no candidate lanes configured",
            )

        for lane in ordered:
            st = self.state_for(lane)
            if st.status == "ready":
                if current_lane and lane != current_lane:
                    prev_st = self.state_for(current_lane)
                    return BackoffDecision(
                        action="switch_lane",
                        lane=lane,
                        sleep_seconds=0.0,
                        wake_at=None,
                        reason=(
                            f"switched from {current_lane} "
                            f"({prev_st.last_reason or 'backing off'}) to {lane}"
                        ),
                    )
                return BackoffDecision(
                    action="run",
                    lane=lane,
                    sleep_seconds=0.0,
                    wake_at=None,
                    reason=f"lane {lane} ready",
                )

        # Every candidate lane is currently backing off: sleep cleanly until earliest reset.
        reset_candidates: list[tuple[datetime, str]] = []
        for lane in ordered:
            st = self.state_for(lane)
            dt = _parse_iso(st.reset_at)
            if dt is not None:
                reset_candidates.append((dt, lane))

        if reset_candidates:
            earliest_dt, earliest_lane = min(reset_candidates, key=lambda pair: pair[0])
            sleep_s = max(self.min_sleep_s, (earliest_dt - current).total_seconds())
            wake_dt = current + timedelta(seconds=sleep_s)
            return BackoffDecision(
                action="sleep",
                lane=None,
                sleep_seconds=round(sleep_s, 3),
                wake_at=_format_iso(wake_dt),
                reason=(
                    f"all candidate lanes backing off; sleeping {int(sleep_s)}s "
                    f"until {earliest_lane} resets"
                ),
            )

        wake_dt = current + timedelta(seconds=self.min_sleep_s)
        return BackoffDecision(
            action="sleep",
            lane=None,
            sleep_seconds=self.min_sleep_s,
            wake_at=_format_iso(wake_dt),
            reason="all candidate lanes backing off; minimum safety sleep",
        )

    def snapshot(self) -> dict[str, dict[str, Any]]:
        return {lane: st.to_dict() for lane, st in self._states.items()}
