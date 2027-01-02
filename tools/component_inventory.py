"""Inventory installed Python runtime closure and console npm lock for release review."""
import importlib.metadata
import json
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parents[1]


def inventory():
    roots = ["pydantic", "PyYAML", "networkx", "fastapi", "uvicorn", "cryptography"]
    pending = list(roots)
    packages = {}
    while pending:
        name = pending.pop()
        canonical = canonicalize_name(name)
        if canonical in packages:
            continue
        dist = importlib.metadata.distribution(name)
        packages[canonical] = dist.version
        for item in dist.requires or []:
            req = Requirement(item)
            if req.marker is None or req.marker.evaluate({"extra": ""}):
                pending.append(req.name)
    lock = json.loads((ROOT / "console/package-lock.json").read_text())
    js = [{"path": path, "version": item.get("version")} for path, item in lock["packages"].items()
          if path and item.get("version")]
    return {"format": "fabricwise-component-inventory-1", "python": packages, "npm_lock_packages": js,
            "notice": "Local runtime closure and lock metadata; not a signed cross-platform SBOM or vulnerability scan."}


if __name__ == "__main__":
    print(json.dumps(inventory(), indent=2, sort_keys=True))
