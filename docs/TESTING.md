# Testing

From the repository root in a Python 3.12 environment:

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
python -m ruff check .
python -m mypy src/fabricwise
python -m coverage run -m pytest -q
python -m coverage report
```

The configured coverage gate is 85% combined statement/branch coverage. Test input bounds, malformed evidence, deterministic outcomes, resource relations, report integrity and CLI exit codes. The PCI collector reads Linux sysfs. Windows exercises collector logic with mapped read fixtures because its filesystem cannot create PCI BDF directory names containing colons. The native sysfs ancestry test runs on supported POSIX filesystems. Git attributes preserve LF text fixtures for byte-exact compatibility checks.

For console and adapter testing, see [console README](../console/README.md).

## Benchmarking
Run the scripts in `benchmarks/` on a controlled local host. They use synthetic inventories and measure software execution, not actual GPU, fabric, RDMA or network throughput. Report dependency versions, inventory size and run conditions with results.
