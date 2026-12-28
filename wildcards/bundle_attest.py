"""#3: Canonical SHA-256 manifest builder and diff gate for export bundles."""
import hashlib
import hmac
import json
from pathlib import Path
from typing import Dict

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

def build_manifest(root: Path) -> Dict[str, str]:
    entries: Dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if p.is_file() and not p.is_symlink() and p.name != "MANIFEST.sha256":
            entries[str(p.relative_to(root))] = sha256_file(p)
    return entries

def diff_manifests(old: Dict[str, str], new: Dict[str, str]) -> Dict[str, list]:
    old_k, new_k = set(old), set(new)
    return {
        "added": sorted(new_k - old_k),
        "removed": sorted(old_k - new_k),
        "changed": sorted(k for k in old_k & new_k if not hmac.compare_digest(old[k], new[k])),
    }
