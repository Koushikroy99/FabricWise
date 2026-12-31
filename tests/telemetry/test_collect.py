"""Fake sysfs and mocked GPU query: no physical hardware required."""
import json
import subprocess
from unittest.mock import patch

import pytest

from fabricwise.cli import main
from fabricwise.telemetry.collect import collect_gpu, collect_network


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(str(value), encoding="ascii")


def test_interface(tmp_path):
    base = tmp_path / "class/net/eth0"
    for key, value in {"mtu": 9000, "speed": 200000, "carrier": 1,
                       "statistics/rx_dropped": 10, "statistics/tx_dropped": 4}.items():
        put(base / key, value)
    def tick(_):
        put(base / "statistics/rx_dropped", 20)
        put(base / "statistics/tx_dropped", 2)
    with patch("fabricwise.telemetry.collect.time.sleep", side_effect=tick), patch(
        "fabricwise.telemetry.collect.time.monotonic", side_effect=[0, 5]
    ):
        records, missing = collect_network("port", "source", interface="eth0", sysfs=tmp_path)
    assert {r.attribute: r.value for r in records} == {
        "roce_mtu": 9000, "negotiated_link_speed": 200000, "interface_rx_drop_rate": 2.0}
    assert missing == ["interface_tx_drop_rate"]
    assert all(r.resource_id == "port" and r.source_id == "source" for r in records)


def test_rdma(tmp_path):
    base = tmp_path / "class/infiniband/mlx5_0/ports/1"
    put(base / "link_layer", "Ethernet")
    put(base / "hw_counters/rp_cnp_ignored", 3)
    def tick(_):
        put(base / "hw_counters/rp_cnp_ignored", 8)
    with patch("fabricwise.telemetry.collect.time.sleep", side_effect=tick), patch(
        "fabricwise.telemetry.collect.time.monotonic", side_effect=[0, 5]
    ):
        records, missing = collect_network("port", "source", rdma_device="mlx5_0", sysfs=tmp_path)
    assert records[0].attribute == "roce_cnp_ignored_rate"
    assert records[0].value == 1
    assert records[0].measurement_method == "counter_delta_rate"
    assert "roce_ecn_marked_rate" in missing


def test_ib(tmp_path):
    base = tmp_path / "class/infiniband/ib0/ports/1"
    put(base / "link_layer", "InfiniBand")
    put(base / "state", "4: ACTIVE")
    put(base / "active_mtu", 4096)
    put(base / "counters/port_xmit_discards", 0)
    with patch("fabricwise.telemetry.collect.time.sleep"), patch(
        "fabricwise.telemetry.collect.time.monotonic", side_effect=[0, 5]
    ):
        records, missing = collect_network("port", "source", rdma_device="ib0", sysfs=tmp_path)
    assert {r.attribute: r.value for r in records} == {
        "ib_port_state": "ACTIVE", "ib_active_mtu": 4096, "ib_xmit_discard_rate": 0}
    assert missing == ["ib_rcv_error_rate"]


@pytest.mark.parametrize("name", ["../etc", "..", "/etc", "a;b"])
def test_bad_path(name):
    with pytest.raises(ValueError):
        collect_network("port", "source", interface=name)


def test_gpu():
    proc = subprocess.CompletedProcess([], 0, "81920, 40960\n", "")
    with patch("fabricwise.telemetry.collect.subprocess.run", return_value=proc) as command:
        records, missing = collect_gpu("gpu", "source", "GPU-12345678")
    assert not missing
    assert {r.attribute: r.value for r in records} == {"gpu_memory_capacity": 81920, "gpu_memory_available": 40960}
    assert command.call_args.kwargs["timeout"] == 10
    assert "shell" not in command.call_args.kwargs


@pytest.mark.parametrize("value", ["N/A, N/A", "1, 2", "1, 0\n2, 1", "invalid"])
def test_gpu_bad_response(value):
    with patch("fabricwise.telemetry.collect.subprocess.run", return_value=subprocess.CompletedProcess([], 0, value, "")):
        with pytest.raises(ValueError):
            collect_gpu("gpu", "source", "GPU-12345678")


def test_cli_output(tmp_path):
    path = tmp_path / "evidence.json"
    with patch("fabricwise.telemetry.collect.subprocess.run", return_value=subprocess.CompletedProcess([], 0, "81920, 40960", "")):
        args = ["collect", "--resource-id", "gpu", "--source-id", "source", "--gpu-uuid", "GPU-12345678", "--output", str(path)]
        assert main(args) == 0
        assert main(args) == 4
    data = json.loads(path.read_text())
    assert data["synthetic"] is False and len(data["evidence"]) == 2
