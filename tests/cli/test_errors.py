import pytest


@pytest.mark.parametrize("name,content", [
    ("bad.yaml","x: ["),("bad.json","{"),("duplicate.yaml","a: 1\na: 2"),
    ("duplicate.json",'{"a":1,"a":2}'),("wrong.yaml","schema_version: '99'"),
    ("notmapping.yaml","- 1"),("bad.txt","SECRET")])
def test_bad_documents(invoke,tmp_path,name,content):
    path=tmp_path/name
    path.write_text(content)
    code,out,err=invoke("validate","--type","snapshot",path)
    assert code==3 and not out and "Traceback" not in err and "SECRET" not in err


@pytest.mark.parametrize("args", [("assess",),("report",),("validate",),("examples","run","not-real"),("assess","--format","XML")])
def test_argument_error(invoke,args):
    assert invoke(*args)[0]==3


def test_missing_file(invoke,tmp_path):
    assert invoke("assess","--request",tmp_path/"missing.yaml")[0]==4


def test_output_protect(invoke,request_path,tmp_path):
    path=tmp_path/"exists.json"
    path.write_text("old")
    args=("assess","--request",request_path,"--format","json","--output",path)
    assert invoke(*args)[0]==4 and path.read_text()=="old"
    assert invoke(*args,"--overwrite")[0]==0 and "READY" in path.read_text()


def test_invalid_output_parent(invoke,request_path,tmp_path):
    assert invoke("assess","--request",request_path,"--output",tmp_path/"missing"/"report")[0]==4


def test_permission_error(invoke, request_path, monkeypatch):
    def fail(*args):
        raise PermissionError("SECRET")
    monkeypatch.setattr("fabricwise.commands.actions.assessment_inputs", fail)
    code,out,err=invoke("assess","--request",request_path)
    assert code==4 and not out and "permission denied" in err and "SECRET" not in err


def test_duplicate_error_category(invoke,tmp_path):
    path=tmp_path/"duplicate.yaml"
    path.write_text("secret: 1\nsecret: 2")
    code,out,err=invoke("validate","--type","snapshot",path)
    assert code==3 and not out and "Duplicate document key" in err and "secret" not in err
