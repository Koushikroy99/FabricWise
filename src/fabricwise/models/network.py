from typing import Literal

from pydantic import Field, field_validator, model_validator

from .common import Resource
from .enums import FabricTechnology


class NetworkAdapter(Resource):
    node_id: str
    vendor: str | None = None
    model: str | None = None
    pci_address: str | None = None
    firmware_version: str | None = None
    rdma_capable: bool | None = None
class Switch(Resource):
    vendor: str | None = None
    model: str | None = None
    role: Literal["leaf", "spine", "core", "edge", "other"] = "other"
    fabric_id: str | None = None
    failure_domain_ids: list[str] = Field(default_factory=list)
class NetworkPort(Resource):
    """An explicitly inventoried interface; only physical ports can terminate cables."""
    owner_id: str
    owner_type: Literal["network_adapter", "switch"]
    port_number: str
    port_kind: Literal["physical", "logical", "lag", "virtual"] = "physical"
    fabric_id: str | None = None
    supported_speeds_bps: list[int] = Field(default_factory=list)
    mtu_bytes: int | None = Field(default=None, gt=0)

    @field_validator("port_number")
    @classmethod
    def nonblank_port_number(cls, value: str) -> str:
        if not value or value != value.strip():
            raise ValueError("Port number must be nonblank and trimmed")
        return value


class NetworkLink(Resource):
    """An ordinary point-to-point physical cable, not a logical adjacency."""
    endpoint_a: str
    endpoint_b: str
    media: str
    fabric_id: str | None = None
    @model_validator(mode="after")
    def different_ends(self):
        if self.endpoint_a == self.endpoint_b:
            raise ValueError("Link cannot connect a port to itself")
        return self
class NetworkFabric(Resource):
    name: str | None = None
    technology: FabricTechnology
    rdma_protocol: Literal["roce_v2", "none", "native_infiniband"] = "none"
    routing_scope: str | None = None
    qos_profile_id: str | None = None
    @model_validator(mode="after")
    def compatible_protocol(self):
        if self.technology == FabricTechnology.INFINIBAND and self.rdma_protocol == "roce_v2":
            raise ValueError("RoCEv2 is an Ethernet transport")
        if self.technology == FabricTechnology.ETHERNET and self.rdma_protocol == "native_infiniband":
            raise ValueError("Native InfiniBand is not Ethernet")
        return self
class TrafficClass(Resource):
    dscp_values: list[int] = Field(default_factory=list)
    pfc_enabled: bool | None = None
    ecn_enabled: bool | None = None
class QoSProfile(Resource):
    name: str
    roce_mode: Literal["lossy", "lossless"] | None = None
    traffic_classes: list[TrafficClass] = Field(default_factory=list)
