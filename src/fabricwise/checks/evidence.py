"""Map resolver judgments without repeating freshness or comparison logic."""
from fabricwise.checks import combine, finding
from fabricwise.checks.qualification import METRICS
from fabricwise.models.enums import ResultStatus as S


def _evaluate(ctx, conflict):
    requirements = {attr: req for attr, req in ctx.requirements.items()
                    if (attr != "device_numa_node" and attr not in METRICS) or attr in ctx.policy.workload.evidence_requirements}
    if not requirements:
        return []
    rows = [r for r in ctx.evidence_report.results if r.attribute in requirements]
    states = []
    notes = []
    for attribute in sorted(requirements):
        matches = [r for r in rows if r.attribute == attribute]
        if not matches:
            states.append(S.UNKNOWN)
            notes.append(f"{attribute}: unsupported or no scoped resources")
        for row in matches:
            accepted = ("CONSISTENT",) if conflict else ("CONSISTENT", "CONFLICTING")
            states.append(S.PASS if row.status.value in accepted else S.UNKNOWN)
            notes.append(f"{row.resource_id}/{row.attribute}: {row.status.value}; "
                         f"excluded={row.exclusion_reasons}; conflicts={row.conflicting_evidence_ids}")
    return [finding(ctx, "FW-EVID-002" if conflict else "FW-EVID-001",
                    "evidence.conflicts" if conflict else "evidence.freshness", combine(states),
                    "; ".join(notes), resources=[r.resource_id for r in rows],
                    evidence=[eid for r in rows for eid in r.applicable_evidence_ids + r.excluded_evidence_ids],
                    limitations=["Freshness is not agreement; agreement is not hardware correctness."])]


def freshness(ctx):
    return _evaluate(ctx, False)


def conflicts(ctx):
    return _evaluate(ctx, True)
