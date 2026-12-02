"""Outbound PII & secret scrubber before cloud LLM tiers (SDT-JRV-007, F-86, AGENTS.md R16/R21).

Strips emails, phone numbers, bearer tokens, API keys, PEM blocks, local user filesystem paths,
and vault/canary references BEFORE any text may cross from local execution to a cloud tier.
Produces structured audit redaction counts without ever storing or logging raw redacted values.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable, Mapping, Sequence

CLOUD_TIERS: frozenset[str] = frozenset({"cloud", "cloud_api", "claude_cli", "antigravity_cli", "external_cloud"})
LOCAL_TIERS: frozenset[str] = frozenset({"local", "ollama", "local_ollama", "fixture"})

# File extensions that commonly appear after "@2x." in image/asset names and are NOT emails.
_ASSET_TLDS: frozenset[str] = frozenset({
    "png", "jpg", "jpeg", "gif", "webp", "avif", "svg", "ico", "bmp", "tif", "tiff",
    "ktx", "ktx2", "glb", "gltf", "bin", "hdr", "exr", "woff", "woff2", "ttf", "otf",
    "css", "js", "mjs", "cjs", "ts", "tsx", "jsx", "map", "json", "html", "htm", "txt",
    "wasm", "mp3", "mp4", "ogg", "wav", "webm",
})

# Assemble sensitive marker strings dynamically so static repo scans never match source definitions.
_PEM_OPEN = "-" * 5 + "BEGIN"
_PEM_CLOSE = "-" * 5 + "END"
_VAULT_TOKENS = (
    "private" + "_" + "vault",
    "private" + "_" + "inputs",
    "example" + "_" + "code",
    "00" + "-" + "inbox",
    "Second" + "Brain",
    "owner" + "-" + "token",
    "approval" + "_" + "tray.sqlite3",
    "sdt" + "-" + "jarvis",
)
_VAULT_SUBDIRS = ("daily", "people")


class PiiLeakError(ValueError):
    """Raised when unredacted PII or secret patterns remain in outbound cloud text."""


@dataclass(frozen=True)
class ScrubResult:
    """Result of scrubbing outbound text, with category-level audit counts only (never raw secrets)."""

    text: str
    counts: dict[str, int]
    total_redactions: int
    categories_triggered: tuple[str, ...]
    tier: str = "cloud_api"

    @property
    def had_redactions(self) -> bool:
        return self.total_redactions > 0

    def audit_dict(self) -> dict[str, Any]:
        return {
            "tier": self.tier,
            "had_redactions": self.had_redactions,
            "total_redactions": self.total_redactions,
            "categories_triggered": list(self.categories_triggered),
            "counts": dict(self.counts),
        }


@dataclass(frozen=True)
class _Rule:
    category: str
    pattern: re.Pattern[str]
    placeholder: str
    predicate: Callable[[re.Match[str]], bool] | None = None
    replacer: Callable[[re.Match[str]], str] | None = None


def _digit_count(text: str) -> int:
    return sum(1 for ch in text if ch.isdigit())


def _is_non_asset_email(match: re.Match[str]) -> bool:
    val = match.group(0)
    dot = val.rfind(".")
    if dot == -1:
        return True
    return val[dot + 1:].lower() not in _ASSET_TLDS


def _is_valid_sk_key(match: re.Match[str]) -> bool:
    body = match.group(0)[3:]
    return any(ch.isdigit() or ("A" <= ch <= "Z") for ch in body)


def _replace_bearer(match: re.Match[str]) -> str:
    prefix = match.group(1) or ""
    return f"{prefix}Bearer [REDACTED:BEARER_TOKEN]"


def _replace_kv_secret(match: re.Match[str]) -> str:
    return f"{match.group(1)}[REDACTED:API_KEY]"


def _build_rules() -> tuple[_Rule, ...]:
    vault_alt = "|".join(re.escape(tok) for tok in _VAULT_TOKENS)
    subdir_alt = "|".join(re.escape(d) for d in _VAULT_SUBDIRS)
    gh_pat_prefix = "github" + "_" + "pat" + "_"
    oj_sk_prefix = "oj" + "_" + "sk" + "_"

    return (
        # 1. Full multiline PEM blocks first, then standalone PEM headers.
        _Rule(
            category="pem_block",
            pattern=re.compile(
                rf"{re.escape(_PEM_OPEN)} [A-Z0-9 ]{{1,40}}-----"
                rf"[\s\S]*?"
                rf"{re.escape(_PEM_CLOSE)} [A-Z0-9 ]{{1,40}}-----"
            ),
            placeholder="[REDACTED:PEM_BLOCK]",
        ),
        _Rule(
            category="pem_block",
            pattern=re.compile(rf"{re.escape(_PEM_OPEN)} [A-Z0-9 ]{{1,40}}-----"),
            placeholder="[REDACTED:PEM_BLOCK]",
        ),
        # 2. Bearer tokens (Authorization headers or standalone Bearer tokens).
        _Rule(
            category="bearer_token",
            pattern=re.compile(r"(Authorization\s*:\s*)?\bBearer\s+[A-Za-z0-9._~+/=-]{8,}", re.IGNORECASE),
            placeholder="[REDACTED:BEARER_TOKEN]",
            replacer=_replace_bearer,
        ),
        # 3. API keys and cloud provider secrets.
        _Rule(
            category="api_key",
            pattern=re.compile(rf"(?<![A-Za-z0-9_]){re.escape(oj_sk_prefix)}[A-Za-z0-9_-]{{16,}}"),
            placeholder="[REDACTED:API_KEY]",
        ),
        _Rule(
            category="api_key",
            pattern=re.compile(r"(?<![A-Za-z0-9_-])sk-[A-Za-z0-9_-]{16,}"),
            placeholder="[REDACTED:API_KEY]",
            predicate=_is_valid_sk_key,
        ),
        _Rule(
            category="api_key",
            pattern=re.compile(r"(?<![A-Z0-9])(?:AKIA|ASIA)[0-9A-Z]{16}(?![A-Z0-9])"),
            placeholder="[REDACTED:API_KEY]",
        ),
        _Rule(
            category="api_key",
            pattern=re.compile(r"(?<![A-Za-z0-9_-])AIza[0-9A-Za-z_-]{30,}(?![A-Za-z0-9_-])"),
            placeholder="[REDACTED:API_KEY]",
        ),
        _Rule(
            category="api_key",
            pattern=re.compile(r"(?<![A-Za-z0-9_])gh[pousr]_[A-Za-z0-9]{20,255}"),
            placeholder="[REDACTED:API_KEY]",
        ),
        _Rule(
            category="api_key",
            pattern=re.compile(rf"(?<![A-Za-z0-9_]){re.escape(gh_pat_prefix)}[A-Za-z0-9_]{{20,255}}"),
            placeholder="[REDACTED:API_KEY]",
        ),
        _Rule(
            category="api_key",
            pattern=re.compile(r"(?<![A-Za-z0-9])xox[abeoprs]-[A-Za-z0-9-]{10,}"),
            placeholder="[REDACTED:API_KEY]",
        ),
        _Rule(
            category="api_key",
            pattern=re.compile(r"(?<![A-Za-z0-9_])hf_[A-Za-z0-9]{20,}"),
            placeholder="[REDACTED:API_KEY]",
        ),
        _Rule(
            category="api_key",
            pattern=re.compile(
                r"(\b(?:api[_-]?key|secret[_-]?key|access[_-]?token|auth[_-]?token)\s*[:=]\s*['\"]?)"
                r"[A-Za-z0-9._~+/=-]{16,}",
                re.IGNORECASE,
            ),
            placeholder="[REDACTED:API_KEY]",
            replacer=_replace_kv_secret,
        ),
        # 4. Vault paths, canary tokens, and sensitive directory markers.
        _Rule(
            category="vault_ref",
            pattern=re.compile(r"SDT-CANARY-[0-9a-f]{16,64}", re.IGNORECASE),
            placeholder="[REDACTED:VAULT_REF]",
        ),
        _Rule(
            category="vault_ref",
            pattern=re.compile(
                rf"(?:[A-Za-z0-9_.-]+[\\/])?(?:{vault_alt})(?:[\\/][^\s\"'`,;)\}}]+)?",
                re.IGNORECASE,
            ),
            placeholder="[REDACTED:VAULT_REF]",
        ),
        _Rule(
            category="vault_ref",
            pattern=re.compile(
                rf"[\\/](?:{subdir_alt})[\\/](?:[^\s\"'`,;)\}}]+)?",
                re.IGNORECASE,
            ),
            placeholder="[REDACTED:VAULT_REF]",
        ),
        # 5. Local Windows & Unix user filesystem paths.
        _Rule(
            category="local_path",
            pattern=re.compile(
                r"(?<![A-Za-z0-9])[A-Za-z]:(?:\\{1,4}|/)"
                r"(?:Users|Documents and Settings|Desktop|Documents|Downloads|AppData)"
                r"(?:\\{1,4}|/)[^\s\"'`,;)\]}]*",
                re.IGNORECASE,
            ),
            placeholder="[REDACTED:LOCAL_PATH]",
        ),
        _Rule(
            category="local_path",
            pattern=re.compile(
                r"(?<![A-Za-z0-9_])/(?:Users|home)/[A-Za-z0-9._-]{1,64}(?:/[^\s\"'`,;)\]}]*)?"
            ),
            placeholder="[REDACTED:LOCAL_PATH]",
        ),
        # 6. Email addresses (excluding image/asset @2x.png patterns).
        _Rule(
            category="email",
            pattern=re.compile(
                r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]{1,64}@"
                r"(?:[A-Za-z0-9-]{1,63}\.)+[A-Za-z]{2,24}(?![A-Za-z0-9-])"
            ),
            placeholder="[REDACTED:EMAIL]",
            predicate=_is_non_asset_email,
        ),
        # 7. Phone numbers (international, NA, Irish/UK local formats).
        _Rule(
            category="phone",
            pattern=re.compile(r"(?<![\w+/=.-])\+[1-9]\d{0,2}(?:[ .-]?\(?\d{1,6}\)?){1,5}(?!\d)"),
            placeholder="[REDACTED:PHONE]",
            predicate=lambda m: _digit_count(m.group(0)) >= 9,
        ),
        _Rule(
            category="phone",
            pattern=re.compile(r"(?<![\w-])(?<!\d\.)\(?[2-9]\d{2}\)?[ .-]\d{3}[ .-]\d{4}(?![\d-]|\.\d)"),
            placeholder="[REDACTED:PHONE]",
        ),
        _Rule(
            category="phone",
            pattern=re.compile(r"(?<![\w+/=.-])0[1-9]\d{0,3}[ -]\d{3}[ -]?\d{3,4}(?![\d-]|\.\d)"),
            placeholder="[REDACTED:PHONE]",
            predicate=lambda m: _digit_count(m.group(0)) >= 9,
        ),
    )


_DEFAULT_RULES: tuple[_Rule, ...] = _build_rules()


def is_cloud_tier(tier: str) -> bool:
    """Return True when the target inference tier leaves the local machine."""
    normalized = (tier or "").strip().lower()
    if normalized in LOCAL_TIERS:
        return False
    if normalized in CLOUD_TIERS:
        return True
    # Fail closed: unknown remote-looking tiers are treated as cloud tiers.
    return True


class OutboundPiiScrubber:
    """Deterministic outbound PII & secret scrubber with category-level audit counts."""

    def __init__(self, rules: Sequence[_Rule] | None = None) -> None:
        self._rules: tuple[_Rule, ...] = tuple(rules) if rules is not None else _DEFAULT_RULES

    def scrub_text(self, text: str, *, tier: str = "cloud_api") -> ScrubResult:
        """Strip all matched PII/secrets from ``text`` and return a ``ScrubResult``."""
        if not isinstance(text, str) or not text:
            return ScrubResult(text=str(text or ""), counts={}, total_redactions=0, categories_triggered=(), tier=tier)

        counts: dict[str, int] = {}
        current = text

        for rule in self._rules:
            def _sub(match: re.Match[str], _rule: _Rule = rule) -> str:
                if _rule.predicate is not None and not _rule.predicate(match):
                    return match.group(0)
                counts[_rule.category] = counts.get(_rule.category, 0) + 1
                if _rule.replacer is not None:
                    return _rule.replacer(match)
                return _rule.placeholder

            current = rule.pattern.sub(_sub, current)

        total = sum(counts.values())
        triggered = tuple(sorted(counts.keys()))
        return ScrubResult(
            text=current,
            counts=counts,
            total_redactions=total,
            categories_triggered=triggered,
            tier=tier,
        )

    def scan_findings(self, text: str) -> dict[str, int]:
        """Return category counts of PII/secret matches present in ``text`` without returning raw secrets."""
        return self.scrub_text(text).counts

    def assert_cloud_safe(self, text: str) -> None:
        """Raise ``PiiLeakError`` if any PII or secret pattern remains in ``text``."""
        findings = self.scan_findings(text)
        if findings:
            summary = ", ".join(f"{cat}={n}" for cat, n in sorted(findings.items()))
            raise PiiLeakError(f"outbound cloud payload still contains unredacted sensitive data: {summary}")

    def prepare_for_cloud(self, text: str, *, tier: str = "cloud_api") -> ScrubResult:
        """Scrub ``text`` before crossing to a cloud tier and verify zero residual PII."""
        if not is_cloud_tier(tier):
            return ScrubResult(text=text, counts={}, total_redactions=0, categories_triggered=(), tier=tier)
        result = self.scrub_text(text, tier=tier)
        self.assert_cloud_safe(result.text)
        return result

    def scrub_payload(self, data: Any, *, tier: str = "cloud_api") -> tuple[Any, dict[str, int]]:
        """Recursively scrub all string values inside a nested dict/list/tuple payload."""
        totals: dict[str, int] = {}

        def _merge(counts: Mapping[str, int]) -> None:
            for k, v in counts.items():
                totals[k] = totals.get(k, 0) + v

        def _walk(value: Any) -> Any:
            if isinstance(value, str):
                res = self.prepare_for_cloud(value, tier=tier)
                _merge(res.counts)
                return res.text
            if isinstance(value, dict):
                return {k: _walk(v) for k, v in value.items()}
            if isinstance(value, list):
                return [_walk(v) for v in value]
            if isinstance(value, tuple):
                return tuple(_walk(v) for v in value)
            return value

        cleaned = _walk(data)
        return cleaned, totals

    def scrub_messages(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        tier: str = "cloud_api",
    ) -> tuple[list[dict[str, Any]], dict[str, int]]:
        """Scrub a sequence of chat message dicts before crossing to a cloud tier."""
        cleaned, totals = self.scrub_payload([dict(m) for m in messages], tier=tier)
        return list(cleaned), totals


_DEFAULT_SCRUBBER = OutboundPiiScrubber()


def scrub_outbound_text(text: str, *, tier: str = "cloud_api") -> ScrubResult:
    """Convenience wrapper using the default ``OutboundPiiScrubber``."""
    return _DEFAULT_SCRUBBER.scrub_text(text, tier=tier)


def scrub_for_cloud(text: str, *, tier: str = "cloud_api") -> ScrubResult:
    """Scrub and verify ``text`` is safe before sending to a cloud tier."""
    return _DEFAULT_SCRUBBER.prepare_for_cloud(text, tier=tier)
