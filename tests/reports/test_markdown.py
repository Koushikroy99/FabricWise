from fabricwise.reports import render
from fabricwise.reports.render import markdown_escape


def test_markdown_sections(report):
    rendered=render(report,"markdown")
    for heading in ("Workload requirements","Candidate allocation","Mandatory failures","Unknown requirements","Advisory warnings","Infrastructure risks","Investigation recommendations","Evidence provenance","Assumptions","Limitations"):
        assert "## "+heading in rendered
    assert "Raw evidence payloads intentionally omitted." in rendered


def test_escaping():
    assert markdown_escape("a|b\n<script>") == r"a\|b\n\<script\>"
