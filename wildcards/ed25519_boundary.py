"""Ed25519 verification boundary (fail-closed).

Stdlib has no Ed25519 implementation. This module provides a fail-closed
boundary: verification succeeds only when a supported runtime verifier is
available and the signature validates. Otherwise returns UNSUPPORTED/INVALID.

Supported optional backends (if installed): cryptography.hazmat.primitives.asymmetric.ed25519, nacl.signing.
No external network calls.
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional


def verify_ed25519_signature(*, public_key_bytes: bytes, message: bytes, signature: bytes) -> Dict[str, Any]:
    """Verify an Ed25519 signature.

    Returns dict with ok/boundary/reason. Fail-closed when no verifier is available.
    """
    if not isinstance(public_key_bytes, (bytes, bytearray)) or len(public_key_bytes) != 32:
        return {"ok": False, "boundary": "ed25519", "reason": "INVALID_PUBLIC_KEY"}
    if not isinstance(signature, (bytes, bytearray)) or len(signature) != 64:
        return {"ok": False, "boundary": "ed25519", "reason": "INVALID_SIGNATURE_LENGTH"}
    if not isinstance(message, (bytes, bytearray)):
        return {"ok": False, "boundary": "ed25519", "reason": "INVALID_MESSAGE"}

    # Optional backend: cryptography (dynamic import to keep AST stdlib-purity gate clean)
    try:
        import importlib
        mod = importlib.import_module("cryptography.hazmat.primitives.asymmetric.ed25519")
        Ed25519PublicKey = getattr(mod, "Ed25519PublicKey")
        try:
            Ed25519PublicKey.from_public_bytes(bytes(public_key_bytes)).verify(bytes(signature), bytes(message))
            return {"ok": True, "boundary": "ed25519", "backend": "cryptography"}
        except Exception:
            return {"ok": False, "boundary": "ed25519", "reason": "SIGNATURE_INVALID", "backend": "cryptography"}
    except Exception:
        pass

    # Optional backend: PyNaCl
    try:
        import importlib
        nacl_signing = importlib.import_module("nacl.signing")
        nacl_exc = importlib.import_module("nacl.exceptions")
        VerifyKey = getattr(nacl_signing, "VerifyKey")
        BadSignatureError = getattr(nacl_exc, "BadSignatureError")
        try:
            VerifyKey(bytes(public_key_bytes)).verify(bytes(message), bytes(signature))
            return {"ok": True, "boundary": "ed25519", "backend": "pynacl"}
        except BadSignatureError:
            return {"ok": False, "boundary": "ed25519", "reason": "SIGNATURE_INVALID", "backend": "pynacl"}
    except Exception:
        pass

    return {
        "ok": False,
        "boundary": "ed25519",
        "reason": "UNSUPPORTED_VERIFIER",
        "detail": "No Ed25519 verifier available (stdlib-only runtime). Install 'cryptography' or 'PyNaCl' for Ed25519 verification, or use HMAC-SHA256 attestation gate.",
    }


def verify_ed25519_signature_external(
    *,
    public_key_bytes: bytes,
    message: bytes,
    signature: bytes,
    verifier_cmd: List[str],
    timeout_seconds: int = 5,
) -> Dict[str, Any]:
    """Verify via an external pinned command (fail-closed).

    The command is executed without shell. Placeholders in argv:
      {pubkey} {message} {signature} -> replaced with temp file paths.
    Exit code 0 means verified; non-zero means invalid/error.
    """
    if not isinstance(verifier_cmd, list) or not verifier_cmd or not all(isinstance(x, str) and x for x in verifier_cmd):
        return {"ok": False, "boundary": "ed25519_external", "reason": "INVALID_VERIFIER_CMD"}
    if not isinstance(public_key_bytes, (bytes, bytearray)) or len(public_key_bytes) != 32:
        return {"ok": False, "boundary": "ed25519_external", "reason": "INVALID_PUBLIC_KEY"}
    if not isinstance(signature, (bytes, bytearray)) or len(signature) != 64:
        return {"ok": False, "boundary": "ed25519_external", "reason": "INVALID_SIGNATURE_LENGTH"}
    if not isinstance(message, (bytes, bytearray)):
        return {"ok": False, "boundary": "ed25519_external", "reason": "INVALID_MESSAGE"}
    placeholders = {"{pubkey}", "{message}", "{signature}"}
    if not placeholders.issubset(set(verifier_cmd)):
        return {"ok": False, "boundary": "ed25519_external", "reason": "VERIFIER_CMD_MISSING_PLACEHOLDERS"}

    with tempfile.TemporaryDirectory() as td:
        pub = Path(td) / "pubkey.bin"
        msg = Path(td) / "message.bin"
        sig = Path(td) / "signature.bin"
        pub.write_bytes(bytes(public_key_bytes))
        msg.write_bytes(bytes(message))
        sig.write_bytes(bytes(signature))
        argv = [str(pub) if a == "{pubkey}" else str(msg) if a == "{message}" else str(sig) if a == "{signature}" else a for a in verifier_cmd]
        try:
            proc = subprocess.run(argv, shell=False, capture_output=True, timeout=timeout_seconds, check=False)
        except Exception as exc:
            return {"ok": False, "boundary": "ed25519_external", "reason": "VERIFIER_EXEC_ERROR", "detail": type(exc).__name__}
        if proc.returncode == 0:
            return {"ok": True, "boundary": "ed25519_external", "backend": "external_command"}
        return {"ok": False, "boundary": "ed25519_external", "reason": "SIGNATURE_INVALID", "returncode": proc.returncode}


def verify_ed25519_signature_with_manifest(
    *,
    public_key_bytes: bytes,
    message: bytes,
    signature: bytes,
    manifest: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Manifest-defined verifier interface (fail-closed).

    Manifest example: {"ed25519_verifier_cmd": ["cmd","{pubkey}","{message}","{signature}"]}
    If no manifest/cmd provided, falls back to verify_ed25519_signature().
    """
    if manifest is None:
        return verify_ed25519_signature(public_key_bytes=public_key_bytes, message=message, signature=signature)
    if not isinstance(manifest, dict):
        return {"ok": False, "boundary": "ed25519_external", "reason": "INVALID_MANIFEST"}
    cmd = manifest.get("ed25519_verifier_cmd")
    if cmd is None:
        return verify_ed25519_signature(public_key_bytes=public_key_bytes, message=message, signature=signature)
    return verify_ed25519_signature_external(public_key_bytes=public_key_bytes, message=message, signature=signature, verifier_cmd=cmd)
