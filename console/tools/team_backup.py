"""Offline encrypted vault backup/restore. Stop the service before use."""
import argparse
import base64
import hashlib
import json
import os
import shutil
from pathlib import Path

from team_server import IDENT, Vault, private_file


def backup(source, destination, key):
    vault = Vault(source, key)
    target = Path(destination)
    target.mkdir(mode=0o700, exist_ok=False)
    manifest = {}
    for path in sorted(vault.root.glob("*.enc")):
        if not IDENT.fullmatch(path.stem):
            raise ValueError("Unexpected vault filename")
        private_file(path)
        vault.load(path.stem)  # Authenticate project ciphertext before backup.
        raw = path.read_bytes()
        dest = target / path.name
        with os.fdopen(os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as handle:
            handle.write(raw)
        manifest[path.name] = hashlib.sha256(raw).hexdigest()
    with os.fdopen(os.open(target / "manifest.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as handle:
        json.dump(manifest, handle, sort_keys=True)
    return len(manifest)


def restore(source, destination, key):
    root = Path(source)
    if root.is_symlink():
        raise ValueError("Backup directory must not be a symlink")
    private_file(root / "manifest.json")
    manifest = json.loads((root / "manifest.json").read_text())
    if not isinstance(manifest, dict) or len(manifest) > 100:
        raise ValueError("Invalid backup manifest")
    vault = Vault(root, key)
    for name, digest in manifest.items():
        path = Path(name)
        if path.name != name or path.suffix != ".enc" or not IDENT.fullmatch(path.stem):
            raise ValueError("Invalid backup filename")
        original = root / name
        private_file(original)
        if hashlib.sha256(original.read_bytes()).hexdigest() != digest:
            raise ValueError("Backup digest mismatch")
        vault.load(path.stem)  # Verifies key and project binding; no plaintext exports.
    target = Path(destination)
    target.mkdir(mode=0o700, exist_ok=False)
    for name in manifest:
        shutil.copyfile(root / name, target / name)
        (target / name).chmod(0o600)
    return len(manifest)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("operation", choices=("backup", "restore"))
    p.add_argument("source")
    p.add_argument("destination")
    args = p.parse_args()
    key = base64.urlsafe_b64decode(os.environ["FABRICWISE_DATA_KEY"])
    if len(key) != 32:
        raise SystemExit("Invalid vault key")
    try:
        count = (backup if args.operation == "backup" else restore)(args.source, args.destination, key)
    except Exception:
        raise SystemExit("Operation failed; inspect private storage and permissions. Do not use a partial backup.") from None
    print(f"{count} encrypted project files verified.")
