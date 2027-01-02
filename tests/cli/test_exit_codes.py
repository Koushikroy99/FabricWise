import os
import subprocess
import sys

import pytest


@pytest.mark.parametrize("args,word", [(["--help"],"assess"),(["--version"],"0.9.0")])
def test_help_version(args, word):
    result = subprocess.run([sys.executable,"-m","fabricwise.cli",*args], capture_output=True, text=True,
                            env={**os.environ,"PYTHONPATH":os.path.abspath("src")}, check=False)
    assert result.returncode == 0 and word in result.stdout


def test_internal_error(invoke, request_path, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("SECRET")
    monkeypatch.setattr("fabricwise.commands.actions.assess",fail)
    code, out, err = invoke("assess","--request",request_path)
    assert code == 5 and not out and "SECRET" not in err


def test_report_nonassessment_exit(invoke, tmp_path):
    path=tmp_path/"report.json"
    assert invoke("examples","run","degraded_network_link","--format","json","--output",path)[0]==1
    assert invoke("report","--input",path)[0]==0
