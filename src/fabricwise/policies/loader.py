"""Use the existing bounded YAML/JSON loader."""
from pathlib import Path

from fabricwise.adapters.file_import import load_policy as read_policy
from fabricwise.models.workload import WorkloadPolicy

from .registry import default_registry


def validate_policy(policy: WorkloadPolicy) -> WorkloadPolicy:
    policy = WorkloadPolicy.model_validate(policy.model_dump(mode="python"))
    unknown = set(policy.workload.classifications) - default_registry().requirement_ids
    if unknown:
        raise ValueError(f"Unsupported requirement classification: {sorted(unknown)}")
    return policy


def load_policy(path: str | Path) -> WorkloadPolicy:
    return validate_policy(read_policy(path))
