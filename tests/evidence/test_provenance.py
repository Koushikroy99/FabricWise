import json

import pytest

from fabricwise.adapters.file_import import load_evidence
from fabricwise.evidence import resolve_evidence
from fabricwise.evidence.provenance import unique_records


def test_provenance_and_no_mutation(snapshot, as_of, make_record, make_request):
    record = make_record(source_record_id="source-1")
    original = record.model_dump_json()
    report = resolve_evidence(snapshot, [record], [make_request()], as_of=as_of)
    proof = report.provenance[0]
    assert proof.original.model_dump_json() == original
    assert proof.normalized_value == 200000000000
    assert proof.normalized_unit == "bits/sec"
    proof.original.value = 42
    assert record.model_dump_json() == original


def test_exact_duplicate_and_conflicting_id(make_record):
    record = make_record()
    assert len(unique_records([record, record])) == 1
    with pytest.raises(ValueError, match="Conflicting reuse"):
        unique_records([record, make_record(value=100)])


def test_json_import_roundtrip(tmp_path, make_record):
    path = tmp_path / "example.json"
    record = make_record()
    path.write_text(json.dumps({"evidence": [record.model_dump(mode="json")]}))
    assert load_evidence(path) == [record]


@pytest.mark.parametrize("contents,extension", [
    ('{"evidence":[],"evidence":[]}', "json"),
    ("evidence: []\nevidence: []", "yaml"),
    ("evidence: [", "yaml"),
    ("x: &x []\nevidence: *x", "yaml"),
    ("x: []", "yaml"),
    ('{"evidence":[], "schema_version":"999"}', "json"),
])
def test_invalid_evidence_documents(tmp_path, contents, extension):
    path = tmp_path / f"input.{extension}"
    path.write_text(contents)
    with pytest.raises(ValueError):
        load_evidence(path)


def test_invalid_record_preserved(snapshot, as_of, make_record, make_request):
    record = make_record(unit="unknown")
    report = resolve_evidence(snapshot, [record], [make_request()], as_of=as_of)
    assert report.provenance[0].original.unit == "unknown"
    assert report.provenance[0].normalized_value is None
    assert report.provenance[0].issues


def test_duplicate_ids_across_numeric_types(make_record):
    with pytest.raises(ValueError, match="Conflicting reuse"):
        unique_records([make_record(value=1), make_record(value=True)])


def test_canonical_object_provenance(make_record):
    first = make_record(value={"z": 1, "a": [2]})
    second = make_record(value={"a": [2], "z": 1})
    assert unique_records([first, second])[0].model_dump_json() == unique_records([second, first])[0].model_dump_json()


@pytest.mark.parametrize("value", [float("nan"), {1: "x"}, object()])
def test_non_json_value_rejected(make_record, value):
    with pytest.raises(ValueError):
        make_record(value=value)


def test_ambiguous_yaml_timestamp(tmp_path):
    path = tmp_path / "invalid.yaml"
    path.write_text("""evidence:
  - id: a
    resource_id: nic-port-01
    attribute: negotiated_link_speed
    value: 100
    unit: Gbps
    evidence_type: observed
    source_id: synthetic
    observed_at: 2026-12-30T08:00:00-00:00
    collected_at: 2026-12-30T08:00:00Z
""")
    with pytest.raises(ValueError, match="ambiguous"):
        load_evidence(path)
