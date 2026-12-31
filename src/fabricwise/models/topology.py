"""Explicit accelerator/interconnect relationships and their endpoint contract."""

from pydantic import model_validator

from .common import Resource
from .compute import CPU
from .enums import ConnectionType
from .gpu import GPU
from .network import NetworkAdapter

# Pairs are unordered: source/target orientation does not change type legality.
_SUPPORTED_PAIRS: dict[ConnectionType, tuple[tuple[type[Resource], type[Resource]], ...]] = {
    ConnectionType.NVLINK: ((GPU, GPU),),
    ConnectionType.PCIE: ((GPU, GPU), (GPU, NetworkAdapter)),
    ConnectionType.NUMA_AFFINITY: ((GPU, CPU), (NetworkAdapter, CPU)),
}


class TopologyConnection(Resource):
    source_id: str
    target_id: str
    connection_type: ConnectionType

    @model_validator(mode="after")
    def no_self_edge(self):
        if self.source_id == self.target_id:
            raise ValueError("Topology connection cannot be self-referential")
        return self

    def validate_endpoints(self, source: Resource, target: Resource) -> None:
        """Validate an explicitly supplied edge, without inferring any edges."""
        if source.id != self.source_id or target.id != self.target_id:
            raise ValueError(f"{self.id}: topology endpoint IDs do not match")
        if source.id == target.id:
            raise ValueError(f"{self.id}: topology connection cannot be self-referential")

        pairs = _SUPPORTED_PAIRS.get(self.connection_type)
        if pairs is None:
            raise ValueError(
                f"{self.id}: unsupported topology connection type "
                f"{self.connection_type.value!r}; explicit endpoint model required"
            )
        if not any(
            (isinstance(source, left) and isinstance(target, right))
            or (isinstance(source, right) and isinstance(target, left))
            for left, right in pairs
        ):
            raise ValueError(
                f"{self.id}: invalid {self.connection_type.value} endpoint types "
                f"{type(source).__name__} and {type(target).__name__}"
            )

        # These v0.2 relations model local device affinity/connectivity, not
        # disaggregated PCIe fabrics or inter-node NUMA. NVLink is not assumed
        # to be node-local: an explicit GPU-GPU relationship can span nodes.
        if self.connection_type in (ConnectionType.PCIE, ConnectionType.NUMA_AFFINITY):
            if not isinstance(source, (GPU, CPU, NetworkAdapter)) or not isinstance(target, (GPU, CPU, NetworkAdapter)):
                raise ValueError("Local topology endpoints require node ownership")
            if source.node_id != target.node_id:
                raise ValueError(
                    f"{self.id}: {self.connection_type.value} endpoints must belong "
                    "to the same node in this schema"
                )
