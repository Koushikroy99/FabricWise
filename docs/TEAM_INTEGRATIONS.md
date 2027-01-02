# Controlled real-environment integration (beta.4)

This optional workspace is a **single-host, single-process pilot**, not a hosted
multi-tenant service. The original CLI and engineering console continue to
work offline and retain all existing request/report schemas and scenarios.

## Architecture and data boundary

Existing inventory and monitoring remain systems of record. FabricWise pulls
only explicit operator-mapped records through read-only HTTPS connectors.
No public API, outbound webhook, cloud analytics, external asset or automatic
push of project data is introduced. The project vault is encrypted with
AES-256-GCM; the project ID is authenticated as additional data. A distinct
OS service account and restricted storage directory are required.

| Source | Interface | Status | Data used |
|---|---|---|---|
| NetBox | HTTPS REST device/interface GET by ID | Native pilot | Selected configured MTU, speed, enabled; device identity reconciliation |
| Prometheus | HTTPS query API, exact range-vector selectors | Native pilot | Explicit mapped observed metric samples |
| NVIDIA DCGM exporter | Prometheus scrape | Native via Prometheus | Temperature, double-bit ECC counter, framebuffer availability/use |
| Switch telemetry | Prometheus exporter with approved metric/unit mapping | Native via Prometheus, limited | Queue occupancy, negotiated speed or throughput gauge |
| Grafana | Connect to underlying Prometheus, not a dashboard token | Indirect | Approved metric data |
| Zabbix | Numeric history.get RPC | Native pilot | Explicit mapped original numeric samples |
| Redfish | ComputerSystem GET by ID | Native pilot | Allowlisted health, state and power status; not qualification evidence |
| Evidence gateway | Fixed normalized HTTPS endpoint | Native schema contract | Approved source/resource mappings, schema 1.0 |
| NVIDIA UFM, gNMI/OpenConfig, Slurm, Kubernetes, Icinga, SolarWinds, Datadog, OpenTelemetry and other tools | Normalized packet or gateway | Export/gateway; no direct vendor API | Explicit mappings and supported evidence semantics only |

No NetBox desired-state values are promoted into observed link health or
readiness evidence. Prometheus reads a five-minute range vector, preserves the
original sample timestamp, rejects ambiguous mappings and treats absent,
non-finite, implausible or stale values as missing. It does not claim
nvidia-smi/PCIe/active NCCL measurement context; existing qualification checks
still require their own specified source and scope. Metric mappings must be
verified by the customer's telemetry owner, including gauge semantics and units.
Counter rates are not supported by this native connector; use the existing
explicit two-sample onboarding workflow.

## Access matrix

| Capability | Viewer | Auditor | Engineer | Admin |
|---|---|---|---|---|
| Project verdict and counts | Yes | Yes | Yes | Yes |
| Detailed assessment and selected inventory reconciliation | No | No | Yes | Yes |
| Import/replace an embedded request | No | No | Yes | Yes |
| Trigger preconfigured connector | No | No | Yes | Yes |
| Project access audit | No | Yes | No | Yes |
| Independent revision approval | No | No | No | Yes |

All checks are server side. Each identity receives explicit per-project grants.
The API never exposes configured URLs, label selectors, source credentials,
raw upstream records or raw stored request. Reports omit raw evidence values
but still contain potentially sensitive topology/resource identifiers; treat them
as confidential. The administrator configures/revokes grants outside the API;
restart to reload. The web token is held only in the page's memory, not saved
in cookies or local storage. OS-level access to the service account, key or
process memory is outside the app's access boundary.

## Pilot deployment (Linux service host)

1. Create a dedicated unprivileged account, private config and vault folders
   (0700), separate from the Git repository. Use a supported Python 3.12+
   environment. Install dependencies:
   `python -m pip install -e . -r console/requirements.txt`.
2. Copy `console/team/config.example.json` into the private config directory.
   Replace placeholder mappings with exact IDs in your sanitized embedded
   assessment request. Create one random 256-bit identity token per user using
   `python console/tools/team_credentials.py user`; put only its SHA-256
   digest in the file. Deliver the token via your approved secret channel.
   Set permissions 0600. Use distinct tokens for each identity.
3. Generate a vault key with `python console/tools/team_credentials.py key`.
   Inject it via your service secret manager as `FABRICWISE_DATA_KEY`; set
   `FABRICWISE_TEAM_CONFIG` to the private configuration file and
   `FABRICWISE_VAULT` to the private vault directory. Never commit or paste
   keys or tokens into project JSON. Preserve the key securely for recovery.
4. NetBox: create a service identity with view-only device/interface access
   limited to authorized objects and a read-only token. For NetBox v2 tokens,
   choose Bearer; legacy v1 tokens use Token. Inject it through the configured
   `secret_env`. Configure an HTTPS origin, no path, with trusted CA
   (optional configured `ca_file`). Restrict egress to approved endpoint IPs.
5. Prometheus: configure read-only access to the approved query endpoint
   through your organization's authenticated HTTPS gateway; Prometheus/remote
   exporter access may otherwise expose all monitoring data. Add exact
   labels including GPU UUID/instance and the mapped FabricWise resource ID.
   The configured service credential must have access only to approved data;
   for tenant filtering use separate upstreams or a trusted query authorization
   gateway. DCGM metrics must already be scraped by Prometheus.
6. Start from the source checkout:
   `python -m uvicorn team_server:create_from_env --factory --app-dir console/tools --host 127.0.0.1 --port 8766 --workers 1 --no-proxy-headers --no-access-log`.
   Visit http://127.0.0.1:8766/ locally. For remote pilot access, use only a
   company-approved authenticated SSH port-forward to the loopback listener.
   Do not bind publicly, accept untrusted forwarding headers or reverse-proxy
   it to the internet. The underlying SSH/OS accounts require their own access
   controls; the app token is an additional project scope.
7. Import an approved **non-synthetic** embedded JSON request. Confirm the
   exact resource mappings. Trigger a connector sync. Inspect source status,
   sample gaps, assessment timestamp and engineering report. An upstream failure
   retains the prior assessment, visibly marks connector failure, and must not
   be mistaken for fresh validation. A NetBox sync does not advance assessment
   time. Periodically rerun assessment against fresh verified evidence.
8. Backup encrypted vault files and keys separately, test restoration, revoke
   users by removing grants and restarting. Retire a project by stopping the
   service and securely applying your organization's retention/deletion policy
   to its encrypted file and backups. No live write-back is implemented.

See [production release requirements](PRODUCTION_RELEASE.md) for mandatory
remaining release gates. References: [NetBox REST API](https://netboxlabs.com/docs/netbox/integrations/rest-api/),
[Prometheus HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/),
[NVIDIA DCGM exporter](https://docs.nvidia.com/datacenter/dcgm/latest/gpu-telemetry/dcgm-exporter.html).

## Beta.4 additions and migration

- Four native vendor connector types: `netbox`, `prometheus`, `zabbix`, `redfish`.
  Native DCGM telemetry is queried via Prometheus. Grafana, Thanos and VictoriaMetrics
  can be used through an authorized Prometheus-compatible query gateway presenting
  the expected API, but their vendor deployments have not been independently verified.
- Each real connector requires exactly one explicit `allowed_ips` address. Replace
  the documentation-only IPs in the example with an approved endpoint address.
  FabricWise connects directly to the pinned address, preserving TLS hostname
  verification. No DNS fallback, proxy, redirect, loopback or link-local pin.
  The organization must enforce separate network egress rules.
- Zabbix uses only read-only `history.get` JSON-RPC through POST
  (`/api_jsonrpc.php` or `/zabbix/api_jsonrpc.php`). Set an API token and
  numeric item ID, history type 0 (float) or 3 (unsigned), explicit supported unit.
  Verify the upstream item's unit and meaning; numeric history does not prove a
  qualification measurement. Redfish uses a preissued read-only session token,
  selected ComputerSystem ID, and returns only allowlisted system power/health/state.
  That status is not GPU/network qualification evidence.
- The authenticated UI includes a connector catalog, project grants, import,
  reconciliation, revision review and audit. Configuration is still made by the
  trusted OS administrator in the private config file; the catalog does not issue
  arbitrary destinations or accept source secrets from the browser.
- Normalized evidence JSON can be uploaded to the project `/evidence` endpoint
  after a request is loaded. Use schema 1.0 and explicit resource/source mappings.
  See the packaged onboarding examples. Generic export integration requires
  transforming the vendor export into this format; raw exports are not accepted.
- To enable independently reviewed request/evidence replacements, set
  `require_approval: true` in a project. An engineer or administrator submits a
  revision; a different administrator approves/rejects it. Until approval the
  existing request remains effective. Sync is blocked while a revision is pending.
  Maintain at least two independent users. Default false preserves legacy behavior.
- Each user may have timezone-aware `expires_at` and Boolean `enabled`. Remove
  or disable a grant and restart the single-process service to apply the change.
  Expiration is checked on each API request. This is not SSO or enterprise MFA.
- Optional per-connector `interval_seconds` (60–86400) enables a sequential
  background schedule using the same read-only sync path. No automatic retry,
  durable queue, schedule catch-up or high-availability guarantee. Mark failures
  for review. Synthetic projects are blocked from live synchronization.
- Stop the service before running offline backup/restore. With the same
  `FABRICWISE_DATA_KEY` injected by an approved secret manager, run
  `python console/tools/team_backup.py backup PRIVATE_VAULT NEW_BACKUP_DIR`
  then `python console/tools/team_backup.py restore PRIVATE_BACKUP NEW_RESTORE_DIR`.
  Existing destinations are refused; never restore over an active service.
  The manifest checks ciphertext hashes and every saved project is authenticated
  with the key. Store the key separately. Recovery rotation and retention remain
  operational requirements.
- Vendor marks in the catalog use locally bundled Simple Icons artwork where
  available, and SVG Logos artwork, with attribution and source metadata. Other vendors use neutral
  functional symbols, not invented logos. No vendor partnership is implied.

Official API references: [Zabbix API](https://www.zabbix.com/documentation/current/en/manual/api),
[Zabbix history.get](https://www.zabbix.com/documentation/current/en/manual/api/reference/history/get),
[Redfish standard](https://www.dmtf.org/standards/redfish).


### Universal normalized evidence gateway

Optional `packet_https` reads only GET `/fabricwise/v1/evidence` on an approved
HTTPS origin and IP pin. The response is a FabricWise schema 1.0 Packet.
The operator must configure every permitted (resource_id, source_id) pair;
the gateway response may not introduce mappings outside that set.
Credentials and raw vendor output are rejected; the existing onboarding engine
validates source/resource type, measurement context, timestamp, units and
idempotency. Schedule the feed like other connectors. An organization's adapter
or approved collector must prepare the normalized packet; FabricWise does not
automatically transform arbitrary vendor API objects.
