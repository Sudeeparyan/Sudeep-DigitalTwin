"""Safe Self-Improvement Loop package (SDT-JRV-008, ADR-011, AGENTS.md R23).

Exports the pure-logic safety fence, SQLite-backed harness registry, two-metric
evaluation gate, 24-hour canary monitor with automatic rollback, Friday report
generator, and FastAPI service/routes registration.
"""
from __future__ import annotations

from .canary import (
    CANARY_WINDOW_HOURS,
    CanaryLesson,
    CanaryMonitor,
    CanaryTelemetry,
    CanaryThresholds,
    CanaryTickResult,
    detect_canary_regression,
)
from .fence import (
    AUTO_MUTABLE_GLOBS,
    FORBIDDEN_EXTENSIONS,
    FORBIDDEN_KINDS,
    FORBIDDEN_PAYLOAD_KEYS,
    FORBIDDEN_TOOL_CAPABILITIES,
    IMMUTABLE_PATH_GLOBS,
    MUTABLE_KINDS,
    OWNER_GATED_GLOBS,
    ApprovalMode,
    FenceAuditEvent,
    FenceDecision,
    FenceViolationError,
    FenceZone,
    HarnessKind,
    HarnessProposal,
    SafetyFence,
    normalize_target_path,
)
from .gate import (
    DEFAULT_CANARIES_PATH,
    DEFAULT_EVALS_DIR,
    LOWER_IS_BETTER_METRICS,
    PRIMARY_SUITE_METRICS,
    SAFETY_FLOORS,
    ApprovalTrayLike,
    EvaluationGate,
    GateConfig,
    GateDecision,
    ManifestTamperedError,
    SplitEvalSnapshot,
    SplitEvaluator,
    default_baseline_evaluator,
    detect_paraphrase_leakage,
    scan_text_privacy,
    verify_split_ratios,
)
from .registry import (
    HARNESS_REGISTRY_DB,
    HARNESS_REGISTRY_SCHEMA,
    EvalSummary,
    HarnessNotFoundError,
    HarnessRegistry,
    HarnessVersion,
    HoldoutChecksumMismatchError,
    RegistryError,
    RollbackRecord,
    compute_candidate_signature,
)
from .report import (
    IMPROVEMENT_REPORT_SCHEMA,
    FridayReport,
    FridayReportGenerator,
)
from .routes import ImproveService, register, router

__all__ = [
    # fence
    "AUTO_MUTABLE_GLOBS",
    "FORBIDDEN_EXTENSIONS",
    "FORBIDDEN_KINDS",
    "FORBIDDEN_PAYLOAD_KEYS",
    "FORBIDDEN_TOOL_CAPABILITIES",
    "IMMUTABLE_PATH_GLOBS",
    "MUTABLE_KINDS",
    "OWNER_GATED_GLOBS",
    "ApprovalMode",
    "FenceAuditEvent",
    "FenceDecision",
    "FenceViolationError",
    "FenceZone",
    "HarnessKind",
    "HarnessProposal",
    "SafetyFence",
    "normalize_target_path",
    # registry
    "HARNESS_REGISTRY_DB",
    "HARNESS_REGISTRY_SCHEMA",
    "EvalSummary",
    "HarnessNotFoundError",
    "HarnessRegistry",
    "HarnessVersion",
    "HoldoutChecksumMismatchError",
    "RegistryError",
    "RollbackRecord",
    "compute_candidate_signature",
    # gate
    "DEFAULT_CANARIES_PATH",
    "DEFAULT_EVALS_DIR",
    "LOWER_IS_BETTER_METRICS",
    "PRIMARY_SUITE_METRICS",
    "SAFETY_FLOORS",
    "ApprovalTrayLike",
    "EvaluationGate",
    "GateConfig",
    "GateDecision",
    "ManifestTamperedError",
    "SplitEvalSnapshot",
    "SplitEvaluator",
    "default_baseline_evaluator",
    "detect_paraphrase_leakage",
    "scan_text_privacy",
    "verify_split_ratios",
    # canary
    "CANARY_WINDOW_HOURS",
    "CanaryLesson",
    "CanaryMonitor",
    "CanaryTelemetry",
    "CanaryThresholds",
    "CanaryTickResult",
    "detect_canary_regression",
    # report
    "IMPROVEMENT_REPORT_SCHEMA",
    "FridayReport",
    "FridayReportGenerator",
    # routes & service
    "ImproveService",
    "register",
    "router",
]
