# Five-minute offline quick-start

Python 3.12+ required. Extract complete repository; open its fabricwise
directory. Dependency installation may require locally cached wheels or
package index access beforehand. Runtime is entirely offline.

## Windows PowerShell

    py -3.12 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -e ".[dev]"
    .\.venv\Scripts\fabricwise.exe --version
    .\.venv\Scripts\fabricwise.exe examples
    .\.venv\Scripts\fabricwise.exe examples run ready_workload
    .\.venv\Scripts\fabricwise.exe examples run ready_workload --format json --output assessment.json
    .\.venv\Scripts\fabricwise.exe report --input assessment.json --format markdown --output assessment.md
    $LASTEXITCODE

## Linux/macOS

    python3.12 -m venv .venv
    .venv/bin/python -m pip install -e '.[dev]'
    .venv/bin/fabricwise --version
    .venv/bin/fabricwise examples
    .venv/bin/fabricwise examples run ready_workload
    .venv/bin/fabricwise examples run ready_workload --format json --output assessment.json
    .venv/bin/fabricwise report --input assessment.json --format markdown --output assessment.md
    echo $?

Use output filenames that do not exist, or explicitly add --overwrite.
For a full offline installation with predownloaded compatible wheels, use
pip install --no-index --find-links PATH_TO_WHEELHOUSE -e '.[dev]' (the
wheelhouse must include packaging build dependencies). No external service
is accessed by the CLI itself.

READY in the compute example is scoped to the declared mandatory requirements.
Distributed-network examples can legitimately return NOT_READY (1) or
INDETERMINATE (2); these are assessment decisions, not execution crashes.

See CLI_REFERENCE.md and REPORT_FORMATS.md. For local verification,
run python -m pytest -q and ruff check . using the project's environment.
