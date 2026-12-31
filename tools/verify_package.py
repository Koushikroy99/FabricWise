"""Verify an installed wheel outside the repository with preinstalled dependencies."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

EXPECTED = {
    "ready_workload": 0,
    "insufficient_gpu_memory": 1,
    "missing_gpu_nic_relationship": 2,
    "degraded_network_link": 1,
    "shared_failure_domain": 1,
    "incomplete_evidence": 2,
}


def verify(dist: Path) -> None:
    wheel, = sorted(dist.resolve().glob("*.whl"))

    with tempfile.TemporaryDirectory(prefix="fabricwise-verify-") as directory:
        root = Path(directory)

        # Install the wheel into an independent target directory.
        target = root / "installed"

        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--no-index",
                "--no-deps",
                "--target",
                str(target),
                str(wheel),
            ],
            check=True,
        )

        # Locate the installed CLI across supported operating systems.
        executable_name = (
            "fabricwise.exe" if os.name == "nt" else "fabricwise"
        )

        candidates = [
            target / "bin" / executable_name,
            target / "Scripts" / executable_name,
        ]

        executable = next(
            (path for path in candidates if path.is_file()),
            None,
        )

        assert executable is not None, (
            f"CLI executable not found: {candidates}"
        )

        environ = {
            **os.environ,
            "PYTHONPATH": str(target),
            "PYTHONUTF8": "1",
        }

        def invoke(*args: str, expected: int = 0) -> str:
            result = subprocess.run(
                [str(executable), *args],
                cwd=root,
                env=environ,
                capture_output=True,
                encoding="utf-8",
                check=False,
            )

            assert result.returncode == expected, (
                args,
                result.returncode,
                result.stderr,
            )

            return result.stdout

        assert "FabricWise" in invoke("--version")
        assert "assess" in invoke("--help")
        assert "SYNTHETIC" in invoke("examples")

        package = target / "fabricwise" / "example_data"

        for name, expected in EXPECTED.items():
            source = package / f"{name}.yaml"
            report = root / f"{name}.json"

            raw = invoke(
                "examples",
                "run",
                name,
                "--format",
                "json",
                expected=expected,
            )

            parsed = json.loads(raw)

            assert parsed["synthetic"] is True

            assert invoke(
                "validate",
                "--type",
                "request",
                str(source),
            ).startswith("VALID")

            invoke(
                "assess",
                "--request",
                str(source),
                "--format",
                "json",
                "--output",
                str(report),
                expected=expected,
            )

            assert report.read_text(encoding="utf-8") == raw

            assert json.loads(
                invoke(
                    "report",
                    "--input",
                    str(report),
                    "--format",
                    "json",
                )
            ) == parsed

            assert "FABRICWISE ASSESSMENT" in invoke(
                "report",
                "--input",
                str(report),
                "--format",
                "terminal",
            )

            assert "# FabricWise assessment" in invoke(
                "report",
                "--input",
                str(report),
                "--format",
                "markdown",
            )

            invoke(
                "assess",
                "--request",
                str(source),
                "--output",
                str(report),
                expected=4,
            )

            print(
                name,
                parsed["assessment"]["overall_readiness"],
                expected,
            )

        invoke("assess", expected=3)

        invoke(
            "report",
            "--input",
            str(root / "absent.json"),
            expected=4,
        )


if __name__ == "__main__":
    verify(Path(sys.argv[1]))