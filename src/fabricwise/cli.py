"""Professional offline CLI; existing engines are invoked through commands."""
import argparse
import sys
from pathlib import Path

from pydantic import ValidationError

from . import __version__
from .commands import actions
from .telemetry.collect import collect_command


class ArgumentError(ValueError):
    pass


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse's raw error may include credentials passed by mistake.
        raise ArgumentError("Invalid arguments; consult the command's --help")


def output_options(parser):
    parser.add_argument("--format", choices=["terminal", "json", "markdown"], default="terminal")
    parser.add_argument("--output", type=Path, help="Write UTF-8 report to this file instead of stdout")
    parser.add_argument("--overwrite", action="store_true", help="Explicitly replace an existing report")


def build_parser():
    parser = Parser(prog="fabricwise", description="Offline AI/HPC infrastructure evidence assessment")
    parser.add_argument("--version", action="version", version=f"FabricWise {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("assess", help="Evaluate an explicit candidate workload allocation")
    for name in ("request", "cluster", "evidence", "policy", "allocation"):
        p.add_argument("--" + name, type=Path)
    p.add_argument("--as-of", help="Explicit ISO 8601 timestamp including timezone; overrides request timestamp")
    output_options(p)
    p.set_defaults(handler=actions.assess_command)
    p = sub.add_parser("validate", help="Validate an input schema, or run the legacy GPU-count check")
    p.add_argument("path", nargs="?", type=Path)
    p.add_argument("--input", type=Path)
    p.add_argument("--type", choices=["snapshot", "evidence", "policy", "allocation", "request"])
    p.add_argument("--policy", type=Path, help="Legacy v1alpha1 GPU-count policy only")
    p.add_argument("--format", choices=["text", "terminal", "json"], default="text")
    p.set_defaults(handler=actions.validate_command)
    p = sub.add_parser("check-model", help="Legacy structural snapshot validation")
    p.add_argument("path", type=Path)
    p.add_argument("--format", choices=["json", "text"], default="json", help="Retained legacy option; always JSON")
    p.set_defaults(handler=actions.check_model)
    p = sub.add_parser("report", help="Render a saved version 1.0 JSON assessment without rerunning it")
    p.add_argument("--input", required=True, type=Path)
    output_options(p)
    p.set_defaults(handler=actions.report_command)
    p = sub.add_parser("examples", help="List, describe, or run packaged synthetic scenarios")
    p.add_argument("action", nargs="?", choices=["list", "show", "run"], default="list")
    p.add_argument("name", nargs="?")
    output_options(p)
    p.set_defaults(handler=actions.examples_command)
    p = sub.add_parser("collect", help="Collect explicitly mapped local read-only hardware evidence")
    p.add_argument("--resource-id", required=True, help="Existing snapshot resource ID")
    p.add_argument("--source-id", required=True, help="Operator-defined observation source")
    devices = p.add_mutually_exclusive_group(required=True)
    devices.add_argument("--interface", help="Linux network interface mapped to a RoCE host port")
    devices.add_argument("--rdma-device", help="Linux RDMA device")
    devices.add_argument("--gpu-uuid", help="NVIDIA GPU UUID (requires nvidia-smi)")
    devices.add_argument("--pci-device", help="Linux PCI GPU/NIC address (domain:bus:device.function); NUMA observation")
    p.add_argument("--gpu-health", action="store_true", help="Read current GPU temperature and aggregate uncorrectable ECC")
    p.add_argument("--pci-kind", choices=["gpu", "nic"], help="Read mapped PCIe width and speed as well as NUMA")
    p.add_argument("--rdma-port", type=int, default=1)
    p.add_argument("--sample-seconds", type=int, default=5, help="Counter sample interval, 1-60 seconds")
    p.add_argument("--output", type=Path)
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(handler=collect_command)
    p = sub.add_parser("onboard", help="Validate and merge mapped evidence exports")
    p.add_argument("--request", required=True, type=Path)
    p.add_argument("--packet", required=True, type=Path)
    p.add_argument("--dry-run", action="store_true", help="Return import summary without writing a merged request")
    p.add_argument("--output", type=Path)
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(handler=actions.onboard_command)
    p = sub.add_parser("prometheus-export", help="Convert two explicitly mapped exported counter vectors")
    p.add_argument("--input", required=True, type=Path)
    p.add_argument("--output", type=Path)
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(handler=actions.prometheus_command)
    p = sub.add_parser("pci-inspect", help="Read mapped PCI device ancestry from Linux sysfs")
    p.add_argument("--resource-id", required=True)
    p.add_argument("--source-id", required=True)
    p.add_argument("--pci-device", required=True)
    p.add_argument("--output", type=Path)
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(handler=actions.pci_inspect_command)
    return parser


def main(argv=None):
    try:
        args = build_parser().parse_args(argv)
        return args.handler(args)
    except ArgumentError:
        print("FabricWise argument error: invalid arguments; consult command --help.", file=sys.stderr)
        return 3
    except ValidationError as exc:
        # Never print rejected values or arbitrary user-supplied keys.
        print(f"FabricWise schema error: {exc.error_count()} validation issue(s); check required fields, types and schema version.", file=sys.stderr)
        return 3
    except (ValueError, TypeError, RecursionError) as exc:
        # Only fixed, allowlisted descriptions are shown, never exception input values.
        detail = "Check command --help, input schemas, resource references and timestamps."
        message = str(exc)
        for prefix, guidance in (
            ("Duplicate mapping key", "Duplicate document key; remove the repeated key."),
            ("Invalid input document", "Invalid YAML or JSON syntax; correct the document."),
            ("Unsupported or missing report schema version", "Unsupported report schema; export report schema 1.0."),
            ("Unsupported file extension", "Use a .yaml, .yml or .json file."),
            ("Use an explicit ISO", "Supply ISO 8601 seconds and a timezone, e.g. 2026-12-31T00:00:00Z."),
            ("--request cannot", "Choose request mode or separate input files, not both."),
            ("Provide --request", "Supply --request or all four separate files and --as-of."),
            ("Unknown ", "Check resource IDs against the selected snapshot and candidate."),
            ("Input exceeds", "Document exceeds the allowed size limit; reduce the input."),
        ):
            if message.startswith(prefix):
                detail = guidance
                break
        print(f"FabricWise input error: {detail}", file=sys.stderr)
        return 3
    except FileNotFoundError:
        print("FabricWise I/O error: input file or destination directory not found; check the supplied paths.", file=sys.stderr)
        return 4
    except FileExistsError:
        print("FabricWise I/O error: destination exists; choose another file or use --overwrite.", file=sys.stderr)
        return 4
    except PermissionError:
        print("FabricWise I/O error: permission denied; check file and directory access.", file=sys.stderr)
        return 4
    except OSError:
        print("FabricWise I/O error: check file existence, permissions, destination directory and --overwrite; inputs cannot be overwritten.", file=sys.stderr)
        return 4
    except Exception:
        print("FabricWise internal execution error: preserve sanitized inputs and contact the maintainer.", file=sys.stderr)
        return 5


if __name__ == "__main__":
    sys.exit(main())
