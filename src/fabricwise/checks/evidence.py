"""Map resolver judgments without repeating freshness or comparison logic."""
from fabricwise.checks import combine, finding
from fabricwise.models.enums import ResultStatus as S


def _evaluate(ctx, conflict):
    if not ctx.requirements:
        return []
    rows = ctx.evidence_report.results
    states = []
    notes = []
    for attribute in sorted(ctx.requirements):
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
