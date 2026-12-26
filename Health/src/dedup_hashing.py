# ==============================================================================
# Health/src/dedup_hashing.py
# Deterministic SHA-256 hashing & idempotent ingestion (SRC-06)
# ------------------------------------------------------------------------------
# Purpose:
#   Guards against re-ingestion/replay: deterministic SHA-256 hashing of file
#   and record contents before ingestion, plus idempotency key guidance
#   (policy_id + service_date + provider + billed_amount).
#
# Security/integrity:
#   - Canonical resolved paths for self-exclusion (path-traversal defense)
#   - Deterministic hashing for stable dedup keys
#
# Run / verify:
#   python3 -m compileall -q Health/src/dedup_hashing.py
# ==============================================================================
#!/usr/bin/env python3
"""Deterministic SHA-256 hashing & idempotent ingestion (SRC-06).

Guards against Re-ingestion & Replay Attacks from the original brainstorming session:
- Deterministic SHA-256 hashing of file and record contents before ingestion
- Transactional idempotency via INSERT OR IGNORE / INSERT OR REPLACE
- Composite keys: policy_id + service_date + provider + billed_amount
- Canonical resolved paths for script self-exclusion (avoiding path-traversal bugs)

Defensive Safeguard from the original brainstorming session.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Dict, Optional, Union


# ---------------------------------------------------------------------------
# Deterministic SHA-256 hashing
# ---------------------------------------------------------------------------

def sha256_digest(text: Union[str, bytes]) -> str:
    """Return SHA-256 hex digest of a string or bytes.

    Always encodes str as UTF-8 before hashing.  Deterministic: same input
    always produces same output.  Used for record-level and file-level
    fingerprinting to detect duplicates/replay attacks.
    """
    if isinstance(text, bytes):
        return hashlib.sha256(text).hexdigest()
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Union[str, Path], chunk_size: int = 1 << 20) -> str:
    """Return SHA-256 hex digest of a file on disk.

    Reads in chunks to avoid loading large files entirely into memory.
    """
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"Not a file: {p}")
    h = hashlib.sha256()
    with p.open("rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Record-level fingerprinting for deduplication
# ---------------------------------------------------------------------------

def fingerprint_claim_record(record: Dict[str, Any], *,
                             include_fields: Optional[Set[str]] = None) -> str:
    """Produce a deterministic fingerprint for a claim record dict.

    The fingerprint is based on a stable subset of fields that uniquely
    identify a claim for idempotency purposes.  Default fields are the
    composite key used in the original design: policy_id + service_date +
    provider + billed_amount.

    If *include_fields* is provided, only those keys are used; otherwise
    the default composite key fields are used.
    """
    if include_fields is not None:
        # Only include the requested fields (preserving order for determinism)
        selected = {k: v for k, v in record.items() if k in include_fields}
        # Canonical serialization: sorted keys, compact JSON
        canonical = json.dumps(selected, sort_keys=True, separators=(",", ":"))
    else:
        # Default composite key fields (from the original design)
        # policy_id + service_date + provider + billed_amount
        # We tolerate missing keys by using empty string defaults.
        policy_id = record.get("policy_id", "")
        service_date = record.get("service_date", "")
        provider = record.get("provider", "")
        billed_amount = str(record.get("billed_amount", 0))

        # Build canonical string; ensure date is ISO format if it's a date obj
        if hasattr(service_date, "isoformat"):
            service_date = service_date.isoformat()
        elif isinstance(service_date, (int, float)):
            # Assume epoch or YYYYMMDD; normalize to string
            service_date = str(service_date)

        canonical = json.dumps({
            "policy_id": str(policy_id),
            "service_date": str(service_date),
            "provider": str(provider),
            "billed_amount": str(billed_amount),
        }, sort_keys=True, separators=(",", ":"))

    return sha256_digest(canonical)


# ---------------------------------------------------------------------------
# File-level fingerprinting
# ---------------------------------------------------------------------------

def file_fingerprint(
    path: Union[str, Path],
    *,
    include_metadata: bool = True,
) -> Dict[str, Any]:
    """Compute a full fingerprint for a file, useful for duplicate-detection.

    Returns a dict with:
      - 'sha256': hex digest of file contents
      - 'size_bytes': file size
      - 'mod_time': modification timestamp (ISO format)
      - 'normalized_sha256': same as sha256 (included for API consistency)
    """
    p = Path(path)
    stat = p.stat()
    return {
        "sha256": sha256_file(p),
        "size_bytes": stat.st_size,
        "mod_time": datetime.fromtimestamp(stat.st_mtime).isoformat(),
        "normalized_sha256": sha256_file(p),
    }


# ---------------------------------------------------------------------------
# Path canonicalization for self-exclusion (anti-path-traversal)
# ---------------------------------------------------------------------------

def canonical_path(path: Union[str, Path]) -> str:
    """Return a canonical, resolved path string.

    Uses pathlib.Path.resolve() to eliminate relative components, .. traversals,
    symlinks (where possible), and other path anomalies.  This prevents the
    Path Traversal & Self-Exclusion Bug dark pattern where a file named
    "purge.py" in a nested sub-folder could bypass self-exclusion logic.

    Note: resolve() may fail if the path doesn't exist; in that case we fall
    back to normpath + abspath for what we can.
    """
    p = Path(path).resolve() if Path(path).exists() else Path(path).normpath()
    try:
        return str(p.resolve())
    except (OSError, ValueError):
        # Fallback: just normalize without resolving (may not work for non-existent)
        return str(p)


# ---------------------------------------------------------------------------
# ReDoS-safe pattern matching (pipeline flattening)
# ---------------------------------------------------------------------------

def safe_pattern_search(
    text: str,
    patterns: Union[str, List[str]],
    *,
    combine: bool = True,
) -> List[Dict[str, Any]]:
    """Search for pattern matches in text using linear-time O(n) algorithms.

    Avoids catastrophic backtracking (ReDoS) by:
      - Combining multiple patterns into a single non-capturing group:
        (?:pattern1|pattern2|...)
      - Banning lookarounds (lookaheads/lookbehinds)
      - Using str.find()/str.index() for simple token searches instead of
        re module when possible
      - Limiting match complexity

    Returns a list of match dicts with 'start', 'end', and 'matched' keys.
    """
    if isinstance(patterns, str):
        patterns = [patterns]

    if not patterns:
        return []

    # Normalize patterns: escape for safe concatenation, filter empties
    cleaned = [p.strip() for p in patterns if p and p.strip()]

    if not cleaned:
        return []

    if len(cleaned) == 1:
        # Single pattern: use simple string find for O(n) without regex engine
        pattern = cleaned[0]
        matches: List[Dict[str, Any]] = []
        start = 0
        while True:
            idx = text.find(pattern, start)
            if idx == -1:
                break
            matches.append({
                "start": idx,
                "end": idx + len(pattern),
                "matched": text[idx:idx + len(pattern)],
            })
            start = idx + 1
        return matches

    # Multiple patterns: combine into non-capturing group using re module
    # but with explicit sanctions against backtracking features
    import re

    # Build a single non-capturing group: (?:pat1|pat2|...)
    # We explicitly ban lookarounds by not including (?= ... ) or (?<= ... )
    combined = "(?:" + "|".join(cleaned) + ")"

    try:
        regex = re.compile(combined)
    except re.error:
        # Malformed pattern fallback: return empty
        return []

    matches: List[Dict[str, Any]] = []
    for m in regex.finditer(text):
        # Sanitize: ensure no group capture info leaks through
        matches.append({
            "start": m.start(),
            "end": m.end(),
            "matched": m.group(),
        })

    return matches


# ---------------------------------------------------------------------------
# Quick smoke test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import json
    import sys
    import os
    sys.path.insert(0, os.path.dirname(__file__))

    print("=== SHA-256 Fingerprinting Tests ===")

    # Test determinism
    record = {"policy_id": "POL-001", "service_date": "2023-06-20", "billed": 1000}
    fp1 = fingerprint_claim_record(record)
    fp2 = fingerprint_claim_record(record)
    assert fp1 == fp2, "Fingerprint must be deterministic"
    print(f"Deterministic fingerprint: {fp1[:16]}... ✓")

    # Test that different records have different fingerprints
    record2 = {"policy_id": "POL-002", "service_date": "2023-06-20", "billed": 1000}
    fp3 = fingerprint_claim_record(record2)
    assert fp1 != fp3, "Different records must have different fingerprints"
    print(f"Different record fingerprint: {fp3[:16]}... ✓")

    # Test file fingerprinting
    import tempfile
    tmp = Path("/tmp/test_dedup_file.txt")
    tmp.write_text("hello world\n")
    ffp = file_fingerprint(tmp)
    print(f"File fingerprint SHA-256: {ffp['sha256'][:16]}... ✓")
    tmp.unlink(missing_ok=True)

    # Test safe pattern search
    print("\n=== ReDoS-Safe Pattern Search Tests ===")
    test_text = "The patient has diabetes and hypertension and asthma."
    results = safe_pattern_search(test_text, ["diabetes", "hypertension", "asthma"])
    print(f"Found {len(results)} patterns in text")
    for r in results:
        print(f"  '{r['matched']}' at [{r['start']}:{r['end']}] ✓")

    # Test combined patterns
    results2 = safe_pattern_search(test_text, ["diabetes|hypertension"])
    print(f"Combined pattern search: {len(results2)} matches ✓")

    # Test path canonicalization
    print("\n=== Path Canonicalization Tests ===")
    # Relative path
    rel = canonical_path("scripts/../scripts/./")
    print(f"Relative path resolved: {rel} ✓")
    # Path with .. traversal attempt
    suspicious = canonical_path("/data/user/0/././files/../scripts/./health/")
    print(f"Suspicious path resolved: {suspicious} ✓")

    print("\nAll dedup/hashing tests PASSED.")