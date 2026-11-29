"""The 4-tier router: which tier answers a request, and what happens when one cannot (SDT-JRV-001, ADR-006).

    Tier 1 local (Ollama via OpenJarvis)  ->  Tier 2 Claude CLI  ->  Tier 3 Antigravity CLI  ->  Tier 4 cloud API (cap)

A request names a **policy** through its model id (``sdt/quick``, ``sdt/deep``, ``sdt/research``, ``sdt/background``),
which sets the order the tiers are tried in. A tier is skipped, and the next one tried, when:

- it is owner-only (Tiers 2-3, R22) and the caller is not the owner; a call that names no caller is a visitor;
- it is Tier 4, the caller is a visitor, and the owner has not allowed paid calls for visitors;
- it is resting: the provider reported its limit (rest until the reset time it gave, else 15 minutes), or it failed
  3 times in a row (rest 1 minute, doubling up to 16);
- the caller is an automated job and the Claude window is used past the owner's reserve (default 80%), so the
  owner's own sessions keep the rest of the window.

The router is an OpenJarvis ``InferenceEngine`` and is pinned with ``engine_instance`` / ``create_app(engine=...)``,
so OpenJarvis never swaps in a cloud engine on its own when Ollama is down (RES-001 §5 risk 2).
"""
from __future__ import annotations

import asyncio
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, AsyncIterator, Callable, Dict, List, Mapping, Sequence

from openjarvis.core.registry import EngineRegistry
from openjarvis.core.types import Message
from openjarvis.engine._stubs import InferenceEngine

from ..core.owner import VISITOR, Caller
from .errors import NoTierAvailable, TierError, TierQuotaExhausted, TierRefused, TierUnavailable

LOCAL, CLAUDE, AGY, CLOUD = "local", "claude_cli", "antigravity_cli", "cloud"
OWNER_ONLY = frozenset({CLAUDE, AGY})
POLICIES: Mapping[str, tuple[str, ...]] = {
    "quick": (LOCAL, CLAUDE, AGY, CLOUD),        # cheap first
    "deep": (CLAUDE, AGY, LOCAL, CLOUD),         # reasoning: the strongest subscription first
    "research": (AGY, CLAUDE, LOCAL, CLOUD),     # long context and web research: Antigravity first
    "background": (LOCAL, CLOUD),                # 24/7 jobs never spend the owner's subscriptions
}
MODEL_PREFIX = "sdt/"
QUOTA_REST_S = 15 * 60
FAIL_LIMIT = 3


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


@dataclass
class Breaker:
    open_until: float = 0.0
    reason: str = ""
    failures: int = 0

    def resting(self, now: float) -> bool:
        return now < self.open_until

    def quota(self, now: float, resets_at: float | None, why: str) -> None:
        self.open_until = resets_at if resets_at and resets_at > now else now + QUOTA_REST_S
        self.reason = why

    def failure(self, now: float, why: str) -> None:
        self.failures += 1
        self.reason = why
        if self.failures >= FAIL_LIMIT:
            self.open_until = now + 60 * 2 ** min(self.failures - FAIL_LIMIT, 4)

    def success(self) -> None:
        self.failures, self.open_until, self.reason = 0, 0.0, ""


@dataclass
class Tier:
    name: str
    engine: InferenceEngine
    model_for: Callable[[str], str]                 # policy -> the engine's own model id
    breaker: Breaker = field(default_factory=Breaker)
    quota: dict | None = None                       # last quota info the tier reported


@EngineRegistry.register("sdt_hybrid")
class HybridRouterEngine(InferenceEngine):
    engine_id = "sdt_hybrid"
    is_cloud = False  # it decides per request; Tier 2-4 results carry their own tier name

    def __init__(self, tiers: Sequence[Tier], *, claude_reserve: float = 0.8, public_cloud: bool = False,
                 clock: Callable[[], float] = time.time, on_result: Callable[[str, dict], None] | None = None) -> None:
        self.tiers = {t.name: t for t in tiers}
        self.claude_reserve = claude_reserve
        self.public_cloud = public_cloud
        self.clock = clock
        self.on_result = on_result
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ choosing
    @staticmethod
    def policy_of(model: str) -> str:
        name = model[len(MODEL_PREFIX):] if model.startswith(MODEL_PREFIX) else model
        return name if name in POLICIES else "quick"

    def _skip_reason(self, tier: Tier, caller: Caller, now: float) -> str | None:
        if tier.name in OWNER_ONLY and not caller.owner:
            return "owner only (R22)"
        if tier.name == CLOUD and not caller.owner and not self.public_cloud:
            return "paid API is not open to visitors (owner setting JARVIS_PUBLIC_CLOUD)"
        if tier.breaker.resting(now):
            return f"resting until {_iso(tier.breaker.open_until)}: {tier.breaker.reason}"
        q = tier.quota
        if (tier.name == CLAUDE and caller.automated and q and q.get("utilization") is not None
                and q["utilization"] >= self.claude_reserve and (q.get("resets_at") or 0) > now):
            return (f"{q['utilization']:.0%} of the Claude {q.get('window') or ''} window used; the rest is kept "
                    f"for the owner until {_iso(q['resets_at'])}")
        return None

    # ------------------------------------------------------------------ InferenceEngine
    def generate(self, messages: Sequence[Message], *, model: str, temperature: float = 0.7,
                 max_tokens: int = 1024, **kwargs: Any) -> Dict[str, Any]:
        caller: Caller = kwargs.pop("jarvis_caller", None) or VISITOR
        policy = self.policy_of(model)
        attempts: list[tuple[str, str]] = []
        for name in POLICIES[policy]:
            tier = self.tiers.get(name)
            if tier is None:
                attempts.append((name, "not set up"))
                continue
            with self._lock:
                skip = self._skip_reason(tier, caller, self.clock())
            if skip:
                attempts.append((name, skip))
                continue
            try:
                result = tier.engine.generate(messages, model=tier.model_for(policy), temperature=temperature,
                                              max_tokens=max_tokens)
            except TierQuotaExhausted as e:
                with self._lock:
                    tier.breaker.quota(self.clock(), e.resets_at, str(e))
                attempts.append((name, f"limit reached: {e}"))
                continue
            except TierRefused as e:
                attempts.append((name, str(e)))
                continue
            except TierUnavailable as e:
                with self._lock:
                    tier.breaker.failure(self.clock(), str(e))
                attempts.append((name, str(e)))
                continue
            except Exception as e:  # any engine fault (e.g. Ollama down) means "try the next tier", never a crash
                with self._lock:
                    tier.breaker.failure(self.clock(), f"{type(e).__name__}: {e}")
                attempts.append((name, f"{type(e).__name__}: {e}"))
                continue
            with self._lock:
                tier.breaker.success()
                if result.get("quota"):
                    tier.quota = result["quota"]
            result = {**result, "tier": name, "policy": policy, "attempts": attempts}
            if self.on_result:
                self.on_result(name, result)
            return result
        raise NoTierAvailable(policy, attempts)

    async def stream(self, messages: Sequence[Message], *, model: str, temperature: float = 0.7,
                     max_tokens: int = 1024, **kwargs: Any) -> AsyncIterator[str]:
        result = await asyncio.to_thread(self.generate, messages, model=model, temperature=temperature,
                                         max_tokens=max_tokens, **kwargs)
        yield result["content"]

    def list_models(self) -> List[str]:
        return [MODEL_PREFIX + p for p in POLICIES]

    def can_serve(self, model: str) -> bool:
        return model.startswith(MODEL_PREFIX)

    def health(self) -> bool:
        return any(self._healthy(t) for t in self.tiers.values())

    @staticmethod
    def _healthy(tier: Tier) -> bool:
        try:
            return bool(tier.engine.health())
        except Exception:
            return False

    # ------------------------------------------------------------------ for /v1/jarvis/status
    def status(self) -> dict:
        now = self.clock()
        out = {}
        for name in (LOCAL, CLAUDE, AGY, CLOUD):
            tier = self.tiers.get(name)
            if tier is None:
                out[name] = {"set_up": False}
                continue
            healthy = self._healthy(tier)  # may wait on the network (Ollama): never while holding the lock
            with self._lock:
                b = tier.breaker
                out[name] = {
                    "set_up": True, "healthy": healthy, "owner_only": name in OWNER_ONLY,
                    "resting_until": _iso(b.open_until) if b.resting(now) else None,
                    "last_problem": b.reason or None, "failures_in_a_row": b.failures, "quota": tier.quota,
                }
        return {"tiers": out, "policies": {p: list(order) for p, order in POLICIES.items()},
                "claude_reserve": self.claude_reserve, "public_cloud": self.public_cloud}
