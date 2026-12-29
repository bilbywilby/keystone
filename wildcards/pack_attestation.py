"""Pack/bundle attestation and strict-mode verification (stdlib-only).

Binds manifest sha256 + rules_version + metadata into a verification record.
Uses SHA-256/HMAC-SHA256 (stdlib). Refuses unverified packs in strict mode.

Note: this provides keyed/hash attestation; Ed25519 signature verification
requires an external verifier and is not implemented here.
"""
from __future__ import annotations

import hashlib
import hmac
import json
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

from .atomic_io import atomic_write_text

__all__ = ["build_attestation", "verify_attestation", "require_verified_pack"]


def _canon(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_attestation(
    *,
    manifest_path: Path,
    rules_version: str,
    pack_id: str,
    metadata: Optional[Dict[str, Any]] = None,
    hmac_key: Optional[bytes] = None,
) -> Dict[str, Any]:
    """Build an attestation record for a manifest/rules pack."""
    manifest_bytes = Path(manifest_path).read_bytes()
    manifest_sha256 = _sha256_hex(manifest_bytes)
    body = {
        "schema_version": "1.0",
        "pack_id": pack_id,
        "rules_version": rules_version,
        "manifest_sha256": manifest_sha256,
        "metadata": metadata or {},
    }
    body["attestation_sha256"] = _sha256_hex(_canon(body).encode("utf-8"))
    if hmac_key:
        body["hmac_sha256"] = hmac.new(hmac_key, body["attestation_sha256"].encode("utf-8"), hashlib.sha256).hexdigest()
    return body


def verify_attestation(
    attestation: Mapping[str, Any],
    *,
    manifest_path: Optional[Path] = None,
    hmac_key: Optional[bytes] = None,
) -> Dict[str, Any]:
    """Verify attestation integrity; returns {ok, reasons}."""
    reasons: list[str] = []
    required = ["pack_id", "rules_version", "manifest_sha256", "attestation_sha256"]
    for k in required:
        if not attestation.get(k):
            reasons.append(f"missing_{k}")
    if reasons:
        return {"ok": False, "reasons": reasons}
    body = {
        "schema_version": attestation.get("schema_version", "1.0"),
        "pack_id": attestation["pack_id"],
        "rules_version": attestation["rules_version"],
        "manifest_sha256": attestation["manifest_sha256"],
        "metadata": attestation.get("metadata") or {},
    }
    expected = _sha256_hex(_canon(body).encode("utf-8"))
    if not hmac.compare_digest(str(attestation.get("attestation_sha256")), expected):
        reasons.append("attestation_sha256_mismatch")
    if manifest_path is not None:
        actual = _sha256_hex(Path(manifest_path).read_bytes())
        if not hmac.compare_digest(actual, str(attestation["manifest_sha256"])):
            reasons.append("manifest_sha256_mismatch")
    if hmac_key is not None:
        expected_mac = hmac.new(hmac_key, str(attestation["attestation_sha256"]).encode("utf-8"), hashlib.sha256).hexdigest()
        got = str(attestation.get("hmac_sha256", ""))
        if not got or not hmac.compare_digest(got, expected_mac):
            reasons.append("hmac_sha256_mismatch_or_missing")
    return {"ok": len(reasons) == 0, "reasons": reasons}


def require_verified_pack(
    attestation: Mapping[str, Any],
    *,
    manifest_path: Optional[Path] = None,
    hmac_key: Optional[bytes] = None,
    strict: bool = True,
    allow_unverified: bool = False,
) -> Dict[str, Any]:
    """Fail closed in strict mode unless attestation verifies.

    allow_unverified=True is only honored when strict=False and must be surfaced.
    """
    result = verify_attestation(attestation, manifest_path=manifest_path, hmac_key=hmac_key)
    provenance = (attestation.get("metadata") or {}).get("provenance")
    unverified = provenance == "UNVERIFIED_PLACEHOLDER"
    if strict and (not result["ok"] or unverified):
        reasons = list(result["reasons"])
        if unverified:
            reasons.append("unverified_placeholder")
        raise ValueError("Pack verification failed: " + ", ".join(reasons or ["unknown"]))
    if (not strict) and allow_unverified and (not result["ok"] or unverified):
        result = {**result, "allowed_unverified": True, "warning": "UNVERIFIED_PACK_ALLOWED"}
    else:
        result = {**result, "allowed_unverified": False}
    return result
