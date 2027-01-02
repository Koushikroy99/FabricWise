# Dependency review

Runtime direct dependencies unchanged. The installed dependency closure on
Linux/Python 3.12 was enumerated using importlib.metadata and packaging
environment markers. License declarations are metadata evidence, not legal
clearance. No dependency code is vendored.

| Runtime package | Installed | Declared license |
|---|---|---|
| pydantic | 2.13.4 | MIT |
| PyYAML | 6.0.3 | MIT |
| networkx | 3.7 | BSD-3-Clause |
| annotated-types | 0.8.0 | MIT |
| pydantic-core | 2.46.4 | MIT |
| typing-extensions | 4.16.0 | PSF-2.0 |
| typing-inspection | 0.4.3 | MIT |

The installed versions support Python 3.12. NetworkX 3.7 metadata excludes
Python 3.14.1; the project's supported baseline is 3.12, with other versions
not independently tested. Dependency licenses appear permissive from metadata;
retain distribution notices if redistribution includes dependencies. No
legal opinion or ownership/trademark clearance is implied.

Development and console dependencies are declared in pyproject.toml and console/package-lock.json. Python dependencies are not vendored. Review the resolved dependency closure and retain applicable notices when redistributing bundles. Earlier local advisory scans covered the listed pinned runtime versions and resolved development versions; they are not a guarantee of current safety. Re-run pip-audit and npm audit before release and on dependency changes. See [console notices](../console/THIRD_PARTY_NOTICES.md).

## Beta.2 advisory scan — 2027-01-02

Fresh pip-audit scan found zero known advisories for the following 14 resolved Python runtime packages. npm audit of the complete locked console dependency tree (including development dependencies) returned zero known advisories; npm reports 73 dependency entries. These are point-in-time advisory scans, not guarantees or penetration tests.

| Package | Resolved version | Known advisories |
|---|---|---|
| pydantic | 2.13.4 | 0 |
| pydantic-core | 2.46.4 | 0 |
| pyyaml | 6.0.3 | 0 |
| networkx | 3.7 | 0 |
| fastapi | 0.141.1 | 0 |
| starlette | 1.6.0 | 0 |
| uvicorn | 0.52.1 | 0 |
| h11 | 0.16.0 | 0 |
| anyio | 4.14.2 | 0 |
| typing-extensions | 4.16.0 | 0 |
| annotated-types | 0.8.0 | 0 |
| click | 8.4.2 | 0 |
| idna | 3.18 | 0 |
| typing-inspection | 0.4.3 | 0 |
