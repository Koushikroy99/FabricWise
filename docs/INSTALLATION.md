# Installation

Distribution name: fabricwise-core; CLI: fabricwise. Python 3.12+
required, Linux 3.12 tested. Install from this repository or a locally built wheel; public PyPI availability is not assumed.

From the extracted repository root, create a virtual environment and install
the local project:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/fabricwise --version
```

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\fabricwise.exe --version
```

For development use `python -m pip install -e ".[dev]"` in the activated
environment. For a prebuilt wheel with a local dependency wheelhouse,
use `python -m pip install --no-index --find-links /path/to/wheelhouse /path/to/fabricwise_core-0.9.0b5-py3-none-any.whl`.
Adjust paths for your OS. The wheelhouse must contain matching dependency
wheels for the platform and Python version; building source offline also
requires setuptools and wheel. Initial dependency acquisition may use an
index; the application itself never requires network access.

Verify with `fabricwise examples` and `fabricwise examples run ready_workload`.
Refer to QUICKSTART.md, CLI_REFERENCE.md and BUILD_AND_RELEASE.md.
