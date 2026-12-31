"""Offline evidence resolution, independent of workload readiness verdicts."""

from .resolver import (
    ClaimRequest,
    ResolutionReport,
    ResolutionResult,
    ResolutionStatus,
    resolve_evidence,
)

__all__ = [
    "ClaimRequest", "ResolutionReport", "ResolutionResult", "ResolutionStatus", "resolve_evidence",
]
