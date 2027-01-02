import copy
import sys

import pytest

from fabricwise.adapters.file_import import read_document
from fabricwise.commands.actions import execute_request
from fabricwise.commands.inputs import checked_request
from fabricwise.telemetry.onboarding import Packet, apply_preset, onboard


def request_data(name="qualification_pass"):
    return read_document(f"examples/assessments/{name}.yaml")


@pytest.mark.parametrize(("name", "verdict"), [("qualification_pass", "READY"),
                                               ("qualification_fail", "NOT_READY"),
                                               ("qualification_missing", "INDETERMINATE")])
def test_qualification_scenarios(name, verdict):
    report = execute_request(checked_request(request_data(name)))
    assert report.assessment.overall_readiness.value == verdict
    assert len([f for f in report.assessment.policy_findings if f.rule_id == "FW-QUAL-001"]) == 9


@pytest.mark.parametrize(("case", "expected"), [("exact", "PASS"), ("high", "FAIL"), ("wrong_context", "UNKNOWN"),
                                             ("stale", "UNKNOWN"), ("missing", "UNKNOWN"), ("conflict", "UNKNOWN"),
                                             ("advisory", "WARNING"), ("wrong_unit", "UNKNOWN")])
def test_temperature_policy(case, expected):
    data = request_data()
    target = next(r for r in data["evidence"] if r["attribute"] == "gpu_temperature_c")
    target["value"] = 80
    if case in ("high", "advisory"):
        target["value"] = 81
    if case == "advisory":
        data["policy"]["workload"]["classifications"]["qualification.gpu_temperature_c"] = "ADVISORY"
    if case == "wrong_context":
        target["measurement_scope"] = "wrong"
    if case == "stale":
        target["observed_at"] = "2026-12-30T23:00:00Z"
    if case == "missing":
        data["evidence"].remove(target)
    if case == "wrong_unit":
        target["unit"] = "bytes"
    if case == "conflict":
        data["evidence"].append({**target, "id": "conflict-import", "value": 60})
    report = execute_request(checked_request(data))
    f = next(f for f in report.assessment.policy_findings if f.requirement_id == "qualification.gpu_temperature_c")
    assert f.status.value == expected


def test_candidate_scope_guard():
    data = request_data()
    data["allocation"]["id"] = "different"
    with pytest.raises(ValueError, match="test scope"):
        execute_request(checked_request(data))


def packet_data():
    return {"schema_version": "1.0", "synthetic": True,
            "mappings": [{"alias": "gpu", "resource_id": "gpu-0-0", "source_id": "fixture"}],
            "samples": [{"mapping": "gpu", "record_id": "temp-1", "attribute": "gpu_temperature_c",
                         "value": 75, "unit": "C", "measurement_method": "unused",
                         "method": "nvidia_smi", "scope": "host-device", "observed_at": "2026-12-31T00:00:00Z",
                         "collected_at": "2026-12-31T00:00:00Z"}]}


def sample_packet():
    p = packet_data()
    p["samples"][0].pop("measurement_method")
    return p


def test_repeatable_onboarding_and_preset():
    r = checked_request(request_data("numa_affinity_local"))
    original = len(r.evidence)
    p = Packet.model_validate(sample_packet())
    enriched, audit = onboard(r, p)
    assert audit["new_records"] == 1 and len(r.evidence) == original
    again, audit = onboard(enriched, p)
    assert audit["new_records"] == 0 and again == enriched
    applied = apply_preset(enriched, "gpu-health-v1", {"max_age_seconds": 60, "max_temperature_c": 80}, "ADVISORY")
    report = execute_request(applied)
    f = next(f for f in report.assessment.policy_findings if f.requirement_id == "qualification.gpu_temperature_c")
    assert f.status.value == "UNKNOWN" and f.classification.value == "ADVISORY"


@pytest.mark.parametrize("case", ["wrong_mapping", "unknown_resource", "wrong_type", "wrong_context",
                                  "bad_unit", "future", "synthetic_mismatch", "duplicate_alias", "boolean"])
def test_invalid_onboard(case):
    p = sample_packet()
    s = p["samples"][0]
    if case == "wrong_mapping":
        s["mapping"] = "not-known"
    elif case == "unknown_resource":
        p["mappings"][0]["resource_id"] = "nonexistent"
    elif case == "wrong_type":
        p["mappings"][0]["resource_id"] = "node-0"
    elif case == "wrong_context":
        s["scope"] = "different"
    elif case == "bad_unit":
        s["unit"] = "bytes"
    elif case == "future":
        s["collected_at"] = "2027-01-01T00:00:00Z"
    elif case == "synthetic_mismatch":
        p["synthetic"] = False
    elif case == "duplicate_alias":
        p["mappings"].append(copy.deepcopy(p["mappings"][0]))
    else:
        s["value"] = True
    with pytest.raises(ValueError):
        onboard(checked_request(request_data("numa_affinity_local")), Packet.model_validate(p))


@pytest.mark.parametrize(("end", "expected"), [(120, 2), (90, None)])
def test_counter_import(end, expected):
    r = checked_request(request_data("roce_v2_congestion"))
    raw = sample_packet()
    raw["mappings"][0]["resource_id"] = "nic-0-0-p-0"
    raw["samples"][0].update(attribute="roce_ecn_marked_rate", unit="events/sec", value=None,
                             method="counter_delta_rate", scope="host-port", counter_start=100,
                             counter_end=end, counter_start_at="2026-12-30T23:59:50Z")
    enriched, audit = onboard(r, Packet.model_validate(raw))
    if expected is None:
        assert audit["unavailable"][0]["reason"] == "COUNTER_RESET"
    else:
        assert next(e for e in enriched.evidence if e.id.startswith("import-")).value == expected


def test_prometheus_export():
    from fabricwise.telemetry.prometheus import ExportPair, convert

    mapping = {"alias": "nic", "resource_id": "nic-0-0-p-0", "source_id": "prometheus"}
    labels = {"__name__": "ecn", "instance": "test"}
    def vector(stamp, value):
        return {"status": "success", "data": {"resultType": "vector", "result": [
            {"metric": labels, "value": [stamp, str(value)]}]}}
    pair = ExportPair(synthetic=True, mappings=[mapping], series=[{"mapping": "nic",
                      "attribute": "roce_ecn_marked_rate", "labels": labels}],
                      before=vector(1798675190, 100), after=vector(1798675200, 120))
    packet = convert(pair)
    assert len(packet.samples) == 1 and packet.samples[0].counter_end == 120
    pair.after["data"]["result"].append(pair.after["data"]["result"][0])
    with pytest.raises(ValueError, match="Ambiguous"):
        convert(pair)


def test_pci_link_observations_portable(tmp_path, monkeypatch):
    from fabricwise.telemetry.collect import collect_pci_link

    base = tmp_path / "bus" / "pci" / "devices" / "0000:01:00.0"
    reads = {base / "numa_node": "0", base / "current_link_width": "16",
             base / "current_link_speed": "32.0 GT/s PCIe"}
    monkeypatch.setattr("fabricwise.telemetry.collect._read", reads.get)
    records, unavailable = collect_pci_link("gpu", "source", "0000:01:00.0", "gpu", sysfs=tmp_path)
    assert not unavailable
    assert {r.attribute: r.value for r in records} == {
        "device_numa_node": 0, "gpu_pcie_link_width": 16, "gpu_pcie_link_speed": 32.0,
    }


@pytest.mark.skipif(sys.platform == "win32", reason="Linux PCI sysfs directory names are unsupported on Windows")
def test_pci_observations(tmp_path):
    from fabricwise.telemetry.collect import collect_pci_link, inspect_pci_hierarchy

    path = tmp_path / "devices/pci0000:00/0000:00:01.0/0000:01:00.0"
    path.mkdir(parents=True)
    root = tmp_path / "bus/pci/devices"
    root.mkdir(parents=True)
    (root / "0000:01:00.0").symlink_to(path, target_is_directory=True)
    (path / "numa_node").write_text("0")
    (path / "current_link_width").write_text("16")
    (path / "current_link_speed").write_text("32.0 GT/s PCIe")
    records, unavailable = collect_pci_link("gpu", "source", "0000:01:00.0", "gpu", sysfs=tmp_path)
    assert not unavailable and len(records) == 3
    assert inspect_pci_hierarchy("gpu", "source", "0000:01:00.0", sysfs=tmp_path)["ancestor_bdfs"] == ["0000:00:01.0"]
