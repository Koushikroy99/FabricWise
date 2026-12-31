"""Bounded, safe YAML/JSON import with duplicate-key rejection."""

import json
import math
import os
import stat
from pathlib import Path
from typing import Any

import yaml
from pydantic import Field

from fabricwise.models.common import StrictModel
from fabricwise.models.evidence import Evidence
from fabricwise.models.snapshot import InfrastructureSnapshot
from fabricwise.models.workload import WorkloadPolicy

MAX_INPUT_BYTES = 2 * 1024 * 1024


def _unique_mapping(pairs):
    result = {}
    for key, value in pairs:
        if not isinstance(key, str):
            raise ValueError("Mapping keys must be strings")  # noqa: TRY004
        if key in result:
            raise ValueError(f"Duplicate mapping key: {key!r}")
        result[key] = value
    return result


class _SafeLoader(yaml.SafeLoader):
    """Reject aliases (including merge graphs), duplicate keys, excessive depth."""

    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            raise ValueError("YAML aliases are not supported")
        depth = getattr(self, "_depth", 0)
        if depth >= 64:
            raise ValueError("YAML nesting exceeds 64 levels")
        self._depth = depth + 1
        try:
            return super().compose_node(parent, index)
        finally:
            self._depth = depth

    def construct_mapping(self, node, deep=False):
        return _unique_mapping([
            (self.construct_object(key, deep=deep), self.construct_object(value, deep=deep))
            for key, value in node.value
        ])


# Preserve textual timestamp offsets for Evidence validation (including -00:00).
def _timestamp_scalar(loader: _SafeLoader, node: yaml.Node) -> str:
    if not isinstance(node, yaml.ScalarNode):
        raise TypeError("Timestamp must be a scalar")
    return loader.construct_scalar(node)


_SafeLoader.add_constructor("tag:yaml.org,2002:timestamp", _timestamp_scalar)


def _invalid_constant(value):
    raise ValueError(f"Nonfinite JSON constant: {value}")


def _check_tree(data: object) -> None:
    """Reject non-JSON values, invalid Unicode and deeply nested mappings."""
    stack: list[tuple[object, int]] = [(data, 0)]
    while stack:
        value, depth = stack.pop()
        if depth > 64:
            raise ValueError("Document nesting exceeds 64 levels")
        if isinstance(value, dict):
            for key, child in value.items():
                if not isinstance(key, str):
                    raise ValueError("Mapping keys must be strings")  # noqa: TRY004
                key.encode("utf-8", errors="strict")
                stack.append((child, depth + 1))
        elif isinstance(value, list):
            stack.extend((child, depth + 1) for child in value)
        elif isinstance(value, str):
            value.encode("utf-8", errors="strict")
        elif isinstance(value, float):
            if not math.isfinite(value):
                raise ValueError("Nonfinite number in document")
        elif isinstance(value, int):
            if value.bit_length() > 512:
                raise ValueError("Integer exceeds 512-bit document limit")
        elif value is not None:
            raise ValueError("Unsupported document value type")


def read_document(path: str | Path, *, max_bytes: int = MAX_INPUT_BYTES) -> dict[str, Any]:
    path = Path(path)
    if not stat.S_ISREG(path.stat().st_mode):
        raise OSError("Input must be a regular file")
    # O_NONBLOCK avoids blocking if a POSIX file is replaced with a FIFO
    # between the initial stat and open. Recheck the opened descriptor.
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0))
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise OSError("Input must be a regular file")
        raw = stream.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise ValueError(f"Input exceeds {max_bytes // (1024 * 1024)} MiB limit")
    try:
        text = raw.decode("utf-8")
        suffix = path.suffix.lower()
        if suffix in (".yaml", ".yml"):
            data = yaml.load(text, Loader=_SafeLoader)
        elif suffix == ".json":
            data = json.loads(
                text, object_pairs_hook=_unique_mapping, parse_constant=_invalid_constant,
            )
        else:
            raise ValueError(f"Unsupported file extension: {suffix!r}")
    except (yaml.YAMLError, RecursionError) as exc:
        raise ValueError(f"Invalid input document: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("Expected a mapping at document root")  # noqa: TRY004
    _check_tree(data)
    return data


class EvidenceDocument(StrictModel):
    schema_version: str = Field(default="0.2", pattern=r"^0\.2$")
    synthetic: bool = False
    evidence: list[Evidence]


def load_snapshot(path: str | Path) -> InfrastructureSnapshot:
    return InfrastructureSnapshot.model_validate(read_document(path))


def load_policy(path: str | Path) -> WorkloadPolicy:
    return WorkloadPolicy.model_validate(read_document(path))


def load_evidence(path: str | Path) -> list[Evidence]:
    from fabricwise.evidence.provenance import unique_records

    return unique_records(EvidenceDocument.model_validate(read_document(path)).evidence)
