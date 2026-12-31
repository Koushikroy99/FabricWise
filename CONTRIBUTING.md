# Contributing to FabricWise

Contributions to infrastructure models, evidence adapters, workload policies, topology analysis, documentation and the local console are welcome.

## Workflow

1. Open an issue for substantial changes and discuss the proposed approach.
2. Fork [FabricWise](https://github.com/Koushikroy99/FabricWise) into your GitHub account.
3. Clone your fork, create a focused branch, and make your changes with regression tests.
4. Push to your fork and open a pull request targeting the upstream `main` branch.
5. Address automated checks and maintainer feedback. Do not request direct write access; maintainers decide when to merge.

## Development

Python 3.12+ is required. Node.js 22+ is needed for the optional console.
Install locally in a virtual environment:

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
python -m ruff check .
python -m mypy src/fabricwise
```

See [developer guide](docs/DEVELOPER_GUIDE.md), [testing](docs/TESTING.md), and [console development](console/README.md).

Keep findings deterministic, evidence traceable, and modeled connectivity distinct from operational proof. Missing evidence must remain UNKNOWN. Use synthetic fixtures instead of customer or employer data. Include tests and docs for behavior or schema changes.

## License and conduct

By intentionally submitting a contribution for inclusion, you agree that it is submitted under Apache License 2.0 unless explicitly agreed otherwise. You must have the right to submit it and preserve applicable third-party notices. See [LICENSE](LICENSE) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

For vulnerabilities follow [SECURITY.md](SECURITY.md); do not report exploit details in public issues.
