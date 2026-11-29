"""Tier 4: paid cloud APIs, only inside the owner's daily cap (SDT-JRV-001, ADR-006, R18).

The call is priced **before** it is sent, from the prompt size plus ``max_tokens`` as the most the answer can be. The
estimate is booked in the ledger first; a call that would pass the cap is never sent. A model OpenJarvis cannot price
is refused (its ``estimate_cost`` returns 0 for unknown models, which would look free), unless the owner states a
price with ``JARVIS_CLOUD_PRICE_PER_MTOK``.
"""
from __future__ import annotations

import asyncio
from typing import Any, AsyncIterator, Callable, Dict, List, Sequence

from openjarvis.core.types import Message
from openjarvis.engine._stubs import InferenceEngine

from ..core.budget import BudgetExceeded, DailyLedger
from ..core.settings import Settings
from .errors import TierRefused, TierUnavailable

CHARS_PER_TOKEN = 3  # conservative: real text averages about 4, so the estimate errs high


def price_for(model: str, override: tuple[float, float] | None) -> tuple[float, float] | None:
    if override:
        return override
    from openjarvis.engine.cloud import PRICING
    if model in PRICING:
        return PRICING[model]
    return next((v for k, v in PRICING.items() if model.startswith(k)), None)


def cost(price: tuple[float, float], prompt_tokens: int, completion_tokens: int) -> float:
    return (prompt_tokens * price[0] + completion_tokens * price[1]) / 1_000_000


class BudgetedCloudEngine(InferenceEngine):
    engine_id = "sdt_cloud_budgeted"
    is_cloud = True

    def __init__(self, settings: Settings, ledger: DailyLedger,
                 inner_factory: Callable[[], InferenceEngine] | None = None) -> None:
        self.settings = settings
        self.ledger = ledger
        self._inner_factory = inner_factory
        self._inner: InferenceEngine | None = None

    def _engine(self) -> InferenceEngine:
        if self._inner is None:
            if self._inner_factory is not None:
                self._inner = self._inner_factory()
            else:
                try:
                    from openjarvis.engine.cloud import CloudEngine
                    self._inner = CloudEngine()
                except Exception as e:  # missing SDK extra or broken install
                    raise TierUnavailable(f"cloud engine could not start: {type(e).__name__}: {e}") from None
        return self._inner

    def health(self) -> bool:
        return bool(self.settings.cloud_model) and self.ledger.cap_usd > 0

    def list_models(self) -> List[str]:
        return [self.settings.cloud_model] if self.settings.cloud_model else []

    def generate(self, messages: Sequence[Message], *, model: str = "", temperature: float = 0.7,
                 max_tokens: int = 1024, **kwargs: Any) -> Dict[str, Any]:
        model = self.settings.cloud_model
        if not model:
            raise TierRefused("Tier 4 is off: no cloud model chosen (owner setting JARVIS_CLOUD_MODEL)")
        if self.ledger.cap_usd <= 0:
            raise TierRefused("Tier 4 is off: the daily cap is 0 (owner setting JARVIS_DAILY_CAP_USD)")
        price = price_for(model, self.settings.cloud_price)
        if price is None:
            raise TierRefused(f"no known price for {model}; set JARVIS_CLOUD_PRICE_PER_MTOK to use it under the cap")
        prompt_tokens = sum(len(m.content or "") for m in messages) // CHARS_PER_TOKEN + 16 * len(messages)
        estimate = cost(price, prompt_tokens, max_tokens)
        try:
            booking = self.ledger.reserve("cloud", estimate)
        except BudgetExceeded as e:
            raise TierRefused(str(e)) from None
        try:
            result = self._engine().generate(messages, model=model, temperature=temperature, max_tokens=max_tokens)
        except Exception:
            self.ledger.release(booking)
            raise
        usage = result.get("usage") or {}
        actual = cost(price, int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0))
        if not usage:
            actual = estimate  # no usage reported: keep the estimate booked rather than call it free
        self.ledger.settle(booking, actual, int(usage.get("total_tokens") or 0))
        return {**result, "cost_usd": actual, "estimate_usd": estimate}

    async def stream(self, messages: Sequence[Message], *, model: str = "", temperature: float = 0.7,
                     max_tokens: int = 1024, **kwargs: Any) -> AsyncIterator[str]:
        result = await asyncio.to_thread(self.generate, messages, model=model, temperature=temperature,
                                         max_tokens=max_tokens)
        yield result["content"]
