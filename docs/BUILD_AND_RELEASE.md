# Build and release

Use Python 3.12, setuptools >=77, wheel and the development extras.

```bash
python -m pip install -e ".[dev]" setuptools wheel
python -m build --no-isolation
python tools/verify_package.py dist
```

The wheel includes the CLI, nineteen packaged scenarios and documentation. The source distribution includes tests, benchmark scripts and governance files. Console source is included in the Git repository, not the Python wheel.

CI checks the Python package on Ubuntu, Windows and macOS. The console is built separately. Review hosted results, run the security checks and validate publication metadata before tagging a release. CI does not automatically publish packages. Record checksums of release artifacts; do not claim reproducibility without independent matching builds.

Use `0.9.0b5` for Python distribution metadata and `v0.9.0-beta.5` for the corresponding Git tag. See [versioning](VERSIONING_POLICY.md).
