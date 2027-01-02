import pytest

from fabricwise.adapters.file_import import read_document
from fabricwise.commands.actions import execute_request
from fabricwise.commands.inputs import checked_request
from fabricwise.models.workload import Classification


@pytest.mark.parametrize(("scenario", "status", "overall"), [
    ("local", "PASS", "READY"),
    ("cross", "FAIL", "NOT_READY"),
    ("missing", "UNKNOWN", "INDETERMINATE"),
])
def test_affinity_report(scenario, status, overall):
    req = checked_request(read_document(f"examples/assessments/numa_affinity_{scenario}.yaml"))
    result = execute_request(req).assessment
    finding = next(f for f in result.policy_findings if f.requirement_id == "network.affinity.same_numa")
    assert finding.status.value == status
    assert result.overall_readiness.value == overall
    assert finding.evidence_ids


def test_advisory_affinity_missing_not_blocking():
    req = checked_request(read_document("examples/assessments/numa_affinity_missing.yaml"))
    req.policy.workload.classifications["network.affinity.same_numa"] = Classification.ADVISORY
    result = execute_request(req).assessment
    assert result.overall_readiness.value == "READY"


def test_unselected_nics_are_not_assumed():
    req = checked_request(read_document("examples/assessments/numa_affinity_local.yaml"))
    req.allocation.nic_ids = []
    req.allocation.fabric_ids = []
    req.allocation.endpoints = []
    del req.policy.workload.classifications["network.operational_connectivity"]
    result = execute_request(req).assessment
    finding = next(f for f in result.policy_findings if f.requirement_id == "network.affinity.same_numa")
    assert finding.status.value == "UNKNOWN"
    assert "explicit pairs=0" in finding.explanation


@pytest.mark.parametrize("value,status", [("0", "PASS"), ("1", "FAIL"), ("-1", "UNKNOWN")])
def test_collected_numa_reaches_report(value, status, tmp_path):
    from unittest.mock import patch

    from fabricwise.telemetry.collect import collect_pci_numa

    req = checked_request(read_document("examples/assessments/numa_affinity_local.yaml"))
    device = tmp_path / "bus/pci/devices/0000:00:01.0"
    device.mkdir(parents=True)
    (device / "numa_node").write_text(value)
    with patch("fabricwise.telemetry.collect.datetime") as clock:
        clock.now.return_value = req.as_of
        observed, _ = collect_pci_numa("nic-0-0", "fixture-host", "0000:00:01.0", sysfs=tmp_path)
    req.evidence = [e for e in req.evidence if e.id != "synthetic-numa-nic-0-0"] + observed
    result = execute_request(req).assessment
    finding = next(f for f in result.policy_findings if f.requirement_id == "network.affinity.same_numa")
    assert finding.status.value == status
    assert all(e.id in finding.evidence_ids for e in observed)
