"""Detached per-evaluation context. Existing engines retain decision ownership."""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from fabricwise.checks import affinity, congestion, qualification
from fabricwise.checks.transport import evidence_requirements
from fabricwise.evidence import (
    ClaimRequest,
    ResolutionReport,
    ResolutionResult,
    resolve_evidence,
)
from fabricwise.evidence.consistency import canonical_attribute, semantic_spec
from fabricwise.evidence.freshness import utc_time
from fabricwise.graph import (
    InfrastructureGraph,
    analyze_connectivity,
    analyze_policy_redundancy,
    build_graph,
)
from fabricwise.graph.results import ConnectivityResult, RedundancyResult
from fabricwise.models.evidence import Evidence
from fabricwise.models.snapshot import InfrastructureSnapshot
from fabricwise.models.workload import (
    AssessmentScope,
    EvidenceRequirement,
    WorkloadPolicy,
)


@dataclass(frozen=True)
class EvaluationContext:
    snapshot: InfrastructureSnapshot
    policy: WorkloadPolicy
    scope: AssessmentScope
    evaluated_at: datetime
    evidence_report: ResolutionReport
    graph: InfrastructureGraph
    selected: dict[str, tuple[str, ...]]
    invalid: dict[str, tuple[str, ...]]
    requirements: dict[str, EvidenceRequirement]
    claims: dict[tuple[str, str], ResolutionResult]
    values: dict[str, Decimal | str | None]
    connectivity: tuple[ConnectivityResult, ...]
    redundancy: tuple[RedundancyResult, ...]

    def claim(self, resource_id: str, attribute: str) -> ResolutionResult | None:
        return self.claims.get((resource_id, attribute))

    def value(self, resource_id: str, attribute: str, *, observed: bool = False):
        claim = self.claim(resource_id, attribute)
        if claim is None or claim.status.value != "CONSISTENT" or not claim.applicable_evidence_ids:
            return None
        if observed and claim.requirement.required_type.value != "observed":
            return None
        return self.values[claim.applicable_evidence_ids[0]]

    def evidence_ids(self, resource_ids, attribute):
        return sorted({eid for resource in resource_ids if (claim := self.claim(resource, attribute))
                       for eid in claim.applicable_evidence_ids + claim.excluded_evidence_ids})


def build_context(snapshot: InfrastructureSnapshot, policy: WorkloadPolicy, records: list[Evidence], *,
                  as_of: datetime, scope: AssessmentScope | None = None) -> EvaluationContext:
    stamp = utc_time(as_of)
    snapshot = InfrastructureSnapshot.model_validate(snapshot.model_dump(mode="python"))
    policy = WorkloadPolicy.model_validate(policy.model_dump(mode="python"))
    scope = AssessmentScope.model_validate((scope or policy.workload.scope).model_dump(mode="python"))
    selected, invalid = {}, {}

    def select(section, ids, allowed=None):
        inventory = {r.id for r in getattr(snapshot, section)}
        allowed = inventory if allowed is None else allowed
        requested = allowed if ids is None else set(ids)
        selected[section] = tuple(sorted(requested & allowed))
        invalid[section] = tuple(sorted(requested - allowed))

    select("nodes", scope.node_ids)
    select("gpus", scope.gpu_ids, {g.id for g in snapshot.gpus if g.node_id in selected["nodes"]})
    if invalid["nodes"]:
        invalid["gpus"] = tuple(sorted(set(invalid["gpus"] + invalid["nodes"])))
    select("network_ports", scope.port_ids, {p.id for p in snapshot.network_ports if p.port_kind == "physical"})
    select("network_links", scope.link_ids)
    select("network_adapters", scope.adapter_ids,
           {a.id for a in snapshot.network_adapters if a.node_id in selected["nodes"]})
    select("fabrics", scope.fabric_ids)
    host_ports = {p.id for p in snapshot.network_ports if p.owner_type == "network_adapter"
                  and p.owner_id in selected["network_adapters"]}
    selected["host_network_ports"] = tuple(sorted(set(selected["network_ports"]) & host_ports))
    invalid["host_network_ports"] = invalid["network_ports"]
    requirements = {}
    for attribute, req in sorted(policy.workload.evidence_requirements.items()):
        canonical = canonical_attribute(attribute)
        if canonical in requirements:
            raise ValueError(f"Duplicate semantic evidence requirement: {canonical}")
        requirements[canonical] = req
    for attribute, required in {**evidence_requirements(policy.workload.network),
                                **congestion.evidence_requirements(policy.workload.network),
                                **affinity.evidence_requirements(policy.workload.network),
                                **qualification.evidence_requirements(policy.workload)}.items():
        if attribute in requirements:
            explicit = requirements[attribute]
            if (explicit.required_type != required.required_type
                    or explicit.max_age_seconds is None
                    or required.max_age_seconds is None
                    or explicit.max_age_seconds > required.max_age_seconds
                    or explicit.measurement_scope != required.measurement_scope
                    or (required.measurement_method is not None and explicit.measurement_method != required.measurement_method)):
                raise ValueError(f"Evidence requirement for {attribute} weakens or changes dedicated policy")
        else:
            requirements[attribute] = required
    requests = []
    for attr, req in requirements.items():
        try:
            spec = semantic_spec(attr)
        except ValueError:
            continue  # evidence rules retain an explicit UNKNOWN for unsupported claims
        for section in spec.resource_sections:
            if (section == "network_ports" and attr in congestion.HOST_ATTRIBUTES
                    and policy.workload.network.congestion is not None):
                section = "host_network_ports"
            for resource_id in sorted(set(selected.get(section, ()) + invalid.get(section, ()))):
                requests.append(ClaimRequest(resource_id=resource_id, attribute=attr, requirement=req))
    report = resolve_evidence(snapshot, records, requests, as_of=stamp)
    claims = {(r.resource_id, r.attribute): r for r in report.results}
    values: dict[str, Decimal | str | None] = {p.original.id: p.normalized_value for p in report.provenance}
    state = requirements.get("link_operational_status")
    graph = build_graph(snapshot, evidence=records, as_of=stamp, status_requirement=state) if (
        state is not None and state.required_type.value == "observed") else build_graph(snapshot)
    pairs = sorted(scope.endpoints, key=lambda p: (p.source, p.destination))
    connectivity = tuple(analyze_connectivity(graph, p.source, p.destination, as_of=stamp, assume_switch_forwarding=scope.assume_switch_forwarding) for p in pairs)
    net = policy.workload.network
    redundancy = tuple(analyze_policy_redundancy(graph, p.source, p.destination, net, as_of=stamp, assume_switch_forwarding=scope.assume_switch_forwarding) for p in pairs) if (
        net.min_independent_paths is not None and net.path_diversity in ("link", "switch", "failure_domain")) else ()
    return EvaluationContext(snapshot, policy, scope, stamp, report, graph, selected, invalid,
                             requirements, claims, values, connectivity, redundancy)
