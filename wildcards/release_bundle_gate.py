"""#9 Reproducible offline release/bundle gate helpers (stdlib-only)."""
from __future__ import annotations
import hashlib, json
from pathlib import Path
from typing import Any, Dict, List


def verify_manifest_entries(root: Path, manifest_path: Path) -> Dict[str, Any]:
    root=Path(root); manifest_path=Path(manifest_path)
    issues=[]; checked=0
    for line in manifest_path.read_text(encoding='utf-8').splitlines():
        if not line.strip(): continue
        digest, rel = line.split('  ',1)
        p=(root/rel)
        if p.is_symlink() or not p.is_file():
            issues.append({'code':'MISSING_OR_SYMLINK','path':rel}); continue
        actual=hashlib.sha256(p.read_bytes()).hexdigest()
        if actual != digest:
            issues.append({'code':'DIGEST_MISMATCH','path':rel})
        checked += 1
    return {'ok': len(issues)==0, 'checked': checked, 'issues': issues}
