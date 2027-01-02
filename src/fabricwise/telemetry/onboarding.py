"""Bounded, repeatable, explicitly mapped ingestion of exported observations."""
import hashlib
import json
from typing import Literal

from pydantic import Field, field_validator, model_validator

from fabricwise.assessment.results import AssessmentRequest
from fabricwise.checks.qualification import METRICS
from fabricwise.evidence.consistency import semantic_spec
from fabricwise.evidence.provenance import normalize_record, unique_records
from fabricwise.models.common import StrictModel
from fabricwise.models.enums import EvidenceType
from fabricwise.models.evidence import Evidence
from fabricwise.models.workload import QualificationRequirements

# Only pre-approved counter rates, explicit metric name and units.
COUNTERS = frozenset(("roce_ecn_marked_rate", "roce_cnp_ignored_rate", "roce_cnp_sent_rate",
                      "roce_cnp_handled_rate", "interface_rx_drop_rate", "interface_tx_drop_rate",
                      "ib_xmit_discard_rate", "ib_rcv_error_rate"))


class Mapping(StrictModel):
    alias: str = Field(min_length=1, max_length=128)
    resource_id: str = Field(min_length=1, max_length=256)
    source_id: str = Field(min_length=1, max_length=256)


class Sample(StrictModel):
    mapping: str
    record_id: str = Field(min_length=1, max_length=256)
    attribute: str
    value: int | float | str | None = None
    unit: str
    observed_at: str
    collected_at: str
    method: str
    scope: str
    counter_start: int | None = Field(default=None, ge=0, strict=True)
    counter_end: int | None = Field(default=None, ge=0, strict=True)
    counter_start_at: str | None = None

    @field_validator("value", mode="before")
    @classmethod
    def reject_boolean(cls, value):
        if isinstance(value, bool):
            raise ValueError("Boolean is not a numeric observation")  # noqa: TRY004
        return value


class Packet(StrictModel):
    schema_version: Literal["1.0"]
    synthetic: bool = Field(strict=True)
    mappings: list[Mapping] = Field(min_length=1, max_length=512)
    samples: list[Sample] = Field(max_length=10000)

    @model_validator(mode="after")
    def unique_aliases(self):
        if len({m.alias for m in self.mappings}) != len(self.mappings):
            raise ValueError("Mapping aliases must be unique")
        if len({(m.resource_id, m.source_id) for m in self.mappings}) != len(self.mappings):
            raise ValueError("Resource/source mapping must be unique")
        return self


PRESETS = {
    "gpu-health-v1": {"max_temperature_c", "max_uncorrectable_ecc_total", "max_xid_events"},
    "accelerator-fabric-v1": {"min_pcie_link_width", "min_nic_pcie_link_width",
                             "min_pcie_link_speed_gtps", "min_nic_pcie_link_speed_gtps"},
    "distributed-training-v1": {"min_rdma_bandwidth_bps", "min_nccl_bus_bandwidth_bps"},
    "full-qualification-v1": {v[0] for v in METRICS.values()},
}


def apply_preset(request: AssessmentRequest, name: str, thresholds: dict,
                 classification: Literal["MANDATORY", "ADVISORY"]):
    if name not in PRESETS or classification not in ("MANDATORY", "ADVISORY"):
        raise ValueError("Unknown preset or classification")
    supplied = set(thresholds) - {"max_age_seconds"}
    if not supplied or not supplied <= PRESETS[name]:
        raise ValueError("Provide explicit thresholds supported by the selected preset")
    data = dict(thresholds)
    if supplied & PRESETS["distributed-training-v1"]:
        data["test_scope"] = f"workload:{request.policy.workload.id}:candidate:{request.allocation.id}"
    qualification = QualificationRequirements.model_validate(data)
    request = request.model_copy(deep=True)
    workload = request.policy.workload
    if workload.qualification is not None:
        raise ValueError("Existing qualification policy must be edited explicitly; preset cannot replace it")
    workload.qualification = qualification
    for attr, (field, _, _, _) in METRICS.items():
        if field in supplied:
            from fabricwise.models.workload import Classification
            workload.classifications["qualification." + attr] = Classification(classification)
    return request


def onboard(request: AssessmentRequest, packet: Packet) -> tuple[AssessmentRequest, dict]:
    """Validate all mappings and records before returning a new request; no disk writes."""
    from fabricwise.commands.inputs import timestamp

    if request.synthetic != packet.synthetic:
        raise ValueError("Synthetic and local evidence must not be mixed")
    inventory = {
        r.id: section for section in type(request.snapshot).model_fields
        if section != "failure_domain_coverage" and isinstance((items := getattr(request.snapshot, section)), list)
        for r in items
    }
    aliases = {m.alias: m for m in packet.mappings}
    if any(m.resource_id not in inventory for m in packet.mappings):
        raise ValueError("Mapping points to an unknown snapshot resource")
    result = []
    unavailable = []
    for sample in packet.samples:
        mapping = aliases.get(sample.mapping)
        if mapping is None:
            raise ValueError("Observation has no explicit resource mapping")
        spec = semantic_spec(sample.attribute)
        if inventory[mapping.resource_id] not in spec.resource_sections:
            raise ValueError("Observation is incompatible with mapped resource")
        if spec.attribute in METRICS:
            _, _, section, method = METRICS[spec.attribute]
            scope = (f"workload:{request.policy.workload.id}:candidate:{request.allocation.id}"
                     if section == "nodes" else "host-device-log-window"
                     if spec.attribute == "gpu_xid_events" else "host-device")
            if (sample.method, sample.scope) != (method, scope):
                raise ValueError("Qualification measurement context does not match mapped workload")
            kind = EvidenceType.TESTED if section == "nodes" else EvidenceType.OBSERVED
        else:
            kind = EvidenceType.OBSERVED
        observed = timestamp(sample.observed_at)
        collected = timestamp(sample.collected_at)
        if observed > collected or collected > request.as_of:
            raise ValueError("Observation timestamps exceed assessment time")
        value = sample.value
        if spec.attribute in COUNTERS:
            if sample.method != "counter_delta_rate" or sample.scope != "host-port" or sample.unit != "events/sec":
                raise ValueError("Counter sample requires explicit host-port rate context")
            if value is not None or sample.counter_start is None or sample.counter_end is None or not sample.counter_start_at:
                raise ValueError("Provide both raw counters and the initial sample timestamp, not a precomputed rate")
            elapsed = (observed - timestamp(sample.counter_start_at)).total_seconds()
            if elapsed <= 0 or elapsed > 3600:
                raise ValueError("Counter sample window must be positive and at most one hour")
            if sample.counter_end < sample.counter_start:
                unavailable.append({"record_id": sample.record_id, "reason": "COUNTER_RESET"})
                continue
            value = (sample.counter_end - sample.counter_start) / elapsed
        elif any(v is not None for v in (sample.counter_start, sample.counter_end, sample.counter_start_at)):
            raise ValueError("Counter pair is only supported for allowlisted counter attributes")
        if value is None:
            unavailable.append({"record_id": sample.record_id, "reason": "VALUE_UNAVAILABLE"})
            continue
        identity = hashlib.sha256(json.dumps([mapping.source_id, mapping.resource_id,
                                              sample.record_id, spec.attribute]).encode()).hexdigest()
        record = Evidence(id="import-" + identity, resource_id=mapping.resource_id, source_id=mapping.source_id,
                          source_record_id=sample.record_id, attribute=spec.attribute, value=value, unit=sample.unit,
                          observed_at=observed, collected_at=collected, evidence_type=kind,
                          measurement_method=sample.method, measurement_scope=sample.scope)
        if normalize_record(record).issues:
            raise ValueError("Observation has an invalid value or unit")
        result.append(record)
    merged = unique_records(request.evidence + result)
    enriched = request.model_copy(deep=True, update={"evidence": merged})
    return enriched, {"mapped_resources": len({m.resource_id for m in packet.mappings}),
                      "records_received": len(packet.samples), "accepted": len(result),
                      "new_records": len(merged) - len(request.evidence), "unavailable": unavailable,
                      "total_evidence": len(merged)}
