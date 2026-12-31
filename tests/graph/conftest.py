from datetime import UTC, datetime
from pathlib import Path

import pytest

from fabricwise.adapters.file_import import load_snapshot
from fabricwise.graph import build_graph


@pytest.fixture
def stamp():
    return datetime(2026, 12, 31, tzinfo=UTC)


@pytest.fixture
def snapshot():
    return load_snapshot(Path("examples/clusters/redundant_leaf_spine.yaml"))


@pytest.fixture
def model(snapshot):
    return build_graph(snapshot)
