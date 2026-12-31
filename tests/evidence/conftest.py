from datetime import UTC, datetime

import pytest

from fabricwise.adapters.file_import import load_snapshot
from fabricwise.evidence import ClaimRequest
from fabricwise.models.evidence import Evidence
from fabricwise.models.workload import EvidenceRequirement


@pytest.fixture
def snapshot():
    return load_snapshot("examples/clusters/small_cluster.yaml")


@pytest.fixture
def as_of():
    return datetime(2026, 12, 30, 8, 10, tzinfo=UTC)


@pytest.fixture
def make_record():
    def make(**changes):
        return Evidence.model_validate({
            "id": "evd-1", "resource_id": "nic-port-01",
            "attribute": "negotiated_link_speed", "value": 200, "unit": "Gbps",
            "evidence_type": "observed", "source_id": "lab",
            "observed_at": "2026-12-30T08:00:00Z",
            "collected_at": "2026-12-30T08:00:05Z",
            **changes,
        })
    return make


@pytest.fixture
def make_request():
    def make(resource_id="nic-port-01", attribute="negotiated_link_speed", **changes):
        return ClaimRequest(
            resource_id=resource_id, attribute=attribute,
            requirement=EvidenceRequirement.model_validate({
                "required_type": "observed", "max_age_seconds": 900, **changes,
            }),
        )
    return make
