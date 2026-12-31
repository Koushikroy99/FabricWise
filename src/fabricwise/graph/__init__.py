"""Read-only infrastructure graph API."""

from .builder import InfrastructureGraph, build_graph
from .connectivity import analyze_connectivity
from .dependencies import analyze_dependencies
from .failure_domains import analyze_failure
from .redundancy import analyze_policy_redundancy, analyze_redundancy
from .results import (
    ConnectivityResult,
    DependencyResult,
    FailureImpactResult,
    RedundancyResult,
)

__all__ = [
    "ConnectivityResult", "DependencyResult", "FailureImpactResult", "InfrastructureGraph", "RedundancyResult",
    "analyze_connectivity", "analyze_dependencies", "analyze_failure", "analyze_policy_redundancy", "analyze_redundancy", "build_graph",
]
