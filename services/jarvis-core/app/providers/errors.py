"""Why a tier did not answer. The router reads the type to decide what happens next (SDT-JRV-001)."""
from __future__ import annotations


class TierError(Exception):
    """Base: this tier did not answer this request."""


class TierUnavailable(TierError):
    """Not installed, not reachable, crashed or timed out. Counts towards the tier's breaker."""


class TierQuotaExhausted(TierError):
    """The subscription or provider limit is reached. The tier rests until ``resets_at`` (epoch seconds) if known."""

    def __init__(self, message: str, *, resets_at: float | None = None, window: str | None = None) -> None:
        super().__init__(message)
        self.resets_at = resets_at
        self.window = window


class TierRefused(TierError):
    """A rule said no (owner only, daily cap, visitor and public cloud off). Not a fault: no breaker change."""


class NoTierAvailable(Exception):
    """Every tier of the policy was tried or skipped. ``attempts`` lists (tier, reason) in order."""

    def __init__(self, policy: str, attempts: list[tuple[str, str]]) -> None:
        self.policy = policy
        self.attempts = attempts
        tried = "; ".join(f"{tier}: {reason}" for tier, reason in attempts) or "no tiers configured"
        super().__init__(f"no tier could answer a '{policy}' request ({tried})")
