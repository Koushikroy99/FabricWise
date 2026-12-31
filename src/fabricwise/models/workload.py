from enum import StrEnum
from typing import Literal

from pydantic import Field, model_validator

from .common import Resource, StrictModel
from .enums import EvidenceType


class Classification(StrEnum):
    MANDATORY = "MANDATORY"
    ADVISORY = "ADVISORY"


class EndpointPair(StrictModel):
    source: str = Field(min_length=1)
    destination: str = Field(min_length=1)

    @model_validator(mode="after")
    def distinct(self):
        if self.source == self.destination:
            raise ValueError("Endpoint pair must be distinct")
        return self


class AssessmentScope(StrictModel):
    node_ids: list[str] | None = None
    gpu_ids: list[str] | None = None
    port_ids: list[str] = Field(default_factory=list)
    link_ids: list[str] = Field(default_factory=list)
    adapter_ids: list[str] = Field(default_factory=list)
    fabric_ids: list[str] = Field(default_factory=list)
    endpoints: list[EndpointPair] = Field(default_factory=list, max_length=64)
    assume_switch_forwarding: bool = False

    @model_validator(mode="after")
    def validate_scope(self):
        for key in ("node_ids", "gpu_ids", "port_ids", "link_ids", "adapter_ids", "fabric_ids"):
            ids = getattr(self, key)
            if ids is not None and (len(set(ids)) != len(ids) or any(not i.strip() or i != i.strip() for i in ids)):
                raise ValueError(f"{key} must contain unique, nonblank, trimmed IDs")
        pairs = [tuple(sorted((p.source, p.destination))) for p in self.endpoints]
        if len(set(pairs)) != len(pairs):
            raise ValueError("Duplicate endpoint pair")
        return self


class TrafficClassRequirement(StrictModel):
    dscp_values: list[int] = Field(min_length=1)
    pfc_enabled: bool | None = None
    ecn_enabled: bool | None = None

    @model_validator(mode="after")
    def validate_dscp(self):
        if len(set(self.dscp_values)) != len(self.dscp_values) or any(not 0 <= v <= 63 for v in self.dscp_values):
            raise ValueError("DSCP values must be unique and in 0..63")
        return self


class QoSRequirement(StrictModel):
    roce_mode: Literal["lossy", "lossless"] | None = None
    traffic_classes: list[TrafficClassRequirement] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_classes(self):
        values = [v for cls in self.traffic_classes for v in cls.dscp_values]
        if len(set(values)) != len(values):
            raise ValueError("Policy traffic classes must not overlap")
        if self.roce_mode is None and not self.traffic_classes:
            raise ValueError("QoS requirement must specify mode or traffic classes")
        return self


class ComputeRequirements(StrictModel):
    required_gpu_count: int = Field(ge=0, strict=True)
    min_gpu_memory_bytes: int | None = Field(default=None, ge=0, strict=True)
class RoCEv2Requirements(StrictModel):
    dscp: int = Field(ge=0, le=63, strict=True)
    priority: int = Field(ge=0, le=7, strict=True)
    pfc_enabled: bool = Field(strict=True)
    ecn_enabled: bool = Field(strict=True)
    min_mtu_bytes: int = Field(gt=0, strict=True)
    max_age_seconds: int = Field(gt=0, strict=True)


class InfiniBandRequirements(StrictModel):
    min_active_mtu_bytes: int = Field(gt=0, strict=True)
    require_subnet_manager: bool = Field(default=True, strict=True)
    max_age_seconds: int = Field(gt=0, strict=True)


class CongestionRequirements(StrictModel):
    require_dcqcn: bool = Field(default=True, strict=True)
    max_ecn_marked_per_second: int | None = Field(default=None, ge=0, strict=True)
    max_cnp_ignored_per_second: int | None = Field(default=None, ge=0, strict=True)
    max_rx_drops_per_second: int | None = Field(default=None, ge=0, strict=True)
    max_cnp_sent_per_second: int | None = Field(default=None, ge=0, strict=True)
    max_cnp_handled_per_second: int | None = Field(default=None, ge=0, strict=True)
    max_age_seconds: int = Field(gt=0, strict=True)

    @model_validator(mode="after")
    def nonempty(self):
        if not self.require_dcqcn and all(v is None for k, v in self.model_dump().items() if k.startswith("max_") and k != "max_age_seconds"):
            raise ValueError("Congestion policy must specify DCQCN or a counter threshold")
        return self


class NetworkRequirements(StrictModel):
    rdma_required: bool = False
    allowed_fabrics: list[str] = Field(default_factory=list)
    required_rdma_protocols: list[str] = Field(default_factory=list)
    min_link_speed_bps: int | None = Field(default=None, ge=0, strict=True)
    min_independent_paths: int | None = Field(default=None, ge=1, strict=True)
    path_diversity: Literal["link", "switch", "node", "failure_domain"] | None = None
    qos: QoSRequirement | None = None
    roce_v2: RoCEv2Requirements | None = None
    infiniband: InfiniBandRequirements | None = None
    congestion: CongestionRequirements | None = None

    @model_validator(mode="after")
    def single_transport_scope(self):
        if self.roce_v2 is not None and self.infiniband is not None:
            raise ValueError("Assess RoCEv2 and InfiniBand in separate transport-scoped requests")
        if self.congestion is not None and self.roce_v2 is None:
            raise ValueError("Congestion requirements require a RoCEv2 policy")
        return self
class EvidenceRequirement(StrictModel):
    required_type: EvidenceType
    max_age_seconds: int | None = Field(default=None, ge=0, strict=True)
    allowed_source_ids: list[str] | None = None
    measurement_method: str | None = None
    measurement_scope: str | None = None

    @model_validator(mode="after")
    def validate_context(self):
        for value in [self.measurement_method, self.measurement_scope, *(self.allowed_source_ids or [])]:
            if value is not None and (not value.strip() or value != value.strip()):
                raise ValueError("Policy context and source IDs must be nonblank and trimmed")
        return self
class WorkloadProfile(Resource):
    name: str
    type: str
    compute: ComputeRequirements
    network: NetworkRequirements
    evidence_requirements: dict[str, EvidenceRequirement] = Field(default_factory=dict)
    scope: AssessmentScope = Field(default_factory=AssessmentScope)
    classifications: dict[str, Classification] = Field(default_factory=dict)
class WorkloadPolicy(StrictModel):
    schema_version: Literal["0.2"]
    workload: WorkloadProfile
