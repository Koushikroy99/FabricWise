"""Load CLI inputs using the existing bounded schema adapters."""
import re
from datetime import datetime
from pathlib import Path, PureWindowsPath

from fabricwise.adapters.file_import import load_evidence, read_document
from fabricwise.adapters.privacy import reject_credentials
from fabricwise.assessment.allocation import CandidateAllocation, validate_allocation
from fabricwise.assessment.results import AssessmentRequest
from fabricwise.evidence.freshness import utc_time
from fabricwise.evidence.provenance import unique_records
from fabricwise.models.snapshot import InfrastructureSnapshot
from fabricwise.models.workload import WorkloadPolicy
from fabricwise.policies.loader import validate_policy

SECTIONS = ("snapshot", "evidence", "policy", "allocation")


def timestamp(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})", value
    ) or value.endswith("-00:00"):
        raise ValueError("Use an explicit ISO 8601 timezone timestamp")
    return utc_time(datetime.fromisoformat(value))


def checked_request(data):
    reject_credentials(data)
    data = dict(data)
    data["as_of"] = timestamp(data.get("as_of"))
    request = AssessmentRequest.model_validate(data)
    request.policy = validate_policy(request.policy)
    request.evidence = unique_records(request.evidence)
    validate_allocation(request.snapshot, request.allocation, workload_id=request.policy.workload.id)
    return request


def load_request(path):
    path = Path(path)
    data = read_document(path)
    sources = [path]
    root = path.resolve().parent
    for key in SECTIONS:
        if isinstance(data.get(key), str):
            name = data[key]
            relative = Path(name)
            windows = PureWindowsPath(name)
            if relative.is_absolute() or windows.drive or windows.root or ".." in relative.parts or ".." in windows.parts:
                raise ValueError("Referenced input must stay within the request directory")
            reference = (root / relative).resolve()
            if not reference.is_relative_to(root):
                raise ValueError("Referenced input must stay within the request directory")
            sources.append(reference)
            data[key] = load_evidence(reference) if key == "evidence" else read_document(reference)
    return data, sources


def assessment_inputs(args):
    paths = [getattr(args, name) for name in ("cluster", "evidence", "policy", "allocation")]
    if args.request:
        if any(paths):
            raise ValueError("--request cannot be combined with separate input files")
        data, sources = load_request(args.request)
    else:
        if not all(paths) or not args.as_of:
            raise ValueError("Provide --request or all four input files and --as-of")
        sources = paths
        data = {key: load_evidence(path) if key == "evidence" else read_document(path)
                for key, path in zip(SECTIONS, paths, strict=True)}
    if args.as_of is not None:
        data["as_of"] = args.as_of
    return checked_request(data), sources


def validate_input(path, kind):
    if kind == "request":
        data, _ = load_request(path)
        checked_request(data)
    elif kind == "snapshot":
        InfrastructureSnapshot.model_validate(read_document(path))
    elif kind == "evidence":
        load_evidence(path)
    elif kind == "policy":
        validate_policy(WorkloadPolicy.model_validate(read_document(path)))
    elif kind == "allocation":
        CandidateAllocation.model_validate(read_document(path))
    else:
        raise ValueError("Select an explicit schema type")
