# FabricWise console design system

## Design intent
An original, compact engineering tool for workload allocation readiness, not
a live monitoring dashboard. Prioritize the verdict, blocking findings, actual
modeled relationships and referenced observations. Use density, readability and progressive disclosure to communicate technical information.

| Role | Dark | Light |
| --- | --- | --- |
| Canvas | #111112 | #F9F9FA |
| Surface | #141415 | #FFFFFF |
| Navigation | #171718 | #F5F5F6 |
| Primary text | #EEEEF0 | #232326 |
| Secondary text | #A0A0A6 | #67696F |
| Border | #2E2E31 | #DEDEE2 |
| Primary action | #EEEEEF | #27272B |

Neutral graphite is the default, with a light option. Status colors are
reserved for semantic meaning: green pass, coral fail, amber warning and gray
unknown. Every status has a text label. System sans-serif typography with
monospace technical identifiers, 23px headings, compact 12–13px labels,
small-radius controls and subtle dividers create a dense, readable workbench.
Avoid decorative gradients, filler copy, oversized cards and fake telemetry.

## Screen architecture
- Overview: compact verdict and check distribution, topology or candidate
  allocation, findings and evaluation records, with aligned contextual
  allocation, priority findings, speed records and evidence resolution.
- Assessments: readiness filters, searchable findings, tabs for related
  recommendations, risks, allocation and limitations; contextual inspector.
- Evidence: searchable normalized observations and evaluated claims, provenance
  and resolution.
- Infrastructure: declared fabric and accelerator graph, inventory filters,
  and relationship inspection. Highlight only evidence-supported issues.
- Policies: searchable structured field navigator, human-readable units,
  original identifiers and values.
- Reports: code-style JSON, Markdown and text previews with line numbers,
  page navigation, jump to line and real downloads.

## Interaction
Click actual resources, links, findings and evidence to inspect their data.
Use short transitions for interaction feedback and panel entry; honor reduced
motion. Responsive navigation, locally scrolling tables, and a bottom
inspector keep the experience usable on small viewports.

## Data and safeguards
Readiness decisions and check counts are engine-derived, not health scores.
The topology displays declared physical relationships, not proven reachability
or live traffic. The allocation view reflects the actual selected resources.
Speed bars show referenced observations against policy, not time series.
Synthetic records are explicitly labeled. No automatic device access or hosted service. Full accessibility and cross-browser audits remain
unverified.


## Explorer controls
The FabricWise wordmark appears in the sidebar, with light and dark PNG variants.
The original table explorer provides explicit query conditions, local saved
views, column selection, grouping, density, sorting and paging. Overview
visualizations show real declared fabric, selected allocation, check families
and synthetic assessment comparisons. Neither the UI nor its data model
implements a live time series, agent tracing, or an AI query builder.

## Overview layout

Use the graphite dark and neutral light palette with compact navigation, muted borders and semantic issue colors. Default Overview combines
Fabric, NUMA, Accelerators and Checks; figures can expand without losing the selected
assessment. The moving cable traces are illustrative topology links, not measured
traffic; users can pause them and reduced-motion settings suppress them.
The project catalog groups engine-backed records by use case and distinguishes synthetic
examples from imported evidence. Do not represent absent evidence as healthy status.
