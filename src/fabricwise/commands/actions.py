"""CLI orchestration, separate from parsing and the existing engines."""
import json
from importlib.resources import files
from pathlib import Path

from fabricwise.adapters.file_import import load_snapshot, read_document
from fabricwise.assessment import assess
from fabricwise.core import evaluate
from fabricwise.reports import AssessmentReport, make_report, render
from fabricwise.reports.output import write_output

from .inputs import assessment_inputs, checked_request, validate_input

READINESS_CODES = {"READY": 0, "NOT_READY": 1, "INDETERMINATE": 2}
EXAMPLES = {
    "atlas_roce": ("Atlas AI Training — Ethernet fabric", "NOT_READY"),
    "orion_hpc": ("Orion HPC — InfiniBand fabric", "INDETERMINATE"),
    "meridian_ai": ("Meridian AI Inference — RoCEv2 fabric", "NOT_READY"),
    "qualification_pass": ("Distributed training — qualification passed", "READY"),
    "qualification_fail": ("Distributed training — GPU and NCCL failures", "NOT_READY"),
    "qualification_missing": ("Distributed training — missing test evidence", "INDETERMINATE"),
    "ready_workload": ("Ready compute workload", "READY"),
    "insufficient_gpu_memory": ("Insufficient GPU memory", "NOT_READY"),
    "missing_gpu_nic_relationship": ("Missing GPU-to-NIC relationship", "INDETERMINATE"),
    "degraded_network_link": ("Degraded network link", "NOT_READY"),
    "shared_failure_domain": ("Shared failure domain", "NOT_READY"),
    "incomplete_evidence": ("Incomplete infrastructure evidence", "INDETERMINATE"),
    "roce_v2_pfc_mismatch": ("RoCEv2 PFC mismatch", "NOT_READY"),
    "infiniband_active_ports": ("InfiniBand active ports", "INDETERMINATE"),
    "roce_v2_queue_congestion": ("RoCEv2 ECN and queue occupancy", "NOT_READY"),
    "roce_v2_congestion": ("RoCEv2 congestion diagnostics", "NOT_READY"),
    "numa_affinity_local": ("GPU NUMA locality — local pairs", "READY"),
    "numa_affinity_cross": ("GPU NUMA locality — cross-NUMA pair", "NOT_READY"),
    "numa_affinity_missing": ("GPU NUMA locality — missing evidence", "INDETERMINATE"),
}


def emit(args, content, protected=()):
    if args.output:
        write_output(args.output, content, overwrite=args.overwrite, protected=protected)
    elif args.overwrite:
        raise ValueError("--overwrite requires --output")
    else:
        print(content, end="")


def execute_request(request):
    result = assess(request.snapshot, request.policy, request.evidence, request.allocation,
                    as_of=request.as_of, risk_policy=request.risk_policy)
    return make_report(result, request.policy, request.synthetic)


def assess_command(args):
    request, paths = assessment_inputs(args)
    report = execute_request(request)
    emit(args, render(report, args.format), paths)
    return READINESS_CODES[report.assessment.overall_readiness.value]


def report_command(args):
    if args.input.suffix.lower() != ".json":
        raise ValueError("Report input must be a JSON file")
    data = read_document(args.input, max_bytes=64 * 1024 * 1024)
    if data.get("report_schema_version") != "1.0":
        raise ValueError("Unsupported or missing report schema version; expected 1.0")
    report = AssessmentReport.model_validate(data)
    emit(args, render(report, args.format), [args.input])
    return 0


def validate_command(args):
    if args.policy:
        if args.type or args.input or not args.path:
            raise ValueError("Legacy validation accepts a positional cluster and --policy only")
        result = evaluate(read_document(args.path), read_document(args.policy))
        if args.format == "json":
            print(json.dumps(result, indent=2))
        else:
            print(f"Assessment: {result['overall']} (declared snapshot only)")
            for item in result["findings"]:
                from fabricwise.reports.render import safe
                print(f"{item['status']} {safe(item['resource'])}: {safe(item['reason'])}")
        return {"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[result["overall"]]
    if bool(args.path) == bool(args.input) or not args.type:
        raise ValueError("Provide one input path and --type; legacy validation requires --policy")
    validate_input(args.path or args.input, args.type)
    result = {"status": "VALID", "type": args.type, "note": "Schema validation only; no readiness assessment"}
    print(json.dumps(result, indent=2) if args.format == "json" else
          f"VALID: {args.type} (schema validation only; no readiness assessment)")
    return 0


def check_model(args):
    model = load_snapshot(args.path)
    print(json.dumps({"status": "VALID", "schema_version": model.schema_version, "nodes": len(model.nodes),
                      "gpus": len(model.gpus), "links": len(model.network_links),
                      "note": "Structural validation only; no hardware readiness verdict"}, indent=2))
    return 0


def examples_command(args):
    if args.action == "list":
        if args.name or args.output or args.overwrite:
            raise ValueError("List does not accept a name or output options")
        if args.format != "terminal":
            raise ValueError("Example listing uses terminal format; use run for reports")
        for name, (description, expected) in EXAMPLES.items():
            print(f"{name}: SYNTHETIC — {description} (expected {expected})")
        return 0
    if args.name not in EXAMPLES:
        raise ValueError("Select an example from fabricwise examples")
    if args.action == "show":
        if args.output or args.overwrite or args.format != "terminal":
            raise ValueError("Show uses terminal format without output options")
        description, expected = EXAMPLES[args.name]
        print(f"SYNTHETIC: {description}\nExpected: {expected}\nRun: fabricwise examples run {args.name}")
        return 0
    from importlib.resources import as_file
    with as_file(files("fabricwise.example_data").joinpath(args.name + ".yaml")) as path:
        path = Path(path)
        request = checked_request(read_document(path))
        report = execute_request(request)
        emit(args, render(report, args.format), [path])
    return READINESS_CODES[report.assessment.overall_readiness.value]


def onboard_command(args):
    from fabricwise.commands.inputs import checked_request, load_request
    from fabricwise.telemetry.onboarding import Packet, onboard

    data, sources = load_request(args.request)
    request = checked_request(data)
    packet = Packet.model_validate(read_document(args.packet))
    enriched, summary = onboard(request, packet)
    if args.dry_run and args.output:
        raise ValueError("Dry-run cannot write output")
    if args.output and args.output.resolve() in {p.resolve() for p in [*sources, args.packet]}:
        raise ValueError("Input files cannot be overwritten")
    emit(args, json.dumps(summary if args.dry_run else enriched.model_dump(mode="json"), indent=2) + "\n", protected=[*sources, args.packet])
    return 0


def prometheus_command(args):
    from fabricwise.telemetry.prometheus import ExportPair, convert

    packet = convert(ExportPair.model_validate(read_document(args.input)))
    emit(args, packet.model_dump_json(indent=2) + "\n", protected=[args.input])
    return 0


def pci_inspect_command(args):
    from fabricwise.telemetry.collect import inspect_pci_hierarchy

    result = inspect_pci_hierarchy(args.resource_id, args.source_id, args.pci_device)
    emit(args, json.dumps(result, indent=2) + "\n")
    return 0
