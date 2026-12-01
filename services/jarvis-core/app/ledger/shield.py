"""Pre-Mortem Mistake Shield — pure domain risk & repeat-mistake matcher (SDT-SIM-001, AGENTS.md R13).

Scores a proposed decision/plan against the owner's historical Decision & Mistake Ledger using:
1. Multi-field weighted BM25 + Porter-style stem & bigram overlap (prioritizing ``mistake_root_cause``,
   ``assumptions_made``, and ``rule_for_next_time``).
2. Explicit and implicit tag affinity plus relevance-gated domain affinity.
3. Root-cause & assumption anti-pattern matching across common cognitive and engineering trap archetypes.

Every surfaced warning cites the historical ``decision_id`` and turns ``rule_for_next_time`` into a
concrete mandatory mitigation check before committing.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Any, Literal, Sequence

from pydantic import BaseModel, ConfigDict, Field

from .store import DecisionLedgerStore, VALID_DOMAINS, unpack_strings

_TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)*")

_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "but", "by", "can", "could", "did", "do",
    "does", "doing", "done", "each", "even", "for", "from", "get", "getting", "got", "had", "has", "have",
    "having", "he", "her", "here", "him", "his", "how", "i", "if", "in", "into", "is", "it", "its", "just",
    "keep", "let", "like", "made", "make", "making", "may", "me", "might", "more", "most", "much", "must",
    "my", "need", "new", "next", "not", "now", "of", "off", "on", "once", "one", "only", "or", "other",
    "our", "out", "over", "own", "plan", "planning", "project", "put", "really", "right", "same", "say",
    "see", "she", "should", "so", "some", "start", "starting", "still", "such", "take", "than", "that",
    "the", "their", "them", "then", "there", "these", "they", "thing", "things", "think", "this", "those",
    "through", "to", "too", "try", "trying", "under", "up", "us", "use", "used", "using", "very", "want",
    "was", "way", "we", "week", "well", "were", "what", "when", "where", "which", "while", "who", "why",
    "will", "with", "would", "year", "yet", "you", "your",
})

# Irregular or high-signal engineering/behavioral root normalizations applied before suffix stripping.
_IRREGULAR_STEMS: dict[str, str] = {
    "rewrote": "rewrit",
    "rewritten": "rewrit",
    "rewriting": "rewrit",
    "rewrite": "rewrit",
    "built": "build",
    "building": "build",
    "overscoped": "overscop",
    "overscoping": "overscop",
    "overscope": "overscop",
    "underestimated": "underestim",
    "underestimating": "underestim",
    "underestimate": "underestim",
    "overcommitted": "overcommit",
    "overcommitting": "overcommit",
    "overcommit": "overcommit",
    "untested": "untest",
    "sleepless": "sleep",
    "slept": "sleep",
    "exhausted": "fatigu",
    "exhaustion": "fatigu",
    "tired": "fatigu",
    "allnighter": "nighter",
    "burnout": "burnout",
    "burned": "burnout",
    "burnt": "burnout",
    "migrated": "migrat",
    "migrating": "migrat",
    "migration": "migrat",
    "migrations": "migrat",
    "deployed": "deploy",
    "deploying": "deploy",
    "deployment": "deploy",
    "deployments": "deploy",
    "finetune": "finetun",
    "finetuning": "finetun",
    "finetuned": "finetun",
    "hardcoded": "hardcod",
    "hardcoding": "hardcod",
    "unverified": "unverifi",
    "redaction": "redact",
    "redacted": "redact",
}

_SUFFIX_RULES: tuple[tuple[str, str, int], ...] = (
    ("ational", "at", 3),
    ("fulness", "", 3),
    ("iveness", "", 3),
    ("ization", "iz", 3),
    ("isation", "is", 3),
    ("ational", "at", 3),
    ("ement", "", 4),
    ("ments", "", 4),
    ("ment", "", 4),
    ("ations", "at", 3),
    ("ation", "at", 3),
    ("tions", "t", 3),
    ("tion", "t", 3),
    ("sions", "s", 3),
    ("sion", "s", 3),
    ("ities", "it", 3),
    ("ness", "", 3),
    ("able", "", 3),
    ("ible", "", 3),
    ("ally", "", 3),
    ("ings", "", 3),
    ("ing", "", 3),
    ("ied", "i", 3),
    ("ies", "i", 3),
    ("ers", "", 3),
    ("ors", "", 3),
    ("ed", "", 3),
    ("es", "", 3),
    ("ly", "", 3),
    ("er", "", 3),
    ("or", "", 3),
    ("al", "", 4),
    ("s", "", 3),
)


@dataclass(frozen=True)
class AntiPattern:
    """A recurring failure archetype detected when both proposal and historical entry share its cues."""

    name: str
    label: str
    cues: frozenset[str]          # stemmed single-token cues
    phrases: tuple[str, ...]      # normalized substring phrases


def stem(word: str) -> str:
    """Deterministic lightweight Porter-style English stemmer (pure Python, zero dependencies)."""
    w = word.lower().strip()
    if len(w) <= 2:
        return w
    if w in _IRREGULAR_STEMS:
        return _IRREGULAR_STEMS[w]
    for suffix, replacement, min_stem in _SUFFIX_RULES:
        if w.endswith(suffix):
            base = w[: -len(suffix)]
            if len(base) >= min_stem:
                # Preserve double-consonant endings cleanly (e.g., skipping -> skip, shipped -> ship).
                if suffix in ("ing", "ings", "ed", "er", "ers") and len(base) >= 3 and base[-1] == base[-2] and base[-1] not in "lsz":
                    base = base[:-1]
                stemmed = base + replacement
                return _IRREGULAR_STEMS.get(stemmed, stemmed)
    return w


def tokenize(text: str) -> list[str]:
    """Extract normalized tokens, splitting hyphen/underscore compounds while preserving joined forms."""
    if not text:
        return []
    tokens: list[str] = []
    for raw in _TOKEN_RE.findall(text.lower()):
        if "-" in raw or "_" in raw:
            parts = [p for p in re.split(r"[-_]+", raw) if p]
            joined = "".join(parts)
            if len(joined) >= 3 and joined not in _STOPWORDS:
                tokens.append(joined)
            for part in parts:
                if (len(part) > 1 or part.isdigit()) and part not in _STOPWORDS:
                    tokens.append(part)
        else:
            if (len(raw) > 1 or raw.isdigit()) and raw not in _STOPWORDS:
                tokens.append(raw)
    return tokens


def stems_of(text: str) -> list[str]:
    return [stem(tok) for tok in tokenize(text)]


def bigrams_of(stems: Sequence[str]) -> set[str]:
    return {f"{stems[i]} {stems[i + 1]}" for i in range(len(stems) - 1)}


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", (text or "").lower())).strip()


def _build_antipatterns() -> tuple[AntiPattern, ...]:
    raw_specs: tuple[tuple[str, str, tuple[str, ...], tuple[str, ...]], ...] = (
        (
            "scope_overload",
            "Over-scoping / parallel work sprawl",
            ("parallel", "simultaneous", "multitask", "overscop", "sprawl", "creep", "overcommit", "juggle", "wip", "bandwidth"),
            ("at the same time", "in parallel", "two apps", "three apps", "multiple apps", "multiple projects",
             "scope creep", "add extra features", "before shipping", "before mvp", "split focus", "too many"),
        ),
        (
            "skip_validation",
            "Skipping tests, evals, or verification gates",
            ("skip", "bypass", "untest", "eval", "benchmark", "verification", "smoke", "regression", "ci", "lint"),
            ("skip test", "skip tests", "skip the test", "without tests", "without testing", "without eval",
             "skip eval", "skip verification", "push directly", "merge without", "ship now test later",
             "bypass ci", "no tests"),
        ),
        (
            "deadline_crunch",
            "Fatigue, late-night rush, or Friday release crunch",
            ("friday", "midnight", "allnighter", "nighter", "sleep", "fatigu", "burnout", "rush", "crunch", "weekend"),
            ("friday evening", "friday night", "friday afternoon", "friday deploy", "late night", "all nighter",
             "pull an all nighter", "skip sleep", "no sleep", "before demo", "on 4 hours", "before release"),
        ),
        (
            "underestimate_glue",
            "Underestimating integration, migration, or deployment glue",
            ("underestim", "glue", "integrat", "wire", "wiring", "auth", "oauth", "webhook", "migrat", "schema", "deploy"),
            ("just a quick", "quick wrapper", "just wire", "simple integration", "easy migration", "only take an hour",
             "only take a day", "integration glue", "auth wiring", "deployment glue", "half a day"),
        ),
        (
            "big_bang_rewrite",
            "Big-bang rewrite instead of incremental cutover",
            ("rewrit", "scratch", "bigbang", "replace", "rip", "strangler", "canary", "monolith", "overhaul"),
            ("from scratch", "big bang", "rewrite everything", "full rewrite", "complete rewrite", "rip out",
             "replace everything", "all at once", "throw away"),
        ),
        (
            "premature_optimization",
            "Premature optimization or fine-tuning before baseline",
            ("finetun", "premature", "optimiz", "microservic", "kubernetes", "sharding", "distribut", "custom", "lora"),
            ("fine tune", "fine tuning", "before baseline", "before eval", "custom engine", "split into microservices",
             "premature optimization", "without benchmark", "before profiling", "before measuring"),
        ),
        (
            "vendor_quota_lockin",
            "Unverified third-party dependency, quota, or licence trap",
            ("vendor", "quota", "ratelimit", "billing", "licence", "license", "agpl", "proprietary", "lockin", "fallback", "cap"),
            ("rate limit", "rate limits", "free tier", "no fallback", "single provider", "paid api", "without cap",
             "spend cap", "hard cap", "third party", "licence check", "license check", "agpl"),
        ),
        (
            "communication_drift",
            "Unaligned assumptions or dropped stakeholder follow-up",
            ("stakeholder", "alignment", "misalign", "silent", "followup", "confirm", "verbal", "assumption", "expectation", "handoff"),
            ("assume they", "assumed they", "without confirming", "without asking", "did not confirm", "didn t confirm",
             "verbal agreement", "follow up", "stakeholder alignment", "written spec", "confirm requirements"),
        ),
        (
            "privacy_security_shortcut",
            "Privacy, secret-handling, or auth shortcut",
            ("secret", "hardcod", "token", "leak", "redact", "public", "credential", "apikey", "passkey", "env"),
            ("hardcode key", "hardcoded key", "hardcode token", "commit env", "public bundle", "public build",
             "skip auth", "disable auth", "private notes", "personal notes", "redact", "api key"),
        ),
        (
            "unmeasured_sunk_cost",
            "Unmeasured bet without timebox or kill criteria",
            ("timebox", "kill", "criteria", "sunk", "metric", "northstar", "drift", "shiny", "rabbit", "pivot"),
            ("kill criteria", "no timebox", "without timebox", "sunk cost", "keep pushing", "already spent",
             "shiny tool", "rabbit hole", "no metrics", "without metrics"),
        ),
    )
    return tuple(
        AntiPattern(
            name=name,
            label=label,
            cues=frozenset(stem(c) for c in cues),
            phrases=phrases,
        )
        for name, label, cues, phrases in raw_specs
    )


ANTI_PATTERNS: tuple[AntiPattern, ...] = _build_antipatterns()


def detect_antipatterns(text: str, extra_tags: Sequence[str] = ()) -> set[str]:
    """Return the set of anti-pattern names exhibited by ``text`` + ``extra_tags``."""
    norm = _normalize_text(text)
    token_stems = set(stems_of(text))
    for tag in extra_tags:
        token_stems.update(stems_of(tag))
    matched: set[str] = set()
    for pat in ANTI_PATTERNS:
        phrase_hit = any(p in norm for p in pat.phrases)
        cue_hits = len(token_stems & pat.cues)
        if phrase_hit or cue_hits >= 2:
            matched.add(pat.name)
    return matched


class MandatoryMitigation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision_id: str
    rule_for_next_time: str
    check: str


class PreMortemWarning(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision_id: str
    date: str
    domain: str
    title: str
    score: float = Field(ge=0.0, le=1.0)
    severity: Literal["high", "medium", "low"]
    mistake_root_cause: str | None = None
    rule_for_next_time: str | None = None
    mandatory_check: str
    matched_terms: list[str] = Field(default_factory=list)
    matched_tags: list[str] = Field(default_factory=list)
    matched_patterns: list[str] = Field(default_factory=list)
    matched_assumptions: list[str] = Field(default_factory=list)
    explanation: str


class PreMortemReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proposal: str
    domain: str | None = None
    tags: list[str] = Field(default_factory=list)
    checked_entries: int
    risk_level: Literal["high", "medium", "low", "clear"]
    warnings: list[PreMortemWarning] = Field(default_factory=list)
    mandatory_mitigations: list[MandatoryMitigation] = Field(default_factory=list)


@dataclass(frozen=True)
class _IndexedEntry:
    entry: Any
    tags: frozenset[str]
    tag_stems: frozenset[str]
    field_stems: dict[str, list[str]]
    all_stems: frozenset[str]
    all_bigrams: frozenset[str]
    patterns: frozenset[str]
    assumptions: tuple[tuple[str, frozenset[str]], ...]
    has_lesson: bool


_FIELD_WEIGHTS: dict[str, float] = {
    "root_cause": 1.65,
    "assumptions": 1.45,
    "rule": 1.35,
    "decision": 1.25,
    "context": 0.75,
}


def _index_entry(entry: Any) -> _IndexedEntry:
    options = unpack_strings(entry.options_considered)
    assumptions = unpack_strings(entry.assumptions_made)
    tags_raw = unpack_strings(entry.tags)
    norm_tags = frozenset(t.strip().lower() for t in tags_raw if t.strip())
    tag_stems = frozenset(s for t in norm_tags for s in stems_of(t))

    field_texts = {
        "root_cause": entry.mistake_root_cause or "",
        "assumptions": " ".join(assumptions),
        "rule": entry.rule_for_next_time or "",
        "decision": f"{entry.title} {entry.what_i_chose}",
        "context": " ".join(options) + " " + (entry.actual_outcome or ""),
    }
    field_stems = {name: stems_of(txt) for name, txt in field_texts.items()}
    combined_stems: list[str] = []
    for name in ("decision", "assumptions", "root_cause", "rule", "context"):
        combined_stems.extend(field_stems[name])

    pattern_text = " ".join(
        part for part in (
            entry.title,
            entry.what_i_chose,
            " ".join(assumptions),
            entry.mistake_root_cause or "",
            entry.rule_for_next_time or "",
        )
        if part
    )
    patterns = frozenset(detect_antipatterns(pattern_text, extra_tags=tuple(norm_tags)))
    assumption_index = tuple((a, frozenset(stems_of(a))) for a in assumptions if a.strip())
    has_lesson = bool((entry.mistake_root_cause or "").strip() or (entry.rule_for_next_time or "").strip())

    return _IndexedEntry(
        entry=entry,
        tags=norm_tags,
        tag_stems=tag_stems,
        field_stems=field_stems,
        all_stems=frozenset(combined_stems) | tag_stems,
        all_bigrams=frozenset().union(*(bigrams_of(s) for s in field_stems.values())),
        patterns=patterns,
        assumptions=assumption_index,
        has_lesson=has_lesson,
    )


def _severity_for(score: float) -> Literal["high", "medium", "low"]:
    if score >= 0.58:
        return "high"
    if score >= 0.34:
        return "medium"
    return "low"


def _build_mandatory_check(decision_id: str, rule_for_next_time: str | None, title: str) -> str:
    rule = (rule_for_next_time or "").strip()
    if rule:
        return f"Enforce [{decision_id}]: {rule}"
    return f"Review historical decision [{decision_id}] ({title}) before proceeding."


def _build_explanation(
    entry: Any,
    matched_terms: Sequence[str],
    matched_tags: Sequence[str],
    matched_patterns: Sequence[str],
    matched_assumptions: Sequence[str],
) -> str:
    reasons: list[str] = []
    if matched_patterns:
        labels = {p.name: p.label for p in ANTI_PATTERNS}
        pretty = ", ".join(labels.get(p, p) for p in matched_patterns)
        reasons.append(f"matches repeat-mistake pattern ({pretty})")
    if matched_assumptions:
        reasons.append(f"repeats assumption: \"{matched_assumptions[0]}\"")
    if matched_tags:
        reasons.append(f"shared tags: {', '.join(matched_tags)}")
    if matched_terms:
        reasons.append(f"lexical overlap: {', '.join(matched_terms[:6])}")
    basis = "; ".join(reasons) if reasons else "analogous past decision"
    root = (entry.mistake_root_cause or "").strip()
    tail = f" Prior root cause: {root}" if root else ""
    return f"[{entry.decision_id}] '{entry.title}' ({entry.domain}, {entry.date}) — {basis}.{tail}"


def check_premortem(
    proposal: str,
    domain: str | None = None,
    tags: Sequence[str] = (),
    k: int = 5,
    *,
    entries: Sequence[Any] | None = None,
    store: DecisionLedgerStore | None = None,
    min_score: float = 0.16,
) -> PreMortemReport:
    """Evaluate a proposed decision against historical ledger entries and return cited warnings.

    Provide either ``entries`` (pure in-memory sequence of ``Entry`` objects) or ``store``
    (``DecisionLedgerStore``). Raises ``ValueError`` if neither is provided or if ``domain`` is invalid.
    """
    if domain is not None and domain not in VALID_DOMAINS:
        raise ValueError(f"unknown domain {domain!r}; expected one of {', '.join(VALID_DOMAINS)}")
    if entries is None:
        if store is None:
            raise ValueError("check_premortem requires either entries=... or store=...")
        entries = store.list_entries(limit=100_000)

    norm_proposal_tags = [t.strip().lower() for t in tags if t and t.strip()]
    proposal_tag_set = frozenset(norm_proposal_tags)
    proposal_tag_stems = frozenset(s for t in proposal_tag_set for s in stems_of(t))
    proposal_tokens = tokenize(proposal)
    proposal_stems_list = [stem(tok) for tok in proposal_tokens]
    proposal_stems = frozenset(proposal_stems_list) | proposal_tag_stems
    proposal_bigrams = bigrams_of(proposal_stems_list)
    proposal_patterns = detect_antipatterns(proposal, extra_tags=norm_proposal_tags)

    if not entries or (not proposal_stems and not proposal_tag_set and not proposal_patterns):
        return PreMortemReport(
            proposal=proposal,
            domain=domain,
            tags=norm_proposal_tags,
            checked_entries=len(entries),
            risk_level="clear",
            warnings=[],
            mandatory_mitigations=[],
        )

    indexed = [_index_entry(e) for e in entries]
    n_docs = len(indexed)

    # Document frequency across all indexed entries for smooth BM25 IDF.
    df: Counter[str] = Counter()
    for item in indexed:
        for s in item.all_stems:
            df[s] += 1

    def idf(term: str) -> float:
        return math.log(1.0 + (n_docs - df.get(term, 0) + 0.5) / (df.get(term, 0) + 0.5))

    # Average field lengths for BM25 normalization.
    avg_len: dict[str, float] = {}
    for fname in _FIELD_WEIGHTS:
        total_len = sum(len(item.field_stems[fname]) for item in indexed)
        avg_len[fname] = max(1.0, total_len / max(1, n_docs))

    k1 = 1.4
    b = 0.65
    query_terms = sorted(proposal_stems)
    query_idf_total = sum(idf(t) for t in query_terms) or 1.0

    scored: list[tuple[float, PreMortemWarning]] = []
    for item in indexed:
        entry = item.entry

        # 1. Weighted multi-field BM25 score.
        bm25_raw = 0.0
        matched_stem_weights: dict[str, float] = {}
        for fname, fweight in _FIELD_WEIGHTS.items():
            fstems = item.field_stems[fname]
            if not fstems:
                continue
            tf_map = Counter(fstems)
            dl = len(fstems)
            adl = avg_len[fname]
            for term in query_terms:
                tf = tf_map.get(term, 0)
                if tf == 0:
                    continue
                term_idf = idf(term)
                contrib = fweight * term_idf * ((tf * (k1 + 1.0)) / (tf + k1 * (1.0 - b + b * (dl / adl))))
                bm25_raw += contrib
                matched_stem_weights[term] = matched_stem_weights.get(term, 0.0) + contrib

        # Normalize BM25 smoothly into [0, 1].
        bm25_norm = bm25_raw / (bm25_raw + 5.5) if bm25_raw > 0 else 0.0

        # Weighted stem recall against proposal stems + bigram match bonus.
        overlap_stems = proposal_stems & item.all_stems
        weighted_recall = (sum(idf(t) for t in overlap_stems) / query_idf_total) if overlap_stems else 0.0
        bigram_hits = proposal_bigrams & item.all_bigrams
        bigram_bonus = min(0.18, 0.09 * len(bigram_hits))

        lexical_score = min(1.0, 0.62 * bm25_norm + 0.38 * weighted_recall + bigram_bonus)

        # 2. Tag affinity (explicit tag intersection + entry tag appearing in proposal text).
        exact_tags = sorted(proposal_tag_set & item.tags)
        implicit_tags = sorted(
            t for t in item.tags
            if t not in exact_tags and any(ts in proposal_stems for ts in stems_of(t))
        )
        matched_tags = exact_tags + implicit_tags
        tag_score = min(1.0, 0.55 * len(exact_tags) + 0.30 * len(implicit_tags))

        # 3. Root-cause / assumption anti-pattern matching & direct assumption echo.
        shared_patterns = sorted(proposal_patterns & item.patterns)
        pattern_score = min(1.0, 0.72 * len(shared_patterns)) if shared_patterns else 0.0

        matched_assumptions: list[str] = []
        assumption_best = 0.0
        for assumption_text, a_stems in item.assumptions:
            if not a_stems:
                continue
            shared_a = proposal_stems & a_stems
            if not shared_a:
                continue
            ratio = len(shared_a) / max(1, min(len(a_stems), 6))
            if len(shared_a) >= 2 or ratio >= 0.45:
                matched_assumptions.append(assumption_text)
                assumption_best = max(assumption_best, min(1.0, ratio))
        assumption_score = min(1.0, assumption_best)

        # 4. Combine evidence channels before domain gating.
        content_signal = (
            0.48 * lexical_score
            + 0.22 * pattern_score
            + 0.16 * tag_score
            + 0.14 * assumption_score
        )

        # Strong single-channel boosters (e.g., exact repeat anti-pattern + shared domain, or exact assumption echo).
        if shared_patterns and (lexical_score >= 0.18 or tag_score > 0 or assumption_score > 0):
            content_signal = min(1.0, content_signal + 0.16)
        elif shared_patterns and domain is not None and entry.domain == domain:
            content_signal = min(1.0, content_signal + 0.18)

        # Relevance-gated domain affinity: matching domain boosts relevant hits, never unrelated ones.
        domain_bonus = 0.0
        if domain is not None and entry.domain == domain and content_signal >= 0.08:
            domain_bonus = 0.14

        # Entries with an explicit mistake_root_cause or rule_for_next_time carry higher shield priority.
        lesson_factor = 1.0 if item.has_lesson else 0.72
        final_score = min(1.0, (content_signal + domain_bonus) * lesson_factor)

        if final_score < min_score:
            continue

        # Order matched terms by highest BM25 weight for clear citations.
        ordered_terms = [
            t for t, _ in sorted(matched_stem_weights.items(), key=lambda kv: (-kv[1], kv[0]))
        ]
        # Add any stem matched only via tags so the citation is complete.
        for t in sorted(overlap_stems):
            if t not in matched_stem_weights:
                ordered_terms.append(t)

        mandatory_check = _build_mandatory_check(entry.decision_id, entry.rule_for_next_time, entry.title)
        warning = PreMortemWarning(
            decision_id=entry.decision_id,
            date=entry.date,
            domain=entry.domain,
            title=entry.title,
            score=round(final_score, 4),
            severity=_severity_for(final_score),
            mistake_root_cause=entry.mistake_root_cause,
            rule_for_next_time=entry.rule_for_next_time,
            mandatory_check=mandatory_check,
            matched_terms=ordered_terms[:10],
            matched_tags=matched_tags,
            matched_patterns=shared_patterns,
            matched_assumptions=matched_assumptions,
            explanation=_build_explanation(entry, ordered_terms, matched_tags, shared_patterns, matched_assumptions),
        )
        scored.append((final_score, warning))

    scored.sort(key=lambda pair: (-pair[0], -int(pair[1].date.replace("-", "")), pair[1].decision_id))
    top_warnings = [w for _, w in scored[: max(0, int(k))]]

    mandatory_mitigations = [
        MandatoryMitigation(
            decision_id=w.decision_id,
            rule_for_next_time=w.rule_for_next_time,
            check=w.mandatory_check,
        )
        for w in top_warnings
        if (w.rule_for_next_time or "").strip()
    ]

    if not top_warnings:
        risk_level: Literal["high", "medium", "low", "clear"] = "clear"
    else:
        risk_level = top_warnings[0].severity

    return PreMortemReport(
        proposal=proposal,
        domain=domain,
        tags=norm_proposal_tags,
        checked_entries=len(entries),
        risk_level=risk_level,
        warnings=top_warnings,
        mandatory_mitigations=mandatory_mitigations,
    )


class MistakeShield:
    """Thin stateful wrapper binding ``check_premortem`` to a ``DecisionLedgerStore`` or entry sequence."""

    def __init__(self, source: DecisionLedgerStore | Sequence[Any]) -> None:
        self._store = source if isinstance(source, DecisionLedgerStore) else None
        self._entries = None if self._store is not None else list(source)

    def check_premortem(
        self,
        proposal: str,
        domain: str | None = None,
        tags: Sequence[str] = (),
        k: int = 5,
        *,
        min_score: float = 0.16,
    ) -> PreMortemReport:
        return check_premortem(
            proposal,
            domain=domain,
            tags=tags,
            k=k,
            entries=self._entries,
            store=self._store,
            min_score=min_score,
        )
