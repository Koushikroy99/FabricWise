from fabricwise.reports import render


def test_terminal(report):
    result=render(report,"terminal")
    for term in ("FABRICWISE ASSESSMENT","NOT_READY","Evidence coverage","Mandatory unknowns","Evidence:","PRIORITIZED RECOMMENDATIONS"):
        assert term in result
    assert "\x1b" not in result
