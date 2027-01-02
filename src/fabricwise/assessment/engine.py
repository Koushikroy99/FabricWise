"""Read-only M5 orchestration around the existing policy/evidence/graph engines."""
from dataclasses import dataclass, replace
from datetime import datetime

from fabricwise.evidence.freshness import utc_time
from fabricwise.graph import build_graph
from fabricwise.graph.results import analysis_id
from fabricwise.models.evidence import Evidence
from fabricwise.models.snapshot import InfrastructureSnapshot
from fabricwise.models.workload import WorkloadPolicy
from fabricwise.policies import build_context, evaluate_context
from fabricwise.policies.context import EvaluationContext
from fabricwise.policies.loader import validate_policy

from .allocation import CandidateAllocation, validate_allocation
from .correlation import (
    CandidateNetwork,
    candidate_network,
    correlate,
    query_network,
    scope_from_witnesses,
)
from .recommendations import recommendations
from .results import CrossLayerAssessment, RiskPolicy
from .risk import identify_risks, risk_findings
from .summary import summarize


@dataclass(frozen=True)
class PreparedAssessment:
    allocation: CandidateAllocation
    context: EvaluationContext
    network: CandidateNetwork
    risk_policy: RiskPolicy


def prepare_assessment(snapshot: InfrastructureSnapshot, policy: WorkloadPolicy, records: list[Evidence],
                       allocation: CandidateAllocation, *, as_of: datetime,
                       risk_policy: RiskPolicy | None = None) -> PreparedAssessment:
    stamp = utc_time(as_of)
    policy = validate_policy(policy)
    a = validate_allocation(snapshot, allocation, workload_id=policy.workload.id)
    q = policy.workload.qualification
    if q is not None and q.test_scope is not None and q.test_scope != f"workload:{policy.workload.id}:candidate:{a.id}":
        raise ValueError("Qualification test scope does not match allocation")
    risk = RiskPolicy.model_validate((risk_policy or RiskPolicy()).model_dump(mode="python"))
    # Structural graph witnesses establish relevant evidence requests. No hidden
    # operational-status filtering of the declared topology.
    graph = build_graph(snapshot)
    scoped = candidate_network(graph, a)
    conns, reds = query_network(scoped, a, policy, stamp)
    scope = scope_from_witnesses(graph, scoped, a, policy, conns, reds)
    ctx = build_context(snapshot, policy, records, as_of=stamp,
                        scope=scope.model_copy(update={"endpoints": []}))
    network = candidate_network(ctx.graph, a)
    if ctx.graph.evidence_report is not None:
        conns, reds = query_network(network, a, policy, stamp)
    ctx = replace(ctx, scope=scope, graph=network.graph, connectivity=conns, redundancy=reds)
    return PreparedAssessment(a, ctx, network, risk)


def correlate_assessment(prepared: PreparedAssessment):
    ctx = prepared.context
    cross = correlate(ctx, prepared.allocation, prepared.network)
    risk_checks, impacts, kinds, truncated = risk_findings(ctx, prepared.allocation, prepared.risk_policy,
                                                        unknown_scope=prepared.network.unknown_scope)
    return cross + risk_checks, impacts, kinds, truncated


def finish_assessment(prepared: PreparedAssessment, policy_result, correlation) -> CrossLayerAssessment:
    cross, impacts, kinds, truncated = correlation
    a, ctx = prepared.allocation, prepared.context
    findings = policy_result.findings + cross
    overall, counts, fails, unknowns = summarize(findings)
    limitations = set(policy_result.limitations)
    limitations.update(item for f in cross for item in f.limitations)
    limitations.update(["A READY result supports only the explicitly classified mandatory requirements; not a running-job guarantee.",
                        "Failure probes are bounded and hypothetical; absence of an identified risk is not proof of independence.",
                        "Negotiated speed covers selected NIC ports and bounded modeled path witnesses, not routing behavior.",
                        "Candidate selection overrides legacy policy resource scope; forwarding assumption is preserved."])
    if truncated:
        limitations.add("Some candidate failure probes were omitted by the explicit probe budget.")
    if prepared.network.unknown_scope:
        limitations.add("Some fabric membership is unknown; negative scoped path conclusions may be inconclusive.")
    # Identity binds complete effective inputs/results, not wall time or benchmark timings.
    identity = analysis_id("assessment", a.model_dump(mode="json"), ctx.policy.model_dump(mode="json"),
                           ctx.evaluated_at, prepared.risk_policy.model_dump(mode="json"),
                           policy_result.model_dump(mode="json"), [f.model_dump(mode="json") for f in cross])
    return CrossLayerAssessment(
        assessment_id=identity, workload_id=a.workload_id, candidate_allocation_id=a.id, allocation=a,
        evaluated_at=ctx.evaluated_at, overall_readiness=overall, summary_counts=counts,
        mandatory_failure_ids=fails, mandatory_unknown_ids=unknowns,
        policy_findings=policy_result.findings, cross_layer_findings=cross,
        infrastructure_risks=identify_risks(findings, kinds, policy_result.evidence_report), recommendations=recommendations(findings),
        supporting_evidence_ids=sorted({eid for f in findings for eid in f.evidence_ids} |
                                       {eid for impact in impacts for eid in impact.supporting_evidence_ids}),
        affected_resource_ids=sorted({rid for f in findings if f.status.value != "PASS" for rid in f.resource_ids}),
        assumptions=sorted(set(policy_result.assumptions) | {x for f in cross for x in f.assumptions}),
        limitations=sorted(limitations), policy_result=policy_result, risk_policy=prepared.risk_policy,
        failure_impacts=impacts, scoped_port_ids=ctx.scope.port_ids, scoped_link_ids=ctx.scope.link_ids)


def assess(snapshot: InfrastructureSnapshot, policy: WorkloadPolicy, records: list[Evidence],
           allocation: CandidateAllocation, *, as_of: datetime, risk_policy: RiskPolicy | None = None) -> CrossLayerAssessment:
    prepared = prepare_assessment(snapshot, policy, records, allocation, as_of=as_of, risk_policy=risk_policy)
    policy_result = evaluate_context(prepared.context)
    return finish_assessment(prepared, policy_result, correlate_assessment(prepared))


def load_assessment_request(path):
    """Load a standalone bounded YAML/JSON assessment request."""
    from fabricwise.adapters.file_import import read_document

    from .results import AssessmentRequest

    return AssessmentRequest.model_validate(read_document(path))
