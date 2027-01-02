# FabricWise Workbench — Engineering Console

Local engineering console for FabricWise. Not a hosted service.
The UI uses React, TypeScript, Vite and Lucide, with a small local FastAPI
adapter. Existing Python assessment algorithms remain unchanged. Every
displayed synthetic verdict, count, evidence record and relationship comes
from the engine or its validated snapshot graph.

## Open immediately (offline)

Open `FabricWise_Console_Preview.html` directly in a modern browser. It is
a single-file read-only preview with nineteen genuine engine-generated synthetic
reports, graph projections, search/filter and report downloads. It does not
run Python or support importing/rerunning assessments in this mode. Draft editing and export are available without evaluation. The complete
CLI catalog, including transport and NUMA locality, is available offline.
Opening source `console/index.html` directly redirects to the portable preview.
The built console must be served by the local Python adapter for import and re-run.

## Full local console

From the repository root with Python 3.12+ and Node.js 22+:

```bash
python -m venv .venv
# Activate your environment first.
python -m pip install -e .
python -m pip install -r console/requirements.txt
npm --prefix console ci
python console/tools/generate_data.py
npm --prefix console run build
python -m uvicorn server:app --app-dir console/tools --host 127.0.0.1 --port 8765 --no-proxy-headers --no-access-log
```

Open http://127.0.0.1:8765 in a browser. On Windows PowerShell activate with
`.\.venv\Scripts\Activate.ps1`; on Linux/macOS use `source .venv/bin/activate`.
The source archive includes the portable preview; build the console for full local operation. After dependencies are installed there is no
external runtime service or network API required. Do not bind to public
interfaces or deploy the adapter as a hosted service.

The full local console supports embedded JSON assessment requests (snapshot,
policy, evidence, allocation and explicit evaluation timestamp). JSON files
must be at most 2 MiB. Reference paths are intentionally unsupported in the
browser; use the original CLI for file-referencing YAML/JSON input. Import
does not persist input in a database; the result remains only in browser
memory. Reports can include sensitive IDs, metadata and topology.

## Explorer controls

The FabricWise wordmark is displayed on light backgrounds and reversed
to white on dark backgrounds. The two transparent PNG assets are in `brand/`.

The Overview shows Fabric, NUMA, Accelerators and Checks together; focus any figure, or switch to Allocation or Snapshot comparison. Comparison is across evaluation records, not live
telemetry. In assessments, findings, evidence claims and records, inventory
and relationships, the table toolbar supports:

- Multiple typed conditions combined with AND, plus search and status filters.
- Sorting, grouping, visible columns and compact/comfortable rows.
- Page sizes and local CSV export of the filtered, visible fields.
- Explicitly named saved views held only in browser memory; cleared on reload. Old FabricWise saved-filter storage is removed from the current origin. The quick-search and status
  controls are independent of saved table conditions.

## Investigation workflow

The compact graphite workbench defaults to the selected candidate allocation
for compute-only assessments, and to the declared network for fabric cases.
The policy navigator exposes searchable structured fields. The report viewer
provides 600-line pages and jump-to-line controls for long reports.

Open the readiness overview, select a scenario, use the check-count filters or investigation queue, select a finding, inspect the engine decision and applicable
evidence, then follow an evidence or resource ID into the explorer. Graph
Fabric view projects declared port-to-port cables onto their real owners;
raw port endpoints remain visible on selection and in the relationship table.
Accelerators tab displays explicit PCIe/NVLink relationships, ownership
and affinity when modeled. Blue denotes declared physical cables, red denotes
referenced link issues, green denotes explicit accelerator connections, and
amber denotes affinity. Hover or focus to trace a relationship; animation
is not live traffic and respects reduced-motion preferences. Neither view
proves routing or packet delivery.
The console displays evidence-based records, not live telemetry or confidence estimates.

## Verification

Core quality commands remain unchanged. Adapter tests require FastAPI and
its test-client dependency:

```bash
python -m pip install -e ".[dev]" httpx
# From console/tools, after core editable installation:
python -m pytest -q console/tools/test_adapter.py
npm --prefix console run build
```

For the browser smoke test, install Playwright Chromium (or set CHROMIUM_PATH
to an existing Chromium executable), start the local server, and run
`node console/tools/smoke.cjs`. The smoke test writes screenshots to the
system temp directory. Browser verification uses Linux Chromium at
1536×950 and 390×844. Full WCAG 2.2 AA audit, native Windows/macOS browser testing, and
public multi-user deployment remain unverified.

### GPU locality

The existing Assessments findings list and investigation panel render the
optional engine-generated NUMA finding, status, evidence and limitations.
Select a locality scenario and search findings for `network.affinity.same_numa`.
Legacy policies have no additional finding. The original layout, styles,
navigation, topology and controls are preserved.
See [GPU locality](../docs/GPU_AFFINITY.md) for policy and collection details.


## Project catalog and editor

Select a fictional demo project or an existing assessment in the searchable catalog.
Vendor labels describe modeled inventory, not vendor certification. The DEMO marker
identifies synthetic evidence. The local operator can load, edit and evaluate a draft
request, then export its JSON. Evaluation produces a separate in-memory revision;
the original is never overwritten. Export important revisions before closing the browser.
Use the loopback console only under an authorized OS account. Shared access, role-based
authorization and durable project storage remain controlled-pilot requirements.

See [production deployment requirements](../docs/PRODUCTION_RELEASE.md) for deployment boundaries.


## Privacy and distinct architectures

![Atlas project](screenshots/overview-desktop.png)

![Orion HPC](screenshots/orion-hpc.png)

![Meridian inference](screenshots/meridian-ai.png)

The catalog marks the three industry demonstrations with their actual modeled
architecture and cable count. The remaining diagnostic scenarios retain their
original structures for repeatable regression testing. No customer data is supplied.

Real imports are not persisted by FabricWise. Use **Clear session** to discard
the current in-memory imports and revisions, or reload. This cannot erase
already-downloaded files or guarantee memory erasure. The local adapter uses
bounded in-memory parsing and rejects common secret patterns; it is not a DLP
system. A shareable summary contains fixed aggregate readiness counts only,
not source IDs, addresses, policies or raw evidence. Full reports require
care when sharing. See [privacy model](../docs/PRIVACY.md).

## Optional team integration workspace

The optional team workspace runs on loopback port 8766. See [setup and role matrix](../docs/TEAM_INTEGRATIONS.md). The original console stays offline-first.

## Authenticated integration workspace

The optional team service is separate from the local assessment console. See [team setup](../docs/TEAM_INTEGRATIONS.md) for actual scoped authentication, connector configuration, import/review, and backup workflows. Open [the offline integration demo](demo/FabricWise_Integration_Preview.html) to explore the UI without credentials; demo sync is simulated.
