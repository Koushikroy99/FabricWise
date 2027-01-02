"""PCI device mapping and signed/unknown NUMA evidence contract."""
import json
from unittest.mock import patch

import pytest

from fabricwise.cli import main
from fabricwise.telemetry.collect import collect_pci_numa


@pytest.mark.parametrize("value,expected", [("0", 0), ("3", 3), ("-1", None),
                                           ("N/A", None), ("1.5", None), ("", None)])
def test_pci_numa(tmp_path, value, expected):
    device = tmp_path / "bus/pci/devices/0000:af:00.0"
    device.mkdir(parents=True)
    (device / "numa_node").write_text(value)
    records, missing = collect_pci_numa("gpu-1", "host-1", "0000:AF:00.0", sysfs=tmp_path)
    if expected is None:
        assert records == [] and missing == ["device_numa_node"]
    else:
        assert not missing and len(records) == 1
        record = records[0]
        assert record.value == expected
        assert record.resource_id == "gpu-1"
        assert record.source_id == "host-1"
        assert record.attribute == "device_numa_node"
        assert record.unit == "numa_node"
        assert record.evidence_type.value == "observed"
        assert record.measurement_scope == "host-device"
        assert record.measurement_method == "linux_pci_sysfs"


@pytest.mark.parametrize("address", ["../etc", "0000:00:20.0", "0000:00:01.8", "00:00.0", "0000:00:00.0/"])
def test_pci_numa_rejects_bad_address(tmp_path, address):
    with pytest.raises(ValueError):
        collect_pci_numa("gpu", "host", address, sysfs=tmp_path)


def test_pci_numa_missing_device(tmp_path):
    assert collect_pci_numa("gpu", "host", "0000:00:00.0", sysfs=tmp_path) == ([], ["device_numa_node"])


def test_collect_cli(tmp_path):
    dest = tmp_path / "locality.json"
    args = ["collect", "--resource-id", "nic-1", "--source-id", "host-1",
            "--pci-device", "0000:00:01.0", "--output", str(dest)]
    with patch("fabricwise.telemetry.collect.sys.platform", "linux"), patch(
        "fabricwise.telemetry.collect._read", return_value="0"
    ):
        assert main(args) == 0
        assert main(args) == 4
    data = json.loads(dest.read_text())
    assert data["synthetic"] is False
    assert data["evidence"][0]["attribute"] == "device_numa_node"
    assert data["evidence"][0]["value"] == 0


def test_no_unknown_export(tmp_path):
    dest = tmp_path / "locality.json"
    with patch("fabricwise.telemetry.collect.sys.platform", "linux"), patch(
        "fabricwise.telemetry.collect._read", return_value="-1"
    ):
        assert main(["collect", "--resource-id", "gpu", "--source-id", "host",
                     "--pci-device", "0000:00:01.0", "--output", str(dest)]) == 4
    assert not dest.exists()
