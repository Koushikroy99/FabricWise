import pytest

from fabricwise.models.network import QoSProfile


@pytest.mark.parametrize("mode,pfc", [("lossy", False), ("lossless", True)])
@pytest.mark.parametrize("case,expected", [("match", "PASS"), ("mismatch", "FAIL"), ("missing", "UNKNOWN")])
def test_qos(policy_snapshot, policy_data, run_policy, mode, pfc, case, expected):
    policy_data["workload"]["network"]["qos"] = {"roce_mode": mode, "traffic_classes": [
        {"dscp_values": [26], "pfc_enabled": pfc, "ecn_enabled": True}]}
    policy_snapshot.qos_profiles.append(QoSProfile.model_validate({"id": "qos", "name": "synthetic",
        "roce_mode": mode, "traffic_classes": [{"id": "tc", "dscp_values": [26],
            "pfc_enabled": not pfc if case == "mismatch" else pfc, "ecn_enabled": None if case == "missing" else True}]}))
    policy_snapshot.fabrics[0].qos_profile_id = "qos"
    assert run_policy()[0]["network.qos"].status == expected


def test_missing_profile(policy_data, run_policy):
    policy_data["workload"]["network"]["qos"] = {"roce_mode": "lossy"}
    assert run_policy()[0]["network.qos"].status == "UNKNOWN"
