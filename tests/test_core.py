import pytest

from fabricwise.core import evaluate


def test_pass_fail_unknown():
    cluster = {"apiVersion": "fabricwise/v1alpha1", "nodes": [
        {"id": "a", "gpu_count": 8}, {"id": "b", "gpu_count": 4}, {"id": "c"}]}
    result = evaluate(cluster, {"min_gpus_per_node": 8})
    assert [f["status"] for f in result["findings"]] == ["PASS", "FAIL", "UNKNOWN"]
    assert result["overall"] == "FAIL"


def test_empty_is_unknown():
    result = evaluate({"apiVersion": "fabricwise/v1alpha1", "nodes": []}, {"min_gpus_per_node": 8})
    assert result["overall"] == "UNKNOWN"


def test_bad_schema_rejected():
    with pytest.raises(ValueError):
        evaluate({"nodes": []}, {"min_gpus_per_node": 8})
