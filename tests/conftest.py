"""Synthetic policy fixtures (existing test-specific fixtures remain separate)."""
from datetime import UTC, datetime, timedelta

import pytest

from fabricwise.adapters.file_import import load_snapshot
from fabricwise.models.evidence import Evidence
from fabricwise.models.workload import WorkloadPolicy
from fabricwise.policies import evaluate_policy


@pytest.fixture
def policy_stamp():
    return datetime(2026, 12, 31, tzinfo=UTC)


@pytest.fixture
def policy_snapshot():
    return load_snapshot("examples/clusters/redundant_leaf_spine.yaml")


@pytest.fixture
def policy_data():
    return {"schema_version": "0.2", "workload": {
        "id": "test", "name": "synthetic workload", "type": "test",
        "compute": {"required_gpu_count": 2}, "network": {},
        "scope": {"node_ids": ["node-0"], "port_ids": ["nic-0-0-p-0"],
                  "fabric_ids": ["fabric"], "link_ids": ["access-0-0"],
                  "adapter_ids": ["nic-0-0"]}}}


@pytest.fixture
def run_policy(policy_snapshot, policy_data, policy_stamp):
    def run(records=(), snapshot=None):
        result = evaluate_policy(snapshot or policy_snapshot, WorkloadPolicy.model_validate(policy_data),
                                 list(records), as_of=policy_stamp)
        return {f.requirement_id: f for f in result.findings}, result
    return run


@pytest.fixture
def make_policy_evidence(policy_stamp):
    def make(attribute, value, *, id="e1", resource="nic-0-0-p-0", unit=None, delta=0, kind="observed"):
        ts = policy_stamp - timedelta(seconds=delta)
        return Evidence(id=id, resource_id=resource, attribute=attribute, value=value, unit=unit,
                        evidence_type=kind, source_id="synthetic", observed_at=ts, collected_at=ts)
    return make


@pytest.fixture
def pci_sysfs_numa(tmp_path, monkeypatch):
    """Exercise actual sysfs-style paths where supported, mock file reads on Windows."""
    import sys

    def prepare(bdf, value):
        device = tmp_path / "bus" / "pci" / "devices" / bdf.lower()
        attribute = device / "numa_node"
        if sys.platform == "win32":
            # NTFS does not allow colons in directory names; exercise the
            # same collector/evidence path without creating a Linux-only tree.
            def read(path):
                assert path == attribute
                return value.strip()
            monkeypatch.setattr("fabricwise.telemetry.collect._read", read)
        else:
            device.mkdir(parents=True)
            attribute.write_text(value, encoding="ascii")
        return tmp_path

    return prepare
