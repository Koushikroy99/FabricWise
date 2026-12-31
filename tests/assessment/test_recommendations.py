from fabricwise.assessment.recommendations import recommendations


def test_deterministic_and_prioritized(assets,run):
    assets[0].gpus[0].memory_bytes=0
    result=run()
    recs=result.recommendations
    assert recs==recommendations(list(reversed(result.policy_findings+result.cross_layer_findings)))
    assert [r.priority for r in recs]==sorted(r.priority for r in recs)
    assert recs[0].finding_id=="compute.memory_capacity"
    assert any("operational" in r.action for r in recs if r.finding_id=="network.operational_connectivity")
