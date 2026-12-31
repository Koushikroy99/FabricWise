import pytest

from fabricwise.models.workload import WorkloadPolicy
from fabricwise.policies import build_context, evaluate_context


def test_context_detached(policy_snapshot, policy_data, policy_stamp, make_policy_evidence):
    policy = WorkloadPolicy.model_validate(policy_data)
    records = [make_policy_evidence("negotiated_link_speed", 200, unit="Gbps")]
    before = (policy_snapshot.model_dump(), policy.model_dump(), [r.model_dump() for r in records])
    ctx = build_context(policy_snapshot, policy, records, as_of=policy_stamp)
    evaluate_context(ctx)
    assert (policy_snapshot.model_dump(), policy.model_dump(), [r.model_dump() for r in records]) == before
    assert ctx.snapshot is not policy_snapshot and ctx.policy is not policy


def test_explicit_timestamp(policy_snapshot, policy_data, policy_stamp):
    with pytest.raises(ValueError):
        build_context(policy_snapshot, WorkloadPolicy.model_validate(policy_data), [], as_of=policy_stamp.replace(tzinfo=None))


def test_alias_collision(policy_snapshot, policy_data, policy_stamp):
    policy_data["workload"]["evidence_requirements"] = {k: {"required_type": "observed"} for k in
                                                      ("network_link_speed", "negotiated_link_speed")}
    with pytest.raises(ValueError, match="Duplicate semantic"):
        build_context(policy_snapshot, WorkloadPolicy.model_validate(policy_data), [], as_of=policy_stamp)
