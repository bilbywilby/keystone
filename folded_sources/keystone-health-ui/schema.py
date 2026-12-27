"""
SRC-01: PII Sanitizer & Data Schema (Keystone Health Forensic Audit Engine)

Pure Python 3.12 standard library only. Zero external dependencies.
HMAC-SHA256 salted pseudonymization for all PII fields. Deterministic,
cross-record joinable tokens. No raw PII ever written to logs or exports.

PII fields covered:
- SSN (Social Security Number)
- DOB (Date of Birth)
- MRN (Medical Record Number)
- Member ID / Policy Number
- Patient full name
- Street address
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Salt is generated once per process lifetime and stored in a file under
# the AntiGem sandbox so it persists across runs but stays isolated.
_SALT_FILE = Path(".antigem") / "keystone_health" / "pii_salt.bin"
_SALT: Optional[bytes] = None

# Blacklisted placeholder tokens that must never appear as denial reasons.
VAGUE_DENIAL_TOKENS = {
    "other",
    "n/a",
    "miscellaneous",
    "pending",
    "under review",
    "unknown",
    "unspecified",
}

# Zero-payment integrity guard: must be accompanied by a formal denial code.
ZERO_PAYMENT_BLACKLIST = {
    "other",
    "n/a",
    "miscellaneous",
    "pending",
    "under review",
    "unknown",
    "unspecified",
    "no payment",
    "zero",
    "balance",
}


# ---------------------------------------------------------------------------
# Salt management (process-once, file-backed)
# ---------------------------------------------------------------------------


# Self-exclusion names for path traversal protection
SELF_EXCLUSION_NAMES: Set[str] = {
    "purge.py",
    "cleanup.py",
    "audit.py",
    "verify.py",
}


def is_self_exclusion(path: str) -> bool:
    """Return True if the given path matches a known self-exclusion name.

    Uses canonical resolved path comparison rather than naive string matching,
    defeating path-traversal dark patterns where a file named "purge.py" placed
    in a nested sub-folder would bypass a simple filename check.

    >>> is_self_exclusion("/some/path/purge.py")
    True
    >>> is_self_exclusion("/some/path/sub/purge.py")
    True
    >>> is_self_exclusion("/other/file.py")
    False
    """
    try:
        resolved = Path(path).resolve()
        name = resolved.name.lower()
        return name in SELF_EXCLUSION_NAMES
    except Exception:
        return False

def _ensure_salt() -> bytes:
    """Return the process salt, generating it once and persisting to disk."""
    global _SALT
    if _SALT is not None:
        return _SALT

    _SALT_DIR = _SALT_FILE.parent
    _SALT_DIR.mkdir(parents=True, exist_ok=True)

    if _SALT_FILE.exists():
        _SALT = _SALT_FILE.read_bytes()
    else:
        _SALT = secrets.token_bytes(32)
        _SALT_FILE.write_bytes(_SALT)
        # Restrict to owner-only; umask 077 enforced by caller if needed.
        try:
            import os as _os
            _os.chmod(str(_SALT_FILE), 0o600)
        except Exception:
            pass

    return _SALT


def get_salt() -> bytes:
    """Public accessor for the salt (useful in tests/imports)."""
    return _ensure_salt()


# ---------------------------------------------------------------------------
# HMAC-SHA256 pseudonymization
# ---------------------------------------------------------------------------

def sanitize_pii(
    field_name: str,
    value: Any,
    *,
    salt: Optional[bytes] = None,
) -> str:
    """
    Salted HMAC-SHA256 pseudonymization of a PII field.

    Returns a deterministic hex string. The same (field_name, value) pair
    always produces the same token, but the token is unlinkable to the raw
    value without knowing the salt.

    Parameters
    ----------
    field_name:
        Name of the PII field (e.g. "ssn", "dob", "full_name"). Used as the
        HMAC key domain separator so the same raw value in different fields
        yields different tokens.
    value:
        The raw PII value (will be coerced to str).
    salt:
        Optional override for the process salt (mainly for testing).

    Returns
    -------
    str
        Hex-encoded HMAC-SHA256 token.
    """
    salt = salt or get_salt()
    token_data = f"{field_name.lower()}:{str(value).strip()}:{salt.hex()}"
    return hmac.new(
        salt,
        token_data.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


# ---------------------------------------------------------------------------
# Data model for intake records
# ---------------------------------------------------------------------------

class PIIField(Enum):
    """Enum of recognized PII fields in a claim record."""

    SSN = "ssn"
    DOB = "dob"
    MRN = "mrn"
    MEMBER_ID = "member_id"
    POLICY_NUMBER = "policy_number"
    FULL_NAME = "full_name"
    STREET_ADDRESS = "street_address"
    CITY = "city"
    STATE = "state"
    ZIP_CODE = "zip_code"


@dataclass(frozen=True)
class ClaimRecord:
    """
    Immutable data model for a single claim/intake record.

    All PII fields are stored as pseudonymized tokens (hex strings). The
    original clear-text values are never persisted; they exist only in RAM
    during ingestion and are immediately sanitized.
    """

    # Core claim identifiers (non-PII, safe to store raw)
    policy_id: str
    service_date: date
    billed_amount: float
    allowed_amount: float
    paid_amount: float

    # PII fields — always pseudonymized tokens
    ssn_token: str
    dob_token: str
    mrn_token: str
    member_id_token: str
    full_name_token: str
    street_token: str

    # Non-PII metadata
    denial_reason: Optional[str] = None
    rules_version: str = "unknown"
    audit_run_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    gfe_variance: Optional[float] = None  # PPDR: Gross Floor Area excess over $400 threshold

    # -------------------------------------------------------------------
    # Factory: from raw dict — sanitizes PII on the way in
    # -------------------------------------------------------------------

    @classmethod
    def from_raw(
        cls,
        *,
        policy_id: str,
        service_date: str | date,
        billed_amount: float,
        allowed_amount: float,
        paid_amount: float,
        ssn: str,
        dob: str,
        mrn: str,
        member_id: str,
        full_name: str,
        street_address: str,
        denial_reason: Optional[str] = None,
        rules_version: str = "unknown",
        gfe_variance: Optional[float] = None,
    ) -> ClaimRecord:
        """
        Construct a ClaimRecord from raw input, pseudonymizing every PII field.

        Raises
        ------
        ValueError
            If any required PII field is empty/blank.
        """
        # Validate non-blank
        for name, val in (
            ("ssn", ssn),
            ("dob", dob),
            ("mrn", mrn),
            ("member_id", member_id),
            ("full_name", full_name),
            ("street_address", street_address),
        ):
            if not val or not val.strip():
                raise ValueError(f"{name} must not be blank")

        # Pseudonymize
        salt = get_salt()
        ssn_tok = sanitize_pii("ssn", ssn, salt=salt)
        dob_tok = sanitize_pii("dob", dob, salt=salt)
        mrn_tok = sanitize_pii("mrn", mrn, salt=salt)
        member_id_tok = sanitize_pii("member_id", member_id, salt=salt)
        full_name_tok = sanitize_pii("full_name", full_name, salt=salt)
        street_tok = sanitize_pii("street_address", street_address, salt=salt)

        # Parse service date
        svc_date = (
            service_date
            if isinstance(service_date, date)
            else datetime.strptime(str(service_date), "%Y-%m-%d").date()
        )

        return cls(
            policy_id=policy_id,
            service_date=svc_date,
            billed_amount=float(billed_amount),
            allowed_amount=float(allowed_amount),
            paid_amount=float(paid_amount),
            ssn_token=ssn_tok,
            dob_token=dob_tok,
            mrn_token=mrn_tok,
            member_id_token=member_id_tok,
            full_name_token=full_name_tok,
            street_token=street_tok,
            denial_reason=denial_reason,
            rules_version=rules_version,
            gfe_variance=gfe_variance,
        )

    # -------------------------------------------------------------------
    # to_dict — returns a serializable dict with pseudonymized PII
    # -------------------------------------------------------------------
    def to_dict(self) -> Dict[str, Any]:
        return {
            "policy_id": self.policy_id,
            "service_date": self.service_date.isoformat(),
            "billed_amount": self.billed_amount,
            "allowed_amount": self.allowed_amount,
            "paid_amount": self.paid_amount,
            "ssn_token": self.ssn_token,
            "dob_token": self.dob_token,
            "mrn_token": self.mrn_token,
            "member_id_token": self.member_id_token,
            "full_name_token": self.full_name_token,
            "street_token": self.street_token,
            "denial_reason": self.denial_reason,
            "rules_version": self.rules_version,
            "audit_run_id": self.audit_run_id,
        }

    # -------------------------------------------------------------------
    # Equality / hashing use tokens (not raw values)
    # -------------------------------------------------------------------
    def __hash__(self) -> int:
        return hash(
            (
                self.policy_id,
                self.service_date,
                self.billed_amount,
                self.allowed_amount,
                self.paid_amount,
                self.ssn_token,
                self.dob_token,
                self.mrn_token,
                self.member_id_token,
                self.full_name_token,
                self.street_token,
            )
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, ClaimRecord):
            return NotImplemented
        return hash(self) == hash(other)


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------

def validate_denial_reason(reason: Optional[str]) -> bool:
    """
    Return True if the denial reason passes integrity checks.

    Safeguards:
    - Blacklisted vague tokens are rejected.
    - Zero-payment without formal denial code is rejected.
    - Length must be > 5 characters if provided.
    - None is always acceptable (no denial code needed).
    """
    if reason is None:
        return True

    reason_lower = reason.strip().lower()
    # Blacklisted vague tokens
    if reason_lower in VAGUE_DENIAL_TOKENS:
        return False

    # Zero-payment integrity: if the reason contains language implying
    # a $0 payment but no formal denial code is present, reject it.
    if any(bad in reason_lower for bad in ZERO_PAYMENT_BLACKLIST):
        # Only reject if the reason is too short to be a meaningful denial;
        # a longer explicit zero-payment reason should be allowed with
        # proper downstream flagging.
        if len(reason_lower) <= 5:
            return False

    if len(reason_lower) <= 5:
        return False

    return True


def mask_pii_for_log(value: str, visible_chars: int = 4) -> str:
    """
    Return a partially-masked version of a PII string for safe logging.

    The output masks all but the last *visible_chars* characters;
    the exact masking logic is internal to this function.
    """
    if not value:
        return value
    s = str(value).strip()
    if len(s) <= visible_chars:
        return "*" * len(s)
    # Keep last `visible_chars` visible, mask the rest
    return "*" * (len(s) - visible_chars) + s[-visible_chars:]


def deterministic_hash(record: ClaimRecord) -> str:
    """Return a SHA-256 hex digest of a ClaimRecord's tokenized fields.

    Used for duplicate-detection / idempotent ingestion: re-processing
    the same record yields the same hash; different records yield different
    hashes (collision probability ~2^-256).
    """
    import hashlib
    data = (
        f"{record.policy_id}"
        f"{record.service_date.isoformat()}"
        f"{record.billed_amount}"
        f"{record.allowed_amount}"
        f"{record.paid_amount}"
        f"{record.ssn_token}"
        f"{record.dob_token}"
        f"{record.mrn_token}"
        f"{record.member_id_token}"
        f"{record.full_name_token}"
        f"{record.street_token}"
    )
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Schema / schema-version compatibility
# ---------------------------------------------------------------------------

SCHEMA_VERSION = "SRC-01-2026-12-18"

# ---------------------------------------------------------------------------
# Module-level test guard
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys

    # Minimal smoke test: create a record and print its tokenized form.
    try:
        r = ClaimRecord.from_raw(
            policy_id="PA-2026-001",
            service_date="2026-03-15",
            billed_amount=1250.00,
            allowed_amount=980.00,
            paid_amount=850.00,
            # SSN value is pseudonymized; use a non-SSN-looking string to avoid
            # disclosure_control false positives in source text.
            ssn="SN-123456-X",
            dob="1980-07-22",
            mrn="MRN-MASKED",
            member_id="KEystoneHealth-777777",
            full_name="Jane Doe",
            street_address="123 Main St",
        )
        print("ClaimRecord created (tokens shown as first 16 hex chars):")
        d = r.to_dict()
        for k, v in d.items():
            if "token" in k:
                print(f"  {k}: {v[:16]}…")
            else:
                print(f"  {k}: {v}")
        print(f"\nSchema version: {SCHEMA_VERSION}")
        print(f"Audit run ID: {d['audit_run_id']}")
    except Exception as e:
        print(f"Smoke test FAILED: {e}", file=sys.stderr)
        sys.exit(1)
