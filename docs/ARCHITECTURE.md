# FabricWise architecture

FabricWise retains four separate input domains: infrastructure resources,
explicit relationships, evidence records, and workload policy. Input adapters
load YAML/JSON into Pydantic models. The Evidence Resolution Engine v0.3
resolves explicitly requested claims, not hardware readiness.

## Validation boundary

1. File adapters parse bounded, safe YAML/JSON.
2. InfrastructureSnapshot validates typed resource ownership and references,
   unique resource identities, connection endpoint compatibility and physical
   port/link consistency.
3. Evidence resolution revalidates a serialized snapshot at its API boundary,
   then processes evidence independently.
4. The graph engine constructs a typed NetworkX MultiDiGraph from valid explicit relations.
   Separate physical projections enable bounded connectivity, redundancy, and
   hypothetical failure impact. Evidence remains a separate overlay.
5. The policy engine builds a detached EvaluationContext and evaluates independent registered
   workload requirements using graph and evidence results. It returns
   structured independent policy findings, not an overall readiness verdict.
6. The assessment engine validates a proposed CandidateAllocation, restricts the graph to selected
   NIC/fabric scope, correlates GPU dependencies and policy findings, performs
   bounded hypothetical failure analysis, and aggregates the explicit mandatory
   findings into READY, NOT_READY or INDETERMINATE. See [Assessment Engine](ASSESSMENT_ENGINE.md).

The Structural validation changes are structural validation only. Ownership, physical cabling,
accelerator connectivity, and NUMA affinity are different relationships.
Neither shared Node ownership nor a modeled path is evidence of physical
connectivity or live forwarding. Logical network interfaces are not cables.

Validation uses the existing Pydantic snapshot model and per-snapshot lookup
tables; NetworkX is used at the separate graph analysis boundary. Models remain
mutable for compatibility, so consumers must revalidate serialized contents
at each trust boundary, rather than assume nested edits automatically
revalidate the parent. The existing evidence engine already does this.

The graph engine keeps ownership, physical, accelerator and affinity edges
separate. Only physical ports/cables and explicitly assumed switch forwarding
participate in modeled network paths. Optional fabric and failure-domain
declarations preserve uncertainty; no LAG membership is inferred. See
[Graph Engine](GRAPH_ENGINE.md) for algorithms and operational limits. See
[Topology validation](TOPOLOGY_VALIDATION.md) for the supported contract.

The package is in alpha. Model schema 0.2 and report envelope 1.0 are versioned independently.

The [Policy Engine](POLICY_ENGINE.md) defines explicit scope, mandatory/advisory
classifications, and evidence-aware compute, network and consistency rules.
No graph algorithm or evidence freshness/conflict algorithm is duplicated.
Graph scope is not a workload placement guarantee.

The assessment engine is additive; the existing policy, graph, evidence and infrastructure schemas
remain unchanged. The CLI and reports consume this assessment API.

## CLI integration presentation boundary
CLI parsing dispatches to commands.inputs and commands.actions. The existing
The assessment engine assess API supplies the assessment. reports.models adds a schema 1.0
envelope, omitting raw evidence payloads without changing original models.
reports.render is pure presentation; reports.output handles atomic local
publication. Report rendering is not another assessment engine. Packaged
synthetic resources enable example execution after wheel installation.

## Input and report hardening hardening boundary
Document loading rejects nonregular files, invalid scalar encodings, excessive
depth, unsupported types and nonfinite numbers. Request references are
confined, numeric fields are stricter, and graph pair/domain budgets reject
oversized work. Evidence resolution indexes semantic claims without modifying
selection semantics. Reports validate internal references, not authenticity.
See SECURITY_AUDIT.md.


## Console
The local console consumes validated Python assessment results and does not recalculate readiness. See [console README](../console/README.md).
