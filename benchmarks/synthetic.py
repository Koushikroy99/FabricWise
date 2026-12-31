"""Generate synthetic GPU clusters; no measured hardware data."""


def topology(count=2, rails=2, *, shared_switch=False, shared_domain=False, disconnected=False):
    data = {"schema_version": "0.2", "snapshot": {"id": f"synthetic-{count}-{rails}",
            "generated_at": "2026-12-31T00:00:00Z"}, "clusters": [{"id": "cluster", "name": "Synthetic only"}],
            "fabrics": [{"id": "fabric", "technology": "ethernet", "rdma_protocol": "roce_v2"}]}
    for section in ("nodes", "gpus", "network_adapters", "network_ports", "switches", "network_links",
                    "topology_connections", "failure_domains", "failure_domain_coverage"):
        data[section] = []
    def port(owner, label, kind):
        name = f"{owner}-p-{label}"
        data["network_ports"].append({"id": name, "owner_id": owner, "owner_type": kind,
                                      "port_number": str(label), "fabric_id": "fabric"})
        return name
    def cable(name, a, b):
        data["network_links"].append({"id": name, "endpoint_a": a, "endpoint_b": b, "media": "ethernet",
                                       "fabric_id": "fabric"})
    def switch(name, role):
        if not any(s["id"] == name for s in data["switches"]):
            data["switches"].append({"id": name, "role": role, "fabric_id": "fabric"})
    for rail in range(rails):
        spine = f"spine-{rail}"
        switch(spine, "spine")
        for group in range(2):
            leaf = f"leaf-{0 if shared_switch else rail}-{group}"
            switch(leaf, "leaf")
            cable(f"uplink-{rail}-{group}", port(leaf, f"up-{rail}", "switch"),
                  port(spine, group, "switch"))
    for i in range(count):
        node = f"node-{i}"
        data["nodes"].append({"id": node, "hostname": node, "cluster_id": "cluster"})
        for gpu in range(2):
            data["gpus"].append({"id": f"gpu-{i}-{gpu}", "node_id": node, "vendor": "Synthetic", "model": "Modeled"})
        data["topology_connections"].append({"id": f"nvlink-{i}", "source_id": f"gpu-{i}-0",
                                             "target_id": f"gpu-{i}-1", "connection_type": "nvlink"})
        for rail in range(rails):
            nic = f"nic-{i}-{rail}"
            data["network_adapters"].append({"id": nic, "node_id": node, "vendor": "Synthetic", "model": "Modeled"})
            data["topology_connections"].append({"id": f"pcie-{i}-{rail}", "source_id": f"gpu-{i}-{rail % 2}",
                                                  "target_id": nic, "connection_type": "pcie"})
            p = port(nic, 0, "network_adapter")
            leaf = f"leaf-{0 if shared_switch else rail}-{i % 2}"
            if not (disconnected and i == count - 1):
                cable(f"access-{i}-{rail}", p, port(leaf, f"host-{i}-{rail}", "switch"))
    objects = [item for section in ("network_adapters", "switches", "network_ports", "network_links")
               for item in data[section]]
    data["failure_domain_coverage"] = [item["id"] for item in objects]
    for sw in data["switches"]:
        data["failure_domains"].append({"id": "domain-" + sw["id"], "kind": "switch", "member_ids": [sw["id"]]})
    if shared_domain:
        data["failure_domains"].extend([
            {"id": "shared-rack", "kind": "rack", "member_ids": ["leaf-0-0", "leaf-1-0"]},
            {"id": "shared-power", "kind": "power", "member_ids": ["spine-0", "spine-1"]},
        ])
    return data
