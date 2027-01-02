"""Explicit resource mapping; bounded, read-only local hardware observations."""
import json
import re
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from fabricwise.models.enums import EvidenceType
from fabricwise.models.evidence import Evidence

# Exact, allowlisted paths and units. Never scan or modify devices.
NET_COUNTERS = {
    "statistics/rx_dropped": "interface_rx_drop_rate",
    "statistics/tx_dropped": "interface_tx_drop_rate",
}
ROCE_COUNTERS = {
    "hw_counters/np_ecn_marked_roce_packets": "roce_ecn_marked_rate",
    "hw_counters/np_cnp_sent": "roce_cnp_sent_rate",
    "hw_counters/rp_cnp_handled": "roce_cnp_handled_rate",
    "hw_counters/rp_cnp_ignored": "roce_cnp_ignored_rate",
}
IB_COUNTERS = {
    "counters/port_xmit_discards": "ib_xmit_discard_rate",
    "counters/port_rcv_errors": "ib_rcv_error_rate",
}


def _component(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", value) or value in (".", ".."):
        raise ValueError("Invalid hardware identifier")
    return value


def _read(path: Path) -> str | None:
    try:
        with path.open("r", encoding="ascii") as stream:
            value = stream.read(257).strip()
        return value if len(value) <= 256 else None
    except (OSError, UnicodeError):
        return None


def _number(value: str | None) -> int | None:
    if value is None or not re.fullmatch(r"[0-9]{1,20}", value):
        return None
    return int(value)


def _evidence(resource: str, source: str, attr: str, value, unit: str | None, *,
              method: str | None = None, scope: str | None = None) -> Evidence:
    timestamp = datetime.now(UTC)
    return Evidence(id=str(uuid4()), resource_id=resource, source_id=source, attribute=attr,
                    value=value, unit=unit, evidence_type=EvidenceType.OBSERVED,
                    observed_at=timestamp, collected_at=timestamp,
                    measurement_method=method, measurement_scope=scope)


def _sample(base: Path, counters: dict[str, str], resource: str, source: str,
            seconds: int) -> tuple[list[Evidence], list[str]]:
    before = {key: _number(_read(base / key)) for key in counters}
    start = time.monotonic()
    time.sleep(seconds)
    after = {key: _number(_read(base / key)) for key in counters}
    elapsed = time.monotonic() - start
    records = []
    unavailable = []
    for key, attr in counters.items():
        first, last = before[key], after[key]
        if first is None or last is None or last < first or elapsed <= 0:
            unavailable.append(attr)
        else:
            records.append(_evidence(resource, source, attr, (last - first) / elapsed,
                                     "events/sec", method="counter_delta_rate", scope="host-port"))
    return records, unavailable


def collect_network(resource: str, source: str, *, interface: str | None = None,
                    rdma_device: str | None = None, rdma_port: int = 1,
                    seconds: int = 5, sysfs: Path = Path("/sys")) -> tuple[list[Evidence], list[str]]:
    if (interface is None) == (rdma_device is None):
        raise ValueError("Select one local interface or RDMA device")
    if type(seconds) is not int or not 1 <= seconds <= 60 or not 1 <= rdma_port <= 255:
        raise ValueError("Invalid sample duration or port number")
    records, unavailable = [], []
    if interface is not None:
        base = sysfs / "class/net" / _component(interface)
        if not base.is_dir():
            raise FileNotFoundError("Interface not found")
        mtu = _number(_read(base / "mtu"))
        if mtu is not None and mtu > 0:
            records.append(_evidence(resource, source, "roce_mtu", mtu, "bytes"))
        else:
            unavailable.append("roce_mtu")
        speed = _number(_read(base / "speed"))
        if speed is not None and speed > 0 and _read(base / "carrier") == "1":
            records.append(_evidence(resource, source, "negotiated_link_speed", speed, "Mbps"))
        else:
            unavailable.append("negotiated_link_speed")
        counters = NET_COUNTERS
    else:
        assert rdma_device is not None
        base = sysfs / "class/infiniband" / _component(rdma_device) / "ports" / str(rdma_port)
        if not base.is_dir():
            raise FileNotFoundError("RDMA port not found")
        layer = _read(base / "link_layer")
        if layer == "Ethernet":
            counters = ROCE_COUNTERS
        elif layer == "InfiniBand":
            counters = IB_COUNTERS
            state = (_read(base / "state") or "").split(":")[-1].strip()
            if state in ("ACTIVE", "DOWN", "INIT", "ARMED"):
                records.append(_evidence(resource, source, "ib_port_state", state, "ib_state"))
            else:
                unavailable.append("ib_port_state")
            mtu = _number(_read(base / "active_mtu"))
            if mtu is not None and mtu > 0:
                records.append(_evidence(resource, source, "ib_active_mtu", mtu, "bytes"))
            else:
                unavailable.append("ib_active_mtu")
        else:
            raise ValueError("Unknown RDMA link layer")
    sampled, missing = _sample(base, counters, resource, source, seconds)
    return records + sampled, sorted(unavailable + missing)


def collect_pci_numa(resource: str, source: str, pci_device: str, *,
                     sysfs: Path = Path("/sys")) -> tuple[list[Evidence], list[str]]:
    """Read a single operator-mapped GPU/NIC's host-local NUMA identifier."""
    if not re.fullmatch(r"[0-9A-Fa-f]{4}:[0-9A-Fa-f]{2}:[01][0-9A-Fa-f]\.[0-7]", pci_device):
        raise ValueError("Use a complete PCI domain:bus:device.function address")
    value = _number(_read(sysfs / "bus" / "pci" / "devices" / pci_device.lower() / "numa_node"))
    if value is None:
        # Includes Linux -1 (unknown), missing attributes and inaccessible devices.
        return [], ["device_numa_node"]
    observation = _evidence(resource, source, "device_numa_node", value, "numa_node",
                            method="linux_pci_sysfs", scope="host-device")
    return [observation], []


def collect_gpu(resource: str, source: str, gpu_uuid: str) -> tuple[list[Evidence], list[str]]:
    if not re.fullmatch(r"GPU-[A-Fa-f0-9-]{8,64}", gpu_uuid):
        raise ValueError("Use an explicit GPU UUID")
    try:
        proc = subprocess.run(
            ["nvidia-smi", f"--id={gpu_uuid}", "--query-gpu=memory.total,memory.free",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=10, check=True,
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise OSError("GPU query failed") from exc
    rows = proc.stdout.strip().splitlines()
    if len(rows) != 1 or len(rows[0]) > 256:
        raise ValueError("Unexpected GPU query result")
    values = rows[0].split(",")
    if len(values) != 2:
        raise ValueError("Unexpected GPU query fields")
    total, free = (_number(v.strip()) for v in values)
    if total is None or free is None or total <= 0 or free > total:
        raise ValueError("Invalid or unavailable GPU memory observation")
    return [
        _evidence(resource, source, "gpu_memory_capacity", total, "MiB"),
        _evidence(resource, source, "gpu_memory_available", free, "MiB"),
    ], []


def collect_command(args):
    from fabricwise.commands.actions import emit

    if not args.resource_id.strip() or not args.source_id.strip():
        raise ValueError("Resource/source mapping must be explicit")
    if (getattr(args, "gpu_health", False) and args.gpu_uuid is None) or (getattr(args, "pci_kind", None) and args.pci_device is None):
        raise ValueError("Collector option does not match the selected device")
    if args.gpu_uuid is not None:
        records, missing = (collect_gpu_health if getattr(args, "gpu_health", False) else collect_gpu)(args.resource_id, args.source_id, args.gpu_uuid)
    elif args.pci_device is not None:
        if not sys.platform.startswith("linux"):
            raise ValueError("PCI NUMA collection requires Linux")
        records, missing = (collect_pci_link(args.resource_id, args.source_id, args.pci_device, str(getattr(args, "pci_kind", "")))
                            if getattr(args, "pci_kind", None) else collect_pci_numa(args.resource_id, args.source_id, args.pci_device))
    else:
        if not sys.platform.startswith("linux"):
            raise ValueError("Local network telemetry requires Linux")
        records, missing = collect_network(args.resource_id, args.source_id, interface=args.interface,
                                           rdma_device=args.rdma_device, rdma_port=args.rdma_port,
                                           seconds=args.sample_seconds)
    if missing:
        print("FabricWise unavailable observations: " + ", ".join(missing), file=sys.stderr)
    if not records:
        raise OSError("No supported observations available")
    content = json.dumps({"schema_version": "0.2", "synthetic": False,
                          "evidence": [r.model_dump(mode="json") for r in records]}, indent=2) + "\n"
    emit(args, content)
    return 0


def collect_pci_link(resource: str, source: str, pci_device: str, kind: str, *,
                     sysfs: Path = Path("/sys")) -> tuple[list[Evidence], list[str]]:
    """Read one mapped device's current negotiated PCIe link, not rated capability."""
    if kind not in ("gpu", "nic"):
        raise ValueError("Select GPU or NIC")
    records, unavailable = collect_pci_numa(resource, source, pci_device, sysfs=sysfs)
    base = sysfs / "bus" / "pci" / "devices" / pci_device.lower()
    width = _number(_read(base / "current_link_width"))
    speed_text = _read(base / "current_link_speed") or ""
    speed = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?) GT/s(?: PCIe)?", speed_text)
    for attribute, value, unit in (
        (f"{kind}_pcie_link_width", width, "lanes"),
        (f"{kind}_pcie_link_speed", float(speed.group(1)) if speed else None, "GT/s"),
    ):
        if value is None or value <= 0:
            unavailable.append(attribute)
        else:
            records.append(_evidence(resource, source, attribute, value, unit,
                                     method="linux_pci_sysfs", scope="host-device"))
    return records, unavailable


def collect_gpu_health(resource: str, source: str, gpu_uuid: str) -> tuple[list[Evidence], list[str]]:
    """Current temperature and aggregate uncorrectable ECC count; unsupported is missing."""
    if not re.fullmatch(r"GPU-[A-Fa-f0-9-]{8,64}", gpu_uuid):
        raise ValueError("Use an explicit GPU UUID")
    try:
        proc = subprocess.run(
            ["nvidia-smi", f"--id={gpu_uuid}", "--query-gpu=temperature.gpu,ecc.errors.uncorrected.aggregate.total",
             "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10, check=True)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise OSError("GPU query failed") from exc
    rows = proc.stdout.strip().splitlines()
    if len(rows) != 1 or len(rows[0]) > 256 or len(rows[0].split(",")) != 2:
        raise ValueError("Unexpected GPU health response")
    records, missing = [], []
    for attr, raw, unit in zip(("gpu_temperature_c", "gpu_uncorrectable_ecc_total"),
                               rows[0].split(","), ("C", "count"), strict=True):
        value = _number(raw.strip())
        if value is None:
            missing.append(attr)
        else:
            records.append(_evidence(resource, source, attr, value, unit, method="nvidia_smi", scope="host-device"))
    return records, missing


def inspect_pci_hierarchy(resource: str, source: str, pci_device: str, *, sysfs: Path = Path("/sys")) -> dict:
    """Read the resolved sysfs ancestry; do not infer GPU-to-NIC PCIe fabric edges."""
    pattern = r"[0-9a-f]{4}:[0-9a-f]{2}:[01][0-9a-f]\.[0-7]"
    if not re.fullmatch(pattern, pci_device.lower()) or not resource.strip() or not source.strip():
        raise ValueError("Explicit resource, source and PCI address required")
    path = sysfs / "bus" / "pci" / "devices" / pci_device.lower()
    resolved = path.resolve(strict=True)
    if not resolved.is_relative_to(sysfs.resolve()) or not resolved.is_dir():
        raise ValueError("PCI path is outside local sysfs")
    ancestors = [p for p in resolved.parts if re.fullmatch(pattern, p)]
    if not ancestors or ancestors[-1] != pci_device.lower() or len(ancestors) > 16:
        raise ValueError("Unsupported PCI ancestry")
    return {"schema_version": "1.0", "resource_id": resource, "source_id": source,
            "observed_at": datetime.now(UTC).isoformat(), "pci_device": pci_device.lower(),
            "ancestor_bdfs": ancestors[:-1], "synthetic": False}
