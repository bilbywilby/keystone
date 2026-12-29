"""#M3-8: Evidence vault integrity badge computation (local, deterministic)."""
from __future__ import annotations

import hashlib
from typing import Any, Dict, List, Optional


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _badge(status: str) -> Dict[str, str]:
    # Color-independent labels for M3 UI (icon/text should accompany color).
    return {
        "verified": {"label": "Verified", "tone": "success", "icon": "verified"},
        "mismatch": {"label": "Mismatch", "tone": "error", "icon": "error"},
        "unverified": {"label": "Unverified", "tone": "warning", "icon": "help"},
        "missing": {"label": "Missing", "tone": "error", "icon": "missing"},
    }.get(status, {"label": "Unknown", "tone": "warning", "icon": "help"})


def artifact_status(filename: str, content: bytes, expected_sha256: Optional[str] = None, previous_hash: str = "") -> Dict[str, Any]:
    """Return a vault artifact record with integrity badge status."""
    if not isinstance(filename, str) or not filename.strip():
        raise ValueError("filename is required")
    if not isinstance(content, (bytes, bytearray)):
        raise ValueError("content must be bytes")
    actual = sha256_bytes(bytes(content))
    expected = (expected_sha256 or "").strip().lower() or None
    if expected is None:
        status = "unverified"
    elif actual == expected:
        status = "verified"
    else:
        status = "mismatch"
    chain_input = f"{previous_hash}|{filename}|{actual}".encode("utf-8")
    chain_hash = hashlib.sha256(chain_input).hexdigest()
    return {
        "schema_version": "1.1",
        "filename": filename,
        "sha256": actual,
        "expected_sha256": expected,
        "bytes": len(content),
        "status": status,
        "badge": _badge(status),
        "previous_hash": previous_hash,
        "chain_hash": chain_hash,
    }


def verify_chain(artifacts: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Verify a sequence of artifact records produced by artifact_status."""
    prev = ""
    broken_at: Optional[int] = None
    for idx, art in enumerate(artifacts):
        if not isinstance(art, dict):
            broken_at = idx
            break
        filename = str(art.get("filename") or "")
        actual = str(art.get("sha256") or "")
        expected_prev = str(art.get("previous_hash") or "")
        expected_chain = str(art.get("chain_hash") or "")
        chain_hash = hashlib.sha256(f"{prev}|{filename}|{actual}".encode("utf-8")).hexdigest()
        if expected_prev != prev or expected_chain != chain_hash:
            broken_at = idx
            break
        prev = chain_hash
    return {
        "schema_version": "1.1",
        "ok": broken_at is None,
        "broken_at": broken_at,
        "count": len(artifacts),
        "head": prev if broken_at is None else None,
        "badge": _badge("verified" if broken_at is None else "mismatch"),
    }
