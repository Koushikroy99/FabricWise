import pytest

from fabricwise.adapters.privacy import SensitiveInputError, reject_credentials


@pytest.mark.parametrize("value", [
    {"apiKey": "fake-not-real"}, {"nested": [{"private_key": "dummy"}]},
    {"hostname": "password=example-only"}, {"uri": "https://user:pass@example.invalid"},
    {"text": "-----BEGIN OPENSSH PRIVATE KEY-----"},
])
def test_reject_secret_material(value):
    with pytest.raises(SensitiveInputError, match="Possible credential material"):
        reject_credentials(value)


def test_normal_infrastructure_metadata_allowed():
    reject_credentials({"hostname": "spine-01", "source_id": "switch-metrics", "value": 200, "api_key": None})
