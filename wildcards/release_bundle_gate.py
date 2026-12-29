"""#9 Reproducible offline release/bundle gate helpers (stdlib-only)."""
from __future__ import annotations
import hashlib, json
from pathlib import Path
from typing import Any, Dict, List


def verify_manifest_entries(root: Path, manifest_path: Path) -> Dict[str, Any]:
    root = Path(root).resolve()
    manifest_path = Path(manifest_path)
    issues: List[Dict[str, Any]] = []
    checked = 0
    seen: set[str] = set()
    for lineno, line in enumerate(manifest_path.read_text(encoding='utf-8').splitlines(), start=1):
        if not line.strip():
            continue
        if '  ' not in line:
            issues.append({'code': 'MALFORMED_LINE', 'line': lineno})
            continue
        digest, rel = line.split('  ', 1)
        digest = digest.strip().lower()
        rel = rel.strip()
        if len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest):
            issues.append({'code': 'BAD_DIGEST_FORMAT', 'line': lineno, 'path': rel})
            continue
        if not rel or rel.startswith('/') or rel.startswith('\\') or '..' in Path(rel).parts:
            issues.append({'code': 'UNSAFE_PATH', 'line': lineno, 'path': rel})
            continue
        if rel in seen:
            issues.append({'code': 'DUPLICATE_PATH', 'line': lineno, 'path': rel})
            continue
        seen.add(rel)
        p = (root / rel)
        try:
            rp = p.resolve()
        except Exception:
            issues.append({'code': 'UNRESOLVABLE_PATH', 'line': lineno, 'path': rel})
            continue
        if root not in rp.parents and rp != root:
            issues.append({'code': 'PATH_ESCAPE', 'line': lineno, 'path': rel})
            continue
        if p.is_symlink() or not p.is_file():
            issues.append({'code': 'MISSING_OR_SYMLINK', 'path': rel})
            continue
        actual = hashlib.sha256(p.read_bytes()).hexdigest()
        if actual != digest:
            issues.append({'code': 'DIGEST_MISMATCH', 'path': rel})
        checked += 1
    return {'ok': len(issues) == 0, 'checked': checked, 'issues': issues}
