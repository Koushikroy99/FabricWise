"""Supported exposure findings and bounded hypothetical failure probes."""
from collections import Counter
from typing import Literal

from fabricwise.graph import analyze_failure
from fabricwise.graph.results import GraphStatus
from fabricwise.models.enums import ResultStatus as S
from fabricwise.models.workload import Classification

from .results import InfrastructureRisk, RiskPolicy
from .summary import finding_id


def risk_findings(ctx, allocation, policy: RiskPolicy, *, unknown_scope: bool = False):
    from fabricwise.checks import finding
    from fabricwise.models.assessment import Finding

    findings, impacts = [], []
    kinds = {}

    def add(kind, subject, resources, explanation):
        key = f"cross.risk.{kind}:{subject}"
        if key in kinds:
            return
        kinds[key] = kind
        blocking = kind in policy.blocking_kinds
        findings.append(Finding(rule_id="FW-X-RISK-001", requirement_id=key,
                                status=S.FAIL if blocking else S.WARNING,
                                severity="error" if blocking else "warning",
                                classification=Classification.MANDATORY if blocking else Classification.ADVISORY,
                                resource_ids=sorted(set(resources)), evidence_ids=[], explanation=explanation,
                                evaluated_at=ctx.evaluated_at,
                                limitations=["Hypothetical infrastructure exposure, not an observed or predicted outage."]))

    racks: dict[str, list[str]] = {}
    for node in ctx.snapshot.nodes:
        if node.id in allocation.node_ids and node.rack_id:
            racks.setdefault(node.rack_id, []).append(node.id)
    for rack, nodes in sorted(racks.items()):
        if len(nodes) > 1:
            add("shared_rack", rack, [rack, *nodes], "Multiple selected nodes share an explicitly declared rack.")
    # Domain exposure may be on selected resources themselves, or on paths for a given pair.
    selected = set(allocation.node_ids + allocation.gpu_ids + allocation.nic_ids)
    domain_index = ctx.graph.domains
    for domain, members in sorted(domain_index.members.items()):
        if domain not in domain_index.unresolved and any(len(set(ids) & members) > 1
                for ids in (allocation.node_ids, allocation.gpu_ids, allocation.nic_ids)):
            add("shared_failure_domain", domain, [domain, *sorted(selected & members)],
                "Multiple selected resources of the same type share this declared failure domain.")
    probes: list[tuple[str, str, Literal["failure_domain", "switch", "nic", "link"], str]] = []
    for conn in ctx.connectivity:
        if conn.status != GraphStatus.MODELED_CONNECTED:
            continue
        paths = conn.paths
        coverage = Counter(d for p in paths for d in p.failure_domain_ids if d not in domain_index.unresolved)
        switches = Counter(s for p in paths for s in p.switch_ids)
        links = Counter(link for p in paths for link in p.link_ids)
        for kind, counts in (("shared_failure_domain", coverage), ("shared_switch", switches), ("shared_link", links)):
            for resource, count in sorted(counts.items()):
                if count > 1:
                    add(kind, f"{conn.source}:{conn.destination}:{resource}",
                        [conn.source, conn.destination, resource],
                        f"{count} sampled modeled paths share {resource}; not proof every path depends on it.")
        nics = Counter(n for p in paths for n in p.adapter_ids)
        probe_groups: tuple[tuple[Literal["failure_domain", "switch", "nic", "link"], Counter[str]], ...] = (("failure_domain", coverage), ("switch", switches), ("nic", nics), ("link", links))
        for ftype, counts in probe_groups:
            for resource in sorted(counts, key=lambda k: (-counts[k], k)):
                probes.append((conn.source, conn.destination, ftype, resource))
    # Deterministically prioritize explicit shared domains and bounded probes.
    probes = sorted(set(probes), key=lambda x: ({"failure_domain":0, "switch":1, "nic":2, "link":3}[x[2]], x))
    net = ctx.policy.workload.network
    diversity = net.path_diversity if net.path_diversity in ("link", "switch", "failure_domain") else "link"
    for source, destination, ftype, resource in probes[:policy.max_failure_probes]:
        impact = analyze_failure(ctx.graph, ftype, resource, source, destination, as_of=ctx.evaluated_at,
                                 assume_switch_forwarding=ctx.scope.assume_switch_forwarding,
                                 minimum_independent_paths=net.min_independent_paths or 2, path_diversity=diversity)
        impacts.append(impact)
        # Incomplete fabric scope cannot establish absence of an alternative route.
        if unknown_scope or ctx.graph.physical.number_of_nodes() == 0:
            continue
        if impact.before.status == GraphStatus.MODELED_CONNECTED and impact.after.status == GraphStatus.MODELED_DISCONNECTED:
            add("single_point_of_failure", f"{source}:{destination}:{resource}",
                [source, destination, resource, *impact.affected_endpoint_ids],
                "Hypothetical removal disconnects the selected pair within the scoped model.")
        elif (impact.after.status == GraphStatus.MODELED_CONNECTED and impact.redundancy_before.count_is_exact
              and impact.redundancy_after.count_is_exact and
              impact.redundancy_before.independent_path_count > impact.redundancy_after.independent_path_count):
            add("reduced_redundancy", f"{source}:{destination}:{resource}", [source, destination, resource],
                f"Hypothetical removal reduces exact modeled redundancy from {impact.redundancy_before.independent_path_count} "
                f"to {impact.redundancy_after.independent_path_count}; a modeled path remains.")
    truncated = len(probes) > policy.max_failure_probes
    paths = [p for conn in ctx.connectivity for p in conn.paths]
    uncovered = sorted({r for p in paths for r in p.uncovered_resource_ids})
    if uncovered:
        findings.append(finding(ctx, "FW-X-RISK-002", "cross.failure_domain_coverage", S.UNKNOWN,
                                "Sampled path components lack complete declared failure-domain coverage.",
                                resources=uncovered, default=Classification.ADVISORY))
    # An explicit blocking risk policy cannot be silently cleared by an incomplete
    # probe or missing coverage of the particular kind being blocked.
    blocking = set(policy.blocking_kinds)
    incomplete = (
        (bool(blocking & {"single_point_of_failure", "reduced_redundancy"}) and
         (truncated or unknown_scope or any(r.status != GraphStatus.MODELED_CONNECTED or r.paths_truncated
                                            for r in ctx.connectivity) or bool(uncovered) or not ctx.connectivity
          or any(i.after.status == GraphStatus.OPERATIONAL_UNKNOWN or
                 (i.after.status == GraphStatus.MODELED_CONNECTED and not i.redundancy_after.count_is_exact) for i in impacts))) or
        (bool(blocking & {"shared_failure_domain", "shared_switch", "shared_link"}) and
         (not paths or unknown_scope or any(r.paths_truncated for r in ctx.connectivity))) or
        ("shared_failure_domain" in blocking and bool(uncovered)) or
        ("shared_rack" in blocking and any(n.id in allocation.node_ids and not n.rack_id for n in ctx.snapshot.nodes))
    )
    if incomplete:
        findings.append(finding(ctx, "FW-X-RISK-002", "cross.blocking_risk_coverage", S.UNKNOWN,
                                "Blocking risk coverage is incomplete; no absence-of-risk claim is made.",
                                resources=allocation.node_ids + allocation.nic_ids))
    return findings, impacts, kinds, truncated


def identify_risks(findings, hypothetical_kinds, evidence_report=None):
    risks = []
    for f in sorted(findings, key=finding_id):
        if f.status == S.PASS:
            continue
        fid = finding_id(f)
        hypothetical = fid in hypothetical_kinds
        semantics: Literal["HYPOTHETICAL", "EVIDENCE_GAP", "SUPPORTED_FINDING"] = "HYPOTHETICAL" if hypothetical else "EVIDENCE_GAP" if f.status == S.UNKNOWN else "SUPPORTED_FINDING"
        risks.append(InfrastructureRisk(id=f"risk:{fid}", kind=hypothetical_kinds.get(fid, fid),
                                        semantics=semantics, finding_ids=[fid], resource_ids=f.resource_ids,
                                        evidence_ids=f.evidence_ids, explanation=f.explanation))
    by_id = {finding_id(f): f for f in findings}
    if evidence_report is not None:
        for claim in evidence_report.results:
            if claim.status.value == "CONSISTENT":
                continue
            kind = {"STALE": "stale_evidence", "MISSING": "missing_evidence",
                    "CONFLICTING": "conflicting_evidence", "INSUFFICIENT": "insufficient_evidence"}[claim.status.value]
            fid = "evidence.conflicts" if kind == "conflicting_evidence" else "evidence.freshness"
            if fid not in by_id or by_id[fid].status == S.PASS:
                continue
            risks.append(InfrastructureRisk(id=f"risk:{kind}:{claim.resource_id}:{claim.attribute}", kind=kind,
                                           semantics="EVIDENCE_GAP", finding_ids=[fid], resource_ids=[claim.resource_id],
                                           evidence_ids=sorted(set(claim.applicable_evidence_ids + claim.excluded_evidence_ids)),
                                           explanation=claim.explanation))
    return sorted(risks, key=lambda r: r.id)
