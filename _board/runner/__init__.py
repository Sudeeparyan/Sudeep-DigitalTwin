"""Always-On Builder Workforce runner package (SDT-OPS-007).

Provides:
- ``leases``: Heartbeat lease tracking and safe stale-lease reaping.
- ``backoff``: Quota / HTTP 429 / Claude CLI ``rate_limit_event`` backoff state machine.
- ``lessons``: Structured cross-agent lessons store deduplicated by ``(task_id, slug)``.
- ``runner``: Dry-runnable builder workforce supervisor loop reading ``_board/state.json``
  via ``_board/board.py`` and enforcing R0, R7, R16, R22, and night-shift rules.
"""
from __future__ import annotations

from .backoff import (
    DEFAULT_LANES,
    BackoffDecision,
    LaneBackoffState,
    QuotaBackoffManager,
    QuotaSignal,
    parse_quota_signal,
    parse_retry_after,
)
from .leases import (
    PROTECTED_STATES,
    LeaseOwnershipError,
    LeaseRecord,
    LeaseStore,
    ReapedLease,
    ReapReport,
    SkippedLease,
    reap_stale_leases,
)
from .lessons import Lesson, LessonStore, normalize_slug

__all__ = [
    "BackoffDecision",
    "DEFAULT_LANES",
    "LaneBackoffState",
    "LeaseOwnershipError",
    "LeaseRecord",
    "LeaseStore",
    "Lesson",
    "LessonStore",
    "PROTECTED_STATES",
    "QuotaBackoffManager",
    "QuotaSignal",
    "ReapReport",
    "ReapedLease",
    "SkippedLease",
    "normalize_slug",
    "parse_quota_signal",
    "parse_retry_after",
    "reap_stale_leases",
]
