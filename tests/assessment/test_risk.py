from fabricwise.assessment import RiskPolicy
from fabricwise.models.failure_domain import FailureDomain


def shared(assets):
    assets[0].failure_domains.append(FailureDomain(id="power-shared",kind="power",member_ids=["spine-0","spine-1"]))


def test_shared_domain_warning(assets,run):
    shared(assets)
    r=run()
    assert any(x.kind=="shared_failure_domain" and x.semantics=="HYPOTHETICAL" for x in r.infrastructure_risks)
    assert not any("shared_failure_domain" in f for f in r.mandatory_failure_ids)


def test_explicit_blocking_risk(assets,run):
    shared(assets)
    r=run(RiskPolicy(blocking_kinds=["shared_failure_domain"],max_failure_probes=0))
    assert r.overall_readiness=="NOT_READY"
    assert any("shared_failure_domain" in f for f in r.mandatory_failure_ids)


def test_single_point_probe(assets,run):
    shared(assets)
    r=run(RiskPolicy(max_failure_probes=12))
    assert any(i.failed_resource_id=="power-shared" and i.after.status=="MODELED_DISCONNECTED" for i in r.failure_impacts)
    assert any(x.kind=="single_point_of_failure" for x in r.infrastructure_risks)


def test_reduced_not_complete_loss(run):
    r=run(RiskPolicy(max_failure_probes=12))
    assert any(x.kind=="reduced_redundancy" for x in r.infrastructure_risks)
    assert all(i.after.status!="MODELED_DISCONNECTED" for i in r.failure_impacts)


def test_risk_links(run):
    r=run()
    ids={f.requirement_id for f in r.policy_findings+r.cross_layer_findings}
    assert all(set(x.finding_ids)<=ids for x in r.infrastructure_risks)


def test_blocking_budget_unknown(run):
    r=run(RiskPolicy(blocking_kinds=["single_point_of_failure"],max_failure_probes=0))
    assert "cross.blocking_risk_coverage" in r.mandatory_unknown_ids
