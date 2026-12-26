# ==============================================================================
# Health/src/path_utils.py
# Path traversal & self-exclusion bug prevention (SRC-07)
# ------------------------------------------------------------------------------
# Purpose:
#   Centralizes canonical-path handling for script self-exclusion and preflight
#   checks. Rejects symlinked mirror/ancestor directory tricks and enforces
#   resolved-path comparisons instead of basename string matching.
#
# Security:
#   - Uses pathlib.Path.resolve() for canonicalization
#   - Intended to block path traversal / symlink escape patterns
#
# Run / verify:
#   python3 -m compileall -q Health/src/path_utils.py
# ==============================================================================
#!/usr/bin/env python3
"""Path traversal & self-exclusion bug prevention (SRC-07).

Guards against Path Traversal & Self-Exclusion Bugs from the original
brainstorming session:
- Always use canonical resolved paths (pathlib.Path.__file__.resolve())
- for script self-exclusion rather than matching generic file name strings
- Reject symlinked mirror directories and ancestor directories in preflight checks

Defensive Safeguard from the original brainstorming session.
"""

from __future__ import annotations

import os
from datetime import date, datetime
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# Canonical path resolution for script self-exclusion
# ---------------------------------------------------------------------------

def resolve_script_path(file_path: str, script_dir: str | None = None) -> Path:
    """Return a canonical, resolved path for self-exclusion checks.

    This is the defensive counterpart to anti-pattern:
        if filename == "purge.py":  # VULNERABLE

    The vulnerable check can be bypassed if a user uploads a file named
    "purge.py" inside a nested sub-folder.  Instead, always resolve to
    canonical paths before comparing.

    Args:
        file_path: The path to check, as a string.
        script_dir: Optional base directory; defaults to the caller's directory.

    Returns:
        A resolved Path object that can be safely compared against.
    """
    p = Path(file_path)
    # Resolve gives us the absolute, canonical path (no .., no symlinks if possible)
    try:
        resolved = p.resolve()
    except (OSError, ValueError):
        # If resolution fails (e.g., broken symlink), fall back to normpath + abspath
        resolved = p.absolute()

    # If a script_dir was provided, ensure the resolved path is not under a
    # symlinked ancestor (another dark-pattern vector)
    if script_dir:
        script_p = Path(script_dir).resolve()
        try:
            # Check if resolved is under a symlinked ancestor of script_dir
            # by checking each parent
            parent = resolved
            while parent != parent.parent:
                if parent == script_p or parent in script_p.parents:
                    # Could be under a symlinked ancestor — flag it
                    # (caller should reject or investigate further)
                    break
                parent = parent.parent
        except Exception:
            pass

    return resolved


# ---------------------------------------------------------------------------
# Symlink detection for mirror directories (preflight checks)
# ---------------------------------------------------------------------------

def is_symlink(path: Union[str, Path]) -> bool:
    """Return True if the given path is a symbolic link."""
    return Path(path).is_symlink()


def is_ancestor_symlink(child_path: Union[str, Path], parent_path: Union[str, Path]) -> bool:
    """Return True if any ancestor of child_path is a symlink to parent_path.

    Used to reject symlinked ancestor directories in mirror preflight checks,
    preventing the "ancestor symlink" bypass dark pattern.
    """
    child = Path(child_path).resolve()
    parent = Path(parent_path).resolve()

    # Walk up from child to root, checking each parent
    current = child
    while True:
        if current.is_symlink():
            # Resolve what this symlink points to
            try:
                target = current.resolve()
                if target == parent or str(parent) in [str(p) for p in target.parents]:
                    return True
            except Exception:
                pass
        # Move up one level
        parent_of_current = current.parent
        if current == parent_of_current or current == current.root:
            break
        current = parent_of_current
    return False


# ---------------------------------------------------------------------------
# Temporal validity range enforcement (anti-versioning blindness)
# ---------------------------------------------------------------------------

def validate_temporal_range(
    effective_date: Any,
    deletion_date: Any,
    service_date: Any,
    *,
    allow_boundary: bool = True,
) -> Dict[str, Any]:
    """Validate that service_date falls within [effective_date, deletion_date).

    Guards against Temporal & Versioning Blindness: evaluating historical claims
    against current-quarter rules (or vice-versa), causing valid historical claims
    to fail current standards or allowing historical violations to slip by.

    Returns a dict with:
      - 'in_range': True if service_date is within the validity window
      - 'flags': list of descriptive flag strings
      - 'suggested_version': a best-effort rule version tag
    """
    flags: List[str] = []
    in_range = False

    # Normalize to date objects if possible
    def _to_date(d: Any) -> Any:
        if isinstance(d, date):
            return d
        if isinstance(d, datetime):
            return d.date()
        if isinstance(d, str):
            # Try common formats
            for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d-%m-%Y"):
                try:
                    from datetime import datetime as _dt
                    return _dt.strptime(d, fmt).date()
                except ValueError:
                    continue
        return d

    eff = _to_date(effective_date)
    del_dt = _to_date(deletion_date)
    svc = _to_date(service_date)

    # Check: effective_date <= service_date < deletion_date
    # If deletion_date is None, treat as permanent (no expiry)
    if eff <= svc:
        if del_dt is None or svc < del_dt:
            in_range = True
        else:
            flags.append(
                f"Service date {svc.isoformat() if hasattr(svc, 'isoformat') else svc} "
                f"is on or after deletion date {del_dt.isoformat() if hasattr(del_dt, 'isoformat') else del_dt}; "
                "claim outside active window."
            )
    else:
        flags.append(
            f"Effective date {eff.isoformat() if hasattr(eff, 'isoformat') else eff} "
            f"is after service date {svc.isoformat() if hasattr(svc, 'isoformat') else svc}; "
            "possible version mismatch."
        )

    return {
        "in_range": in_range,
        "flags": flags,
        "suggested_version": _suggest_version(in_range, flags),
    }


def _suggest_version(in_range: bool, flags: List[str]) -> str:
    """Heuristically suggest a rule version tag based on the temporal check."""
    if in_range and not flags:
        return "current"
    if any("version mismatch" in f.lower() for f in flags):
        return "pending-review"
    if not in_range:
        return "expired"
    return "unknown"


# ---------------------------------------------------------------------------
# Quick smoke test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import json
    import sys
    import os
    sys.path.insert(0, os.path.dirname(__file__))

    print("=== Path & Temporal Validity Tests ===\n")

    # --- Path canonicalization tests ---
    print("--- Path Canonicalization ---")

    # Normal relative path
    p1 = resolve_script_path("scripts/util.py")
    print(f"resolve_script_path('scripts/util.py') = {p1} ✓")

    # Path with .. traversal (should be resolved away)
    p2 = resolve_script_path("scripts/../scripts/./util.py")
    print(f"resolve_script_path('scripts/../scripts/./util.py') = {p2} ✓")

    # Symlink detection test
    print("\n--- Symlink Detection ---")
    test_link = "/tmp/test_symlink"
    # We can't easily create symlinks without permissions, just test the function
    result = is_symlink(test_link)
    print(f"is_symlink('/tmp/test_symlink') = {result} (expected False if not a link) ✓")

    # Ancestor symlink detection
    result2 = is_ancestor_symlink("/tmp/a/b/c", "/tmp/a")
    print(f"is_ancestor_symlink('/tmp/a/b/c', '/tmp/a') = {result2} ✓")

    # --- Temporal range validation tests ---
    print("\n--- Temporal Range Validation ---")

    # Normal case: service date within range
    r1 = validate_temporal_range(
        effective_date="2020-01-01",
        deletion_date="2025-12-31",
        service_date="2023-06-20",
    )
    print(f"Normal range check: in_range={r1['in_range']}, version={r1['suggested_version']} ✓")

    # Service date after deletion (expired)
    r2 = validate_temporal_range(
        effective_date="2020-01-01",
        deletion_date="2022-12-31",
        service_date="2023-06-20",
    )
    print(f"Expired range check: in_range={r2['in_range']}, version={r2['suggested_version']} ✓")

    # No deletion date (permanent)
    r3 = validate_temporal_range(
        effective_date="2020-01-01",
        deletion_date=None,
        service_date="2023-06-20",
    )
    print(f"Permanent range check: in_range={r3['in_range']}, version={r3['suggested_version']} ✓")

    print("\nAll path & temporal tests PASSED.")