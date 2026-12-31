"""Synthetic topology regression suite; no hardware or network access."""

from copy import deepcopy

import pytest
from pydantic import ValidationError

from fabricwise.adapters.file_import import load_snapshot
from fabricwise.models.snapshot import InfrastructureSnapshot


@pytest.fixture
def data():
    return load_snapshot("examples/clusters/small_cluster.yaml").model_dump(mode="json")


def add_port(data, port_id, owner_id, owner_type="switch", number="1", kind="physical"):
    data["network_ports"].append({
        "id": port_id, "owner_id": owner_id, "owner_type": owner_type,
        "port_number": number, "port_kind": kind,
    })


def add_link(data, link_id, a, b):
    data["network_links"].append({
        "id": link_id, "endpoint_a": a, "endpoint_b": b, "media": "ethernet",
    })


def add_edge(data, connection_type, source, target, edge_id="new-edge"):
    data["topology_connections"].append({
        "id": edge_id, "connection_type": connection_type,
        "source_id": source, "target_id": target,
    })


def add_gpu(data, gpu_id, node_id="node-001"):
    data["gpus"].append({
        "id": gpu_id, "node_id": node_id, "vendor": "synthetic", "model": "synthetic-gpu",
    })


def add_node(data, node_id):
    data["nodes"].append({"id": node_id, "hostname": node_id, "cluster_id": "cluster-001"})


def add_nic(data, nic_id, node_id="node-001"):
    data["network_adapters"].append({"id": nic_id, "node_id": node_id})


def add_switch(data, switch_id, role="leaf"):
    data["switches"].append({"id": switch_id, "role": role, "fabric_id": "fabric-001"})


@pytest.mark.parametrize("section, field, value", [
    ("gpus", "node_id", "missing"),
    ("gpus", "node_id", "cluster-001"),
    ("network_adapters", "node_id", "missing"),
    ("network_adapters", "node_id", "leaf-01"),
    ("network_ports", "owner_id", "missing"),
    ("network_ports", "owner_type", "switch"),
    ("network_ports", "owner_id", "leaf-01"),
    ("network_links", "endpoint_a", "missing"),
    ("network_links", "endpoint_b", "missing"),
    ("network_links", "endpoint_b", "leaf-01"),
])
def test_invalid_typed_reference(data, section, field, value):
    data[section][0][field] = value
    with pytest.raises(ValidationError, match="resource reference|existing NetworkPorts"):
        InfrastructureSnapshot.model_validate(data)


def test_unknown_switch_owner(data):
    data["network_ports"][1]["owner_id"] = "not-a-switch"
    with pytest.raises(ValidationError, match="leaf-port-12"):
        InfrastructureSnapshot.model_validate(data)


@pytest.mark.parametrize("attribute,section", [
    ("rack_id", "nodes"), ("fabric_id", "switches"), ("qos_profile_id", "fabrics"),
])
def test_empty_optional_reference_rejected(data, attribute, section):
    data[section][0][attribute] = ""
    with pytest.raises(ValidationError, match="resource reference"):
        InfrastructureSnapshot.model_validate(data)


@pytest.mark.parametrize("kind,source,target", [
    ("pcie", "cluster-001", "nic-001"),
    ("pcie", "gpu-001", "leaf-01"),
    ("pcie", "gpu-001", "nic-port-01"),
    ("nvlink", "gpu-001", "nic-001"),
    ("nvlink", "leaf-01", "gpu-001"),
    ("numa_affinity", "gpu-001", "nic-001"),
    ("numa_affinity", "gpu-001", "leaf-01"),
    ("pcie", "gpu-001", "gpu-nic-affinity-001"),
])
def test_unsupported_endpoint_pairs(data, kind, source, target):
    add_edge(data, kind, source, target)
    with pytest.raises(ValidationError, match="invalid .* endpoint types"):
        InfrastructureSnapshot.model_validate(data)


def test_nvswitch_requires_explicit_resource_model(data):
    add_edge(data, "nvswitch", "gpu-001", "nic-001")
    with pytest.raises(ValidationError, match="unsupported topology connection type"):
        InfrastructureSnapshot.model_validate(data)


def test_unknown_connection_type(data):
    add_edge(data, "invented", "gpu-001", "nic-001")
    with pytest.raises(ValidationError, match="connection_type"):
        InfrastructureSnapshot.model_validate(data)


def test_unknown_topology_reference(data):
    add_edge(data, "pcie", "gpu-001", "missing-nic")
    with pytest.raises(ValidationError, match="resource reference"):
        InfrastructureSnapshot.model_validate(data)


def test_same_topology_endpoint_rejected(data):
    add_edge(data, "nvlink", "gpu-001", "gpu-001")
    with pytest.raises(ValidationError, match="self-referential"):
        InfrastructureSnapshot.model_validate(data)


@pytest.mark.parametrize("kind", ["pcie", "numa_affinity"])
def test_cross_node_local_edge_rejected(data, kind):
    add_node(data, "node-02")
    add_nic(data, "nic-02", "node-02")
    data["cpus"].append({"id": "cpu-02", "node_id": "node-02"})
    target = "nic-02" if kind == "pcie" else "cpu-02"
    add_edge(data, kind, "gpu-001", target)
    with pytest.raises(ValidationError, match="same node"):
        InfrastructureSnapshot.model_validate(data)


@pytest.mark.parametrize("kind,source,target", [
    ("nvlink", "gpu-001", "gpu-02"),
    ("pcie", "gpu-001", "gpu-02"),
    ("pcie", "nic-001", "gpu-001"),
    ("numa_affinity", "gpu-001", "cpu-01"),
    ("numa_affinity", "cpu-01", "nic-001"),
])
def test_valid_explicit_relationships(data, kind, source, target):
    add_gpu(data, "gpu-02")
    data["cpus"].append({"id": "cpu-01", "node_id": "node-001", "numa_node": 0})
    add_edge(data, kind, source, target)
    assert InfrastructureSnapshot.model_validate(data).topology_connections[-1].id == "new-edge"


def test_explicit_inter_node_nvlink_not_inferred(data):
    add_node(data, "node-02")
    add_gpu(data, "gpu-02", "node-02")
    add_edge(data, "nvlink", "gpu-001", "gpu-02")
    assert len(InfrastructureSnapshot.model_validate(data).topology_connections) == 2


def test_no_inferred_connections(data):
    data["topology_connections"] = []
    add_gpu(data, "gpu-02")
    add_nic(data, "nic-02")
    validated = InfrastructureSnapshot.model_validate(data)
    assert validated.topology_connections == []


@pytest.mark.parametrize("reverse", [False, True])
def test_duplicate_physical_link(data, reverse):
    a, b = "nic-port-01", "leaf-port-12"
    if reverse:
        a, b = b, a
    add_link(data, "duplicate", a, b)
    with pytest.raises(ValidationError, match="duplicate physical link"):
        InfrastructureSnapshot.model_validate(data)


@pytest.mark.parametrize("reuse_as_second_endpoint", [False, True])
def test_physical_port_multiple_peers(data, reuse_as_second_endpoint):
    add_port(data, "leaf-port-13", "leaf-01", number="13")
    a, b = "nic-port-01", "leaf-port-13"
    if reuse_as_second_endpoint:
        a, b = b, a
    add_link(data, "fanout", a, b)
    with pytest.raises(ValidationError, match="physical port .* already connected"):
        InfrastructureSnapshot.model_validate(data)


def test_self_connected_link(data):
    add_link(data, "self", "nic-port-01", "nic-port-01")
    with pytest.raises(ValidationError, match="port to itself"):
        InfrastructureSnapshot.model_validate(data)


def test_same_port_represented_by_multiple_ids(data):
    add_port(data, "alias-nic-port", "nic-001", "network_adapter", "1")
    with pytest.raises(ValidationError, match="duplicate physical port number"):
        InfrastructureSnapshot.model_validate(data)


@pytest.mark.parametrize("kind", ["logical", "lag", "virtual"])
def test_nonphysical_link_endpoint_rejected(data, kind):
    data["network_ports"][0]["port_kind"] = kind
    with pytest.raises(ValidationError, match=f"{kind}, not physical"):
        InfrastructureSnapshot.model_validate(data)


def test_logical_inventory_without_physical_links(data):
    for kind in ("logical", "lag", "virtual"):
        add_port(data, f"{kind}-port", "leaf-01", number="12", kind=kind)
    snapshot = InfrastructureSnapshot.model_validate(data)
    assert len(snapshot.network_links) == 1
    assert len(snapshot.network_ports) == 5


@pytest.mark.parametrize("value", ["", "  ", " 1"])
def test_blank_or_untrimmed_port_number(data, value):
    data["network_ports"][0]["port_number"] = value
    with pytest.raises(ValidationError, match="Port number must be nonblank and trimmed"):
        InfrastructureSnapshot.model_validate(data)


def test_duplicate_top_level_id(data):
    data["network_adapters"][0]["id"] = "gpu-001"
    with pytest.raises(ValidationError, match="Duplicate resource IDs"):
        InfrastructureSnapshot.model_validate(data)


@pytest.mark.parametrize("collision", ["gpu-001", "tc-01"])
def test_nested_traffic_class_resource_id_collision(data, collision):
    data["qos_profiles"].append({
        "id": "profile", "name": "synthetic",
        "traffic_classes": [{"id": "tc-01"}, {"id": collision}],
    })
    with pytest.raises(ValidationError, match="Duplicate resource IDs"):
        InfrastructureSnapshot.model_validate(data)


def test_dual_homed_gpu_server(data):
    add_nic(data, "nic-02")
    add_switch(data, "leaf-02")
    add_port(data, "nic-02-port", "nic-02", "network_adapter", "1")
    add_port(data, "leaf-02-port", "leaf-02", number="1")
    add_link(data, "second-uplink", "nic-02-port", "leaf-02-port")
    add_edge(data, "pcie", "gpu-001", "nic-02")
    model = InfrastructureSnapshot.model_validate(data)
    assert len(model.nodes) == 1
    assert len(model.network_adapters) == 2
    assert len(model.network_links) == 2
    assert len(model.topology_connections) == 2


def test_multiple_ports_on_single_nic_and_switch(data):
    add_port(data, "nic-port-02", "nic-001", "network_adapter", "2")
    add_port(data, "leaf-port-13", "leaf-01", number="13")
    add_link(data, "parallel-cable", "nic-port-02", "leaf-port-13")
    model = InfrastructureSnapshot.model_validate(data)
    assert len(model.network_links) == 2
    assert len(model.network_ports) == 4
    assert all(port.port_kind == "physical" for port in model.network_ports)


def test_valid_leaf_spine(data):
    add_switch(data, "leaf-02")
    add_switch(data, "spine-01", "spine")
    add_switch(data, "spine-02", "spine")
    for leaf in ("leaf-01", "leaf-02"):
        for spine in ("spine-01", "spine-02"):
            a, b = f"{leaf}-{spine}", f"{spine}-{leaf}"
            add_port(data, a, leaf, number=spine)
            add_port(data, b, spine, number=leaf)
            add_link(data, f"link-{leaf}-{spine}", a, b)
    model = InfrastructureSnapshot.model_validate(data)
    assert len(model.switches) == 4
    assert len(model.network_links) == 5
    # Validation is structural; no path algorithm or reachability claim.
    assert len(model.topology_connections) == 1


def test_legacy_schema_defaults_and_round_trip(data):
    legacy = deepcopy(data)
    for port in legacy["network_ports"]:
        port.pop("port_kind", None)
    model = InfrastructureSnapshot.model_validate(legacy)
    assert all(port.port_kind == "physical" for port in model.network_ports)
    assert InfrastructureSnapshot.model_validate_json(model.model_dump_json()) == model


def test_revalidate_snapshot_after_nested_mutation(data):
    model = InfrastructureSnapshot.model_validate(data)
    model.topology_connections[0].target_id = "leaf-01"
    with pytest.raises(ValidationError, match="invalid pcie endpoint types"):
        InfrastructureSnapshot.model_validate(model.model_dump(mode="python"))
