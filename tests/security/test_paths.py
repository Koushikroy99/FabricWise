import json

import pytest

from fabricwise.commands.inputs import load_request
from fabricwise.reports.output import write_output


@pytest.mark.parametrize("name", ["../outside.yaml", "/tmp/absolute.yaml", r"C:\outside.yaml", r"\\server\share\x.yaml", r"..\outside.yaml"])
def test_reference_escape_rejected(tmp_path, name):
    path = tmp_path / "request.json"
    path.write_text(json.dumps({"snapshot": name}), encoding="utf-8")
    with pytest.raises(ValueError, match="within"):
        load_request(path)


def symlink(link, target):
    try:
        link.symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("Symlinks unavailable in this environment")


def test_referenced_symlink_escape(tmp_path):
    root = tmp_path / "request"
    root.mkdir()
    outside = tmp_path / "outside.json"
    outside.write_text("{}")
    symlink(root / "ref.json", outside)
    path = root / "request.json"
    path.write_text('{"snapshot":"ref.json"}')
    with pytest.raises(ValueError, match="within"):
        load_request(path)


def test_output_symlink_never_overwritten(tmp_path):
    real = tmp_path / "real"
    real.write_text("original")
    link = tmp_path / "link"
    symlink(link, real)
    with pytest.raises(OSError):
        write_output(link, "new", overwrite=True)
    assert real.read_text() == "original" and link.is_symlink()


def test_output_directory_rejected(tmp_path):
    with pytest.raises(OSError):
        write_output(tmp_path, "new", overwrite=True)
