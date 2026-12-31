"""Release metadata, documented links and fail-closed publication gates."""
import re
import tomllib
from pathlib import Path

import pytest
import yaml

from fabricwise import __version__
from fabricwise.cli import main
from fabricwise.reports.models import AssessmentReport

ROOT = Path(__file__).resolve().parents[2]


def test_release_version_matches_metadata(capsys):
    metadata = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert __version__ == metadata["project"]["version"] == "0.2.0a1"
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == "FabricWise 0.2.0a1"


@pytest.mark.parametrize("filename", ["README.md", "docs/INDEX.md", "CHANGELOG.md"])
def test_documentation_links_exist(filename):
    doc = ROOT / filename
    for link in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf-8")):
        if "://" not in link:
            assert (doc.parent / link.split("#")[0]).is_file(), link


def test_changelog_in_both_distributions():
    metadata = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert "CHANGELOG.md" in metadata["tool"]["setuptools"]["data-files"]["share/fabricwise"]
    assert "CHANGELOG.md" in (ROOT / "MANIFEST.in").read_text(encoding="utf-8")


def test_ci_matrix_and_nonpublishing_steps():
    ci = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"))
    assert ci["permissions"] == {"contents": "read"}
    job = ci["jobs"]["test"]
    assert set(job["strategy"]["matrix"]["os"]) == {"ubuntu-latest", "windows-latest", "macos-latest"}
    assert any(step.get("with", {}).get("python-version") == "3.12" for step in job["steps"])
    commands = "\n".join(step.get("run", "") for step in job["steps"])
    for required in ("ruff check", "mypy", "coverage run", "coverage report", "build --no-isolation", "verify_package.py"):
        assert required in commands
    assert "twine upload" not in commands


def test_report_envelope_version_unchanged():
    schema = AssessmentReport.model_json_schema()
    assert schema["properties"]["report_schema_version"]["const"] == "1.0"
    assert schema["properties"]["raw_evidence_values_omitted"]["const"] is True


def test_public_license_metadata_matches_distribution():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert project["license"] == "Apache-2.0"
    assert project["license-files"] == ["LICENSE", "NOTICE"]
    license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "Apache License" in license_text and "Version 2.0, January 2004" in license_text
    assert "END OF TERMS AND CONDITIONS" in license_text
    assert (ROOT / "NOTICE").is_file()
