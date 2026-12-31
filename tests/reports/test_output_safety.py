import os

import pytest

from fabricwise.reports.output import write_output


def test_create_and_overwrite(tmp_path):
    path=tmp_path/"report ü.json"
    write_output(path,"one")
    with pytest.raises(FileExistsError):
        write_output(path,"two")
    write_output(path,"two",overwrite=True)
    assert path.read_text()=="two"
    assert list(tmp_path.iterdir())==[path]


def test_atomic_failure(tmp_path,monkeypatch):
    path=tmp_path/"report"
    path.write_text("original")
    def fail(*args):
        raise OSError("simulated")
    monkeypatch.setattr(os,"replace",fail)
    with pytest.raises(OSError):
        write_output(path,"new",overwrite=True)
    assert path.read_text()=="original" and list(tmp_path.iterdir())==[path]


def test_protected_inputs(tmp_path):
    path=tmp_path/"input"
    path.write_text("original")
    alias=tmp_path/"alias"
    os.link(path,alias)
    for output in (path,alias):
        with pytest.raises(OSError):
            write_output(output,"new",overwrite=True,protected=[path])
    assert path.read_text()=="original"


def test_atomic_no_clobber_race(tmp_path,monkeypatch):
    path=tmp_path/"report"
    actual=os.link
    def race(src,dst):
        path.write_text("racing writer")
        actual(src,dst)
    monkeypatch.setattr(os,"link",race)
    with pytest.raises(FileExistsError):
        write_output(path,"new")
    assert path.read_text()=="racing writer" and list(tmp_path.iterdir())==[path]
