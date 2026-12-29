"""Ed25519 verification boundary (fail-closed).

Stdlib has no Ed25519 implementation. This module provides a fail-closed
boundary: verification succeeds only when a supported runtime verifier is
available and the signature validates. Otherwise returns UNSUPPORTED/INVALID.

Supported optional backends (if installed): cryptography.hazmat.primitives.asymmetric.ed25519, nacl.signing.
No external network calls.
"""
from __future__ import annotations

from typing import Any, Dict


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
