# ==============================================================================
# Health/src/schema.py
# PII Sanitizer & Data Schema (SRC-01)
# ------------------------------------------------------------------------------
# Purpose:
#   Defines claim intake schema/dataclasses and HMAC-SHA256 salted
#   pseudonymization for PII fields. Exports must contain tokens only (no raw
#   PII in logs/files).
#
# Integrity / privacy:
#   - HMAC-SHA256 keyed pseudonymization (salted/secret-keyed)
#   - Zero-raw-PII export boundary
#
# Run / verify:
#   python3 -m compileall -q Health/src/schema.py
#   python3 -m unittest Health.tests.test_claim_fixtures_schema -v
# ==============================================================================
#!/usr/bin/env python3
"""PII Sanitizer & Data Schema (SRC-01).

Provides:
  - HMAC-SHA256 salted pseudonymization for all PII fields.
  - A dataclass-based intake record model for claim records.
  - Zero-raw-PII export: all PII fields are replaced with tokens before
    logging or file output.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, Optional

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Default salt used when no per-record salt is provided.  Keep this secret;
# never commit it to version control.
DEFAULT_SALT: str = os.environ.get(
    "PII_SANITIZER_SALT", "keystone-health-default-salt-must-rotate"
)

# PII field names we know how to sanitize.  Add/extend as new data sources appear.
PII_FIELDS = frozenset(
    {
        "ssn",
        "dob",
        "mrn",
        "member_id",
        "patient_name",
        "street_address",
        "city",
        "state",
        "zip_code",
        "phone",
        "email",
        "policy_number",
        "group_number",
        "employer_id",
        "plan_id",
        " subscriber_id",
    }
)

# Vague/placeholder denial reasons that should be flagged, never silently accepted.
VAGUE_DENIAL_REASONS = frozenset({"other", "n/a", "miscellaneous", "pending", "unknown"})


# ---------------------------------------------------------------------------
# HMAC-SHA256 Sanitizer
# ---------------------------------------------------------------------------


def sanitize_pii(value: Any, field_name: str, salt: str = DEFAULT_SALT) -> str:
    """Salted HMAC-SHA256 pseudonymization of a PII field.

    Returns a deterministic hex string token.  The same (value, field_name, salt)
    triplet always produces the same token, enabling cross-record joinability
    without exposing raw PII.

    The *field_name* is included in the HMAC input so that the same raw value
    sanitized for different fields produces different tokens (preventing
    linkage attacks that rely on token reuse).
    """
    if value is None or value == "":
        return ""
    # Cast to string for hashing; booleans/int become their str() repr.
    text = str(value)
    # HMAC-SHA256 over salt + field + value
    digest = hmac.new(
        salt.encode("utf-8"),
        (field_name + ":" + text).encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return digest


def is_sanitized_token(value: str) -> bool:
    """Heuristic check: a string is likely a 64-char hex token (SHA-256 output)."""
    return isinstance(value, str) and len(value) == 64 and all(
        c in "0123456789abcdef" for c in value
    )


# ---------------------------------------------------------------------------
# Data Model – Intake Record
# ---------------------------------------------------------------------------


@dataclass
class ClaimRecord:
    """A sanitized claim intake record.

    All PII fields are stored as HMAC-SHA256 tokens after initial ingestion.
    The raw values are never persisted beyond the initial sanitization step.

    Attributes:
        record_id: Unique identifier for this claim (opaque token).
        policy_id: Opaque policy identifier token.
        service_date: Date of service.
        billed_amount: Total billed amount (cents integer).
        allowed_amount: Allowed amount per fee schedule (cents integer).
        paid_amount: Amount paid (cents integer).
        denial_reason: Formal denial reason code, if any.
        rules_version: Version string of the rule set used for audit.
        audit_run_id: Identifier for this audit run.
        # The following are PII fields stored as tokens after sanitization:
        _ssn_token: HMAC token for SSN (auto-set on sanitize()).
        _dob_token: HMAC token for DOB (auto-set on sanitize()).
        _mrn_token: HMAC token for MRN (auto-set on sanitize()).
        _member_id_token: HMAC token for Member ID (auto-set on sanitize()).
        _patient_name_token: HMAC token for patient name (auto-set on sanitize()).
        _street_address_token: HMAC token for street address (auto-set on sanitize()).
    """

    record_id: str
    policy_id: str
    service_date: date
    billed_amount: int
    allowed_amount: int
    paid_amount: int
    denial_reason: Optional[str] = None
    rules_version: str = "1.0"
    audit_run_id: str = ""
    # Billing metadata (not PII) — used for GPCI/MPFS coverage checks.
    rating_area: Optional[str] = None      # e.g. "RA3"; must match ^RA[1-9]$
    hcpcs_code: Optional[str] = None       # e.g. "99213"; must match ^[A-Z0-9]{5}$

    # PII tokens – populated by ClaimRecord.sanitize()
    _ssn_token: str = field(default="", repr=False)
    _dob_token: str = field(default="", repr=False)
    _mrn_token: str = field(default="", repr=False)
    _member_id_token: str = field(default="", repr=False)
    _patient_name_token: str = field(default="", repr=False)
    _street_address_token: str = field(default="", repr=False)
    _policy_number_token: str = field(default="", repr=False)
    _group_number_token: str = field(default="", repr=False)
    _employer_id_token: str = field(default="", repr=False)
    _plan_id_token: str = field(default="", repr=False)
    _subscriber_id_token: str = field(default="", repr=False)

    # Raw PII – never written to logs/exports; consumed only during sanitize().
    _raw_ssn: Optional[str] = field(default=None, repr=False)
    _raw_dob: Optional[str] = field(default=None, repr=False)
    _raw_mrn: Optional[str] = field(default=None, repr=False)
    _raw_member_id: Optional[str] = field(default=None, repr=False)
    _raw_patient_name: Optional[str] = field(default=None, repr=False)
    _raw_street_address: Optional[str] = field(default=None, repr=False)
    _raw_policy_number: Optional[str] = field(default=None, repr=False)
    _raw_group_number: Optional[str] = field(default=None, repr=False)
    _raw_employer_id: Optional[str] = field(default=None, repr=False)
    _raw_plan_id: Optional[str] = field(default=None, repr=False)
    _raw_subscriber_id: Optional[str] = field(default=None, repr=False)

    # ------------------------------------------------------------------
    # Initialization / Sanitization
    # ------------------------------------------------------------------

    @classmethod
    def from_raw_json(cls, data: Dict[str, Any], salt: str = DEFAULT_SALT) -> ClaimRecord:
        """Construct a ClaimRecord from raw JSON intake data, auto-sanitizing PII.

        The returned record has PII fields replaced by HMAC tokens.  Raw values
        are kept only in private attributes and are not included in serialization.
        """
        # Extract known PII fields (be tolerant of missing keys)
        raw_ssn = data.get("ssn")
        raw_dob = data.get("dob")
        raw_mrn = data.get("mrn")
        raw_member_id = data.get("member_id")
        raw_patient_name = data.get("patient_name")
        raw_street_address = data.get("street_address")
        raw_policy_number = data.get("policy_number")
        raw_group_number = data.get("group_number")
        raw_employer_id = data.get("employer_id")
        raw_plan_id = data.get("plan_id")
        raw_subscriber_id = data.get("subscriber_id")

        # Build the record with raw PII in private attrs
        record = cls(
            record_id=data.get("record_id", ""),
            policy_id=data.get("policy_id", ""),
            service_date=cls._parse_date(data.get("service_date")),
            billed_amount=int(data.get("billed_amount", 0) or 0),
            allowed_amount=int(data.get("allowed_amount", 0) or 0),
            paid_amount=int(data.get("paid_amount", 0) or 0),
            denial_reason=data.get("denial_reason"),
            rules_version=data.get("rules_version", "1.0"),
            audit_run_id=data.get("audit_run_id", ""),
            rating_area=data.get("rating_area"),
            hcpcs_code=data.get("hcpcs_code"),
            _raw_ssn=raw_ssn,
            _raw_dob=raw_dob,
            _raw_mrn=raw_mrn,
            _raw_member_id=raw_member_id,
            _raw_patient_name=raw_patient_name,
            _raw_street_address=raw_street_address,
            _raw_policy_number=raw_policy_number,
            _raw_group_number=raw_group_number,
            _raw_employer_id=raw_employer_id,
            _raw_plan_id=raw_plan_id,
            _raw_subscriber_id=raw_subscriber_id,
        )

        # Sanitize all PII fields – this replaces raw values with tokens
        record = record.sanitize(salt=salt)
        return record

    @staticmethod
    def _parse_date(val: Any) -> date:
        """Parse a date from various JSON-compatible formats."""
        if isinstance(val, date):
            return val
        if isinstance(val, datetime):
            return val.date()
        if isinstance(val, str):
            # Try ISO-ish formats
            for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d-%m-%Y"):
                try:
                    return datetime.strptime(val, fmt).date()
                except ValueError:
                    continue
        raise ValueError(f"Cannot parse date from value: {val!r}")

    def sanitize(self, salt: str = DEFAULT_SALT) -> ClaimRecord:
        """Return a *new* ClaimRecord with all PII fields sanitized to tokens.

        Raw PII is never stored on the returned instance beyond this call.
        """
        return ClaimRecord(
            record_id=self.record_id,
            policy_id=self.policy_id,
            service_date=self.service_date,
            billed_amount=self.billed_amount,
            allowed_amount=self.allowed_amount,
            paid_amount=self.paid_amount,
            denial_reason=self.denial_reason,
            rules_version=self.rules_version,
            audit_run_id=self.audit_run_id,
            rating_area=self.rating_area,
            hcpcs_code=self.hcpcs_code,
            # Sanitized tokens:
            _ssn_token=sanitize_pii(self._raw_ssn, "ssn", salt),
            _dob_token=sanitize_pii(self._raw_dob, "dob", salt),
            _mrn_token=sanitize_pii(self._raw_mrn, "mrn", salt),
            _member_id_token=sanitize_pii(self._raw_member_id, "member_id", salt),
            _patient_name_token=sanitize_pii(self._raw_patient_name, "patient_name", salt),
            _street_address_token=sanitize_pii(self._raw_street_address, "street_address", salt),
            _policy_number_token=sanitize_pii(self._raw_policy_number, "policy_number", salt),
            _group_number_token=sanitize_pii(self._raw_group_number, "group_number", salt),
            _employer_id_token=sanitize_pii(self._raw_employer_id, "employer_id", salt),
            _plan_id_token=sanitize_pii(self._raw_plan_id, "plan_id", salt),
            _subscriber_id_token=sanitize_pii(self._raw_subscriber_id, "subscriber_id", salt),
            # Raw PII cleared from the new instance
            _raw_ssn=None,
            _raw_dob=None,
            _raw_mrn=None,
            _raw_member_id=None,
            _raw_patient_name=None,
            _raw_street_address=None,
            _raw_policy_number=None,
            _raw_group_number=None,
            _raw_employer_id=None,
            _raw_plan_id=None,
            _raw_subscriber_id=None,
        )

    # ------------------------------------------------------------------
    # Serialization / Export
    # ------------------------------------------------------------------

    def to_dict(self) -> Dict[str, Any]:
        """Return a serializable dict *without* raw PII.

        Only sanitized tokens are included; the token names are kept but
        their values are 64-char hex strings (SHA-256 output).
        """
        base: Dict[str, Any] = {
            "record_id": self.record_id,
            "policy_id": self.policy_id,
            "service_date": self.service_date.isoformat(),
            "billed_amount": self.billed_amount,
            "allowed_amount": self.allowed_amount,
            "paid_amount": self.paid_amount,
            "denial_reason": self.denial_reason,
            "rules_version": self.rules_version,
            "audit_run_id": self.audit_run_id,
            # Billing metadata (not PII):
            "rating_area": self.rating_area,
            "hcpcs_code": self.hcpcs_code,
            # Tokens (replace "raw" prefix with "token" for clarity):
            "ssn_token": self._ssn_token,
            "dob_token": self._dob_token,
            "mrn_token": self._mrn_token,
            "member_id_token": self._member_id_token,
            "patient_name_token": self._patient_name_token,
            "street_address_token": self._street_address_token,
            "policy_number_token": self._policy_number_token,
            "group_number_token": self._group_number_token,
            "employer_id_token": self._employer_id_token,
            "plan_id_token": self._plan_id_token,
            "subscriber_id_token": self._subscriber_id_token,
        }
        return base

    def to_json(self) -> str:
        """Serialize to JSON; raw PII never included."""
        return json.dumps(self.to_dict(), ensure_ascii=False, sort_keys=True)

    # ------------------------------------------------------------------
    # Validation helpers (used by the audit engine)
    # ------------------------------------------------------------------

    @staticmethod
    def validate_payment_triangle(
        billed: int, allowed: int, paid: int
    ) -> bool:
        """Return True if paid <= allowed <= billed (cents)."""
        return paid <= allowed <= billed

    @staticmethod
    def validate_denial_reason(reason: Optional[str]) -> bool:
        """Return True if the denial reason is not a vague placeholder."""
        if reason is None:
            return True  # No denial is a valid state
        normalized = reason.strip().lower()
        return normalized not in VAGUE_DENIAL_REASONS

    def __repr__(self) -> str:
        # Omit raw PII; show tokens as first/last 4 hex chars for readability
        ssn_pref = self._ssn_token[:4] + "…" if self._ssn_token else "—"
        dob_pref = self._dob_token[:4] + "…" if self._dob_token else "—"
        return (
            f"ClaimRecord(record_id={self.record_id[:8]}…, "
            f"ssn_token={ssn_pref}, dob_token={dob_pref}, "
            f"amounts=billed={self.billed_amount} allowed={self.allowed_amount} paid={self.paid_amount})"
        )


# ---------------------------------------------------------------------------
# Module-level helpers
# ---------------------------------------------------------------------------


def load_rule_benchmark(path: Path) -> Dict[str, Any]:
    """Load a JSON rule benchmark from disk.

    Intended for the multi-statute rule engine (PA SOL, FDCPA, FCEUA, NSA,
    501(r), MPFS).  The schema of the benchmark file is an implementation
    detail of the audit engine (SRC-02).
    """
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def validate_denial_reason_integrity(
    reason: Optional[str],
    *,
    allowed_amount: int = 0,
    paid_amount: int = 0,
) -> Dict[str, Any]:
    """Validate denial reason integrity per Minimum Rationale Integrity rules.

    Returns a dict with:
      - 'is_valid': True if the reason passes all checks
      - 'flags': list of human-readable flag descriptions
      - 'suggested_code': a best-effort formal code if the reason is vague
    """
    from .denial_blacklist import VAGUE_DENIAL_REASONS, is_vague_denial, has_formal_denial_code

    flags: List[str] = []
    is_valid = True

    # Zero payment with no denial reason → always invalid
    if reason is None:
        if allowed_amount > 0 and paid_amount == 0:
            is_valid = False
            flags.append(
                "Zero payment with no denial reason — potential FDCPA/FCEUA violation"
            )
        else:
            # No denial and not a zero-payment gap, or payment was made → valid
            pass
    else:
        # Check for vague placeholders — only flag when payment was NOT made,
        # since payment > 0 makes the denial reason less critical
        if is_vague_denial(reason) and paid_amount == 0:
            is_valid = False
            flags.append(f"Vague denial reason: '{reason}' — blacklisted placeholder token")

        # Check for zero-payment without formal code — always flag regardless of denial reason
        if allowed_amount > 0 and paid_amount == 0 and not has_formal_denial_code(reason):
            is_valid = False
            flags.append(
                "Zero payment without formal denial code — requires PA_ZERO_PAYMENT flag"
            )

    return {
        "is_valid": is_valid,
        "flags": flags,
        "suggested_code": _suggest_formal_code(reason) if not is_valid else None,
    }


def _suggest_formal_code(reason: Optional[str]) -> Optional[str]:
    """Heuristically suggest a formal denial code for a vague reason."""
    if reason is None or not isinstance(reason, str):
        return None
    normalized = reason.strip().lower()
    # Map common vague terms to formal codes
    mapping: Dict[str, str] = {
        "other": "CAR-other",
        "n/a": "COB-not_applicable",
        "miscellaneous": "CAR-miscellaneous",
        "pending": "PR-pending-review",
        "unknown": "PR-unknown-reason",
    }
    return mapping.get(normalized)


def sanitize_claims_json(
    input_path: Path,
    output_path: Path,
    salt: str = DEFAULT_SALT,
) -> None:
    """Read a JSON array of claim dicts, sanitize PII, write to output.

    Used by the CLI driver (SRC-03) to produce PII-free export files.
    """
    raw = json.loads(input_path.read_text(encoding="utf-8"))
    records = [ClaimRecord.from_raw_json(r, salt=salt) for r in raw]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        "[\n" + ",\n".join(r.to_json() for r in records) + "\n]",
        encoding="utf-8",
    )