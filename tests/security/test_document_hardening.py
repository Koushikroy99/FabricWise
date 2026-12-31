"""Bounded hostile inputs, exercising real parsers and CLI exit codes."""
import json
import os

import pytest

from fabricwise.adapters.file_import import MAX_INPUT_BYTES, read_document
from fabricwise.cli import main


@pytest.mark.parametrize(("suffix", "content"), [
    (".yaml", "root: " + "[" * 70 + "0" + "]" * 70),
    (".json", '{"root":' + "[" * 70 + "0" + "]" * 70 + "}"),
    (".yaml", "root: &x [*x]"),
    (".yaml", "root: !!python/object:builtins.object {}"),
    (".json", '{"x":1,"x":2}'),
    (".yaml", "x: 1\nx: 2"),
    (".json", '{"x":1e9999}'),
    (".yaml", "x: .inf"),
    (".yaml", "x: .nan"),
    (".json", '{"x": "\\ud800"}'),
    (".json", '{"\\udfff": 1}'),
    (".json", '{"x":' + "9" * 200 + "}"),
    (".yaml", "x: !!binary aGVsbG8="),
    (".yaml", "x: !!set {a: null}"),
])
def test_untrusted_document_rejected(tmp_path, suffix, content, capsys):
    path = tmp_path / ("bad" + suffix)
    path.write_text(content, encoding="utf-8")
    with pytest.raises((ValueError, TypeError)):
        read_document(path)
    assert main(["validate", "--type", "snapshot", str(path)]) == 3
    got = capsys.readouterr()
    assert not got.out and "Traceback" not in got.err


def test_invalid_utf8(tmp_path):
    path = tmp_path / "bad.json"
    path.write_bytes(b'{"a":"\xff"}')
    with pytest.raises(UnicodeError):
        read_document(path)


def test_size_limit(tmp_path):
    path = tmp_path / "large.json"
    path.write_bytes(b" " * (MAX_INPUT_BYTES + 1))
    with pytest.raises(ValueError, match="exceeds"):
        read_document(path)


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="FIFO is POSIX-specific")
def test_fifo_rejected_without_open(tmp_path):
    path = tmp_path / "pipe.yaml"
    os.mkfifo(path)
    with pytest.raises(OSError, match="regular file"):
        read_document(path)


@pytest.mark.parametrize("field,value", [
    ("required_gpu_count", True), ("required_gpu_count", "2"), ("required_gpu_count", 2.0),
    ("min_gpu_memory_bytes", False), ("min_gpu_memory_bytes", "1024")])
def test_policy_rejects_wrong_numeric_types(field, value):
    from fabricwise.models.workload import ComputeRequirements
    with pytest.raises(ValueError):
        ComputeRequirements.model_validate({"required_gpu_count": 2, field: value})


def test_valid_nested_and_unicode(tmp_path):
    path = tmp_path / "valid.json"
    path.write_text(json.dumps({"नाम": [1, 2, None, True, "বাংলা"]}, ensure_ascii=False), encoding="utf-8")
    assert read_document(path)["नाम"][-1] == "বাংলা"
