# ==============================================================================
# Health/src/overturn_schema.py
# Signed offline outcome donation bundles + reversal patterns (Item 8)
# ------------------------------------------------------------------------------
# Purpose:
#   Let users *donate* dispute outcomes as signed, offline bundles so the
#   engine can find reversal patterns (overturn/reduction rates) by issuer and
#   CARC code *without collecting bills or any raw PII*.
#
#   A donation bundle contains only non-PII outcome metadata:
#     issuer (pseudonymized token), carc_code, outcome (overturned/reduced/
#     denied/ignored/other), and optional hcpcs_code / rating_area /
#     service_date / outcome_details.
#
#   Bundles are signed with HMAC-SHA256 (deterministic, air-gapped safe) so
#   tampering is detectable without a network or a CA.  A bundle is appended
#   to a local JSONL donation store; no bills, SSN, MRN, member ID, or patient
#   name is ever collected.
#
#   Reversal-pattern analysis groups bundles by (issuer, carc_code) and
#   reports outcome counts/rates.  Results are only reported when the sample
#   size meets a configurable threshold (default 30, mirroring
#   appeal_outcome_stats.json) so conclusions are never drawn from tiny
#   samples.
#
# Privacy notes (carried forward from the project cautions):
#   - HMAC is an integrity-only check: any holder of the key can forge bundles.
#     HMAC pseudonymization is NOT anonymization.  Issuer tokens must not be
#     re-identifiable, and small groups should be suppressed before publishing
#     results (see the min_sample_size threshold).
#   - A gap above a Medicare rate is a benchmark variance, not proof of a
#     commercial overcharge; reversal patterns are hypothesis-generating only.
#
# Zero-dependency stdlib-only.  No network.  No PHI.
#
# Run / verify:
#   python3 -m compileall -q Health/src/overturn_schema.py
#   python3 -m unittest Health.tests.test_overturn_schema -v
# ==============================================================================
#!/usr/bin/env python3
"""Signed offline outcome donation bundles and reversal-pattern analysis."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

SCHEMA_VERSION = "1.0.0"
KIND = "outcome_donation_bundle"
SIGNATURE_ALG = "HMAC-SHA256"

VALID_OUTCOMES = frozenset({"reduced", "overturned", "denied", "ignored", "other"})
CARC_RE = re.compile(r"^(CO|PR|OA|PI|CR|OA)-\d{1,3}$")

# Default minimum sample size before reporting reversal patterns, mirroring
# Health/resources/appeal_outcome_stats.json (NOT_ENOUGH_DATA below 30).
DEFAULT_MIN_SAMPLE = 30

# Donation store location (JSONL).  Override via OVERTURN_DONATION_STORE.
DEFAULT_DONATION_STORE = Path(
    os.environ.get(
        "OVERTURN_DONATION_STORE",
        "Health/resources/outcome_donations.jsonl",
    )
)


class UnsignedBundleError(ValueError):
    """Raised when a bundle's signature does not verify."""


class InvalidBundleError(ValueError):
    """Raised when a bundle fails schema validation."""


@dataclass(frozen=True)
class OutcomeBundle:
    """A signed, offline outcome donation bundle (no PII, no bills)."""

    bundle_id: str = ""
    donated_at: str = ""
    issuer: str = ""
    carc_code: str = ""
    outcome: str = ""
    signature: str = ""
    signature_alg: str = SIGNATURE_ALG
    key_id: str = "donation-v1"
    hcpcs_code: Optional[str] = None
    rating_area: Optional[str] = None
    service_date: Optional[str] = None
    outcome_details: Optional[str] = None
    schema_version: str = SCHEMA_VERSION
    kind: str = KIND

    def to_dict(self, include_signature: bool = True) -> Dict[str, Any]:
        d: Dict[str, Any] = {
            "schema_version": self.schema_version,
            "kind": self.kind,
            "bundle_id": self.bundle_id,
            "donated_at": self.donated_at,
            "issuer": self.issuer,
            "carc_code": self.carc_code,
            "outcome": self.outcome,
            "signature_alg": self.signature_alg,
            "key_id": self.key_id,
        }
        if self.hcpcs_code is not None:
            d["hcpcs_code"] = self.hcpcs_code
        if self.rating_area is not None:
            d["rating_area"] = self.rating_area
        if self.service_date is not None:
            d["service_date"] = self.service_date
        if self.outcome_details is not None:
            d["outcome_details"] = self.outcome_details
        if include_signature:
            d["signature"] = self.signature
        return d

    def canonical_for_signing(self) -> bytes:
        """Deterministic bytes covering all fields except the signature."""
        return json.dumps(
            self.to_dict(include_signature=False),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode("utf-8")

    @classmethod
    def from_dict(cls, d: Dict[str, Any], *,
                  key_id: str = "donation-v1") -> "OutcomeBundle":
        """Build an OutcomeBundle from a dict, raising InvalidBundleError
        for missing or unknown fields.

        Fields that are required: bundle_id, donated_at, issuer, carc_code,
        outcome, signature, signature_alg, key_id.  Unknown keys in *d* are
        rejected.  Missing required keys raise InvalidBundleError.
        """
        errors: List[str] = []
        # Check for unknown keys
        required_keys = {"bundle_id", "donated_at", "issuer", "carc_code",
                         "outcome", "signature", "signature_alg", "key_id"}
        extra_keys = set(d.keys()) - required_keys - {"schema_version", "kind"}
        if extra_keys:
            errors.append(f"unknown fields: {', '.join(sorted(extra_keys))}")
        # Check required fields present and non-empty
        for field in ("bundle_id", "donated_at", "issuer", "carc_code",
                       "outcome", "signature", "signature_alg", "key_id"):
            if field not in d or not isinstance(d[field], str):
                errors.append(f"{field} is required")
        # Validate outcome
        if d.get("outcome") not in VALID_OUTCOMES:
            errors.append(f"outcome must be one of {sorted(VALID_OUTCOMES)}")
        # Validate CARC code
        carc = d.get("carc_code", "")
        if not CARC_RE.match(str(carc)):
            errors.append("carc_code must match ^(CO|PR|OA|PI|CR|OA)-dd{1,3}$")
        # Validate signature format
        sig = d.get("signature", "")
        if not isinstance(sig, str) or len(sig) != 64 or any(
            c not in "0123456789abcdef" for c in sig
        ):
            errors.append("signature must be 64-char lowercase hex")
        if errors:
            raise InvalidBundleError("; ".join(errors))
        # Populate defaults for optional fields
        od = {
            "bundle_id": d["bundle_id"],
            "donated_at": d.get("donated_at", ""),
            "issuer": d["issuer"],
            "carc_code": d["carc_code"],
            "outcome": d["outcome"],
            "signature": d["signature"],
            "signature_alg": d.get("signature_alg", "HMAC-SHA256"),
            "key_id": d.get("key_id", "donation-v1"),
            "hcpcs_code": d.get("hcpcs_code"),
            "rating_area": d.get("rating_area"),
            "service_date": d.get("service_date"),
            "outcome_details": d.get("outcome_details"),
            "schema_version": d.get("schema_version", "1.0.0"),
            "kind": d.get("kind", "outcome_donation_bundle"),
        }
        return cls(**od)


@dataclass(frozen=True)
class OutcomePattern:
    """Aggregated reversal pattern for an (issuer, carc_code) group."""

    issuer: str
    carc_code: str
    total: int
    outcomes: Dict[str, int]
    overturn_rate: Optional[float]
    reduction_rate: Optional[float]
    meets_threshold: bool

    def to_dict(self) -> Dict[str, Any]:
        return {
            "issuer": self.issuer,
            "carc_code": self.carc_code,
            "total": self.total,
            "outcomes": dict(self.outcomes),
            "overturn_rate": self.overturn_rate,
            "reduction_rate": self.reduction_rate,
            "meets_threshold": self.meets_threshold,
        }


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _validate_fields(bundle: Dict[str, Any]) -> List[str]:
    errors: List[str] = []
    if bundle.get("schema_version") != SCHEMA_VERSION:
        errors.append("schema_version must be 1.0.0")
    if bundle.get("kind") != KIND:
        errors.append("kind must be outcome_donation_bundle")
    for field in ("bundle_id", "donated_at", "issuer", "carc_code", "outcome",
                  "signature", "signature_alg", "key_id"):
        if not isinstance(bundle.get(field), str) or not bundle[field]:
            errors.append(f"{field} is required")
    if bundle.get("signature_alg") != SIGNATURE_ALG:
        errors.append("signature_alg must be HMAC-SHA256")
    sig = bundle.get("signature", "")
    if not isinstance(sig, str) or len(sig) != 64 or any(
        c not in "0123456789abcdef" for c in sig
    ):
        errors.append("signature must be 64-char lowercase hex")
    if bundle.get("outcome") not in VALID_OUTCOMES:
        errors.append(f"outcome must be one of {sorted(VALID_OUTCOMES)}")
    carc = bundle.get("carc_code", "")
    if not isinstance(carc, str) or not CARC_RE.match(carc):
        errors.append("carc_code must match ^(CO|PR|OA|PI|CR|OA)-dd{1,3}$")
    for optional in ("hcpcs_code", "rating_area", "service_date"):
        val = bundle.get(optional)
        if val is not None and not isinstance(val, str):
            errors.append(f"{optional} must be a string or null")
    return errors


def sign_bundle(bundle: OutcomeBundle, secret_key: str | bytes) -> OutcomeBundle:
    """Return the bundle with an HMAC-SHA256 signature computed over its
    canonical (signature-free) bytes."""
    if isinstance(secret_key, str):
        secret_key = secret_key.encode("utf-8")
    sig = hmac.new(secret_key, bundle.canonical_for_signing(), hashlib.sha256).hexdigest()
    return OutcomeBundle(**{**bundle.to_dict(include_signature=False), "signature": sig})


def verify_bundle(bundle: OutcomeBundle, secret_key: str | bytes) -> None:
    """Verify a bundle's signature and schema fields.

    Raises UnsignedBundleError if the signature does not match, or
    InvalidBundleError if required fields are missing/malformed.
    """
    errors = _validate_fields(bundle.to_dict(include_signature=True))
    if errors:
        raise InvalidBundleError("; ".join(errors))
    if isinstance(secret_key, str):
        secret_key = secret_key.encode("utf-8")
    expected = hmac.new(
        secret_key, bundle.canonical_for_signing(), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(expected, bundle.signature):
        raise UnsignedBundleError("signature verification failed")


def load_secret_key(key: Optional[str] = None, key_file: Optional[Path] = None) -> bytes:
    """Resolve the donation signing key from --key, --key-file, or the
    OVERTURN_DONATION_KEY env var.  Raises ValueError if none is available."""
    if key is not None:
        return key.encode("utf-8")
    if key_file is not None:
        return Path(key_file).read_bytes().strip()
    env = os.environ.get("OVERTURN_DONATION_KEY")
    if env:
        return env.encode("utf-8")
    raise ValueError(
        "no donation signing key provided (pass --key/--key-file or set "
        "OVERTURN_DONATION_KEY)"
    )


def make_bundle(
    *,
    bundle_id: str,
    issuer: str,
    carc_code: str,
    outcome: str,
    donated_at: Optional[str] = None,
    hcpcs_code: Optional[str] = None,
    rating_area: Optional[str] = None,
    service_date: Optional[str] = None,
    outcome_details: Optional[str] = None,
    key_id: str = "donation-v1",
) -> OutcomeBundle:
    """Build an unsigned OutcomeBundle with validated fields."""
    if outcome not in VALID_OUTCOMES:
        raise ValueError(f"outcome must be one of {sorted(VALID_OUTCOMES)}")
    if not CARC_RE.match(carc_code):
        raise ValueError("carc_code must match ^(CO|PR|OA|PI|CR|OA)-dd{1,3}$")
    return OutcomeBundle(
        bundle_id=bundle_id,
        donated_at=donated_at or _now_utc(),
        issuer=issuer,
        carc_code=carc_code,
        outcome=outcome,
        hcpcs_code=hcpcs_code,
        rating_area=rating_area,
        service_date=service_date,
        outcome_details=outcome_details,
        key_id=key_id,
        signature=""  # filled in by sign_bundle
    )


# ---------------------------------------------------------------------------
# Donation store (JSONL) and reversal-pattern analysis
# ---------------------------------------------------------------------------


def append_donation(bundle: OutcomeBundle, store: Path | str = DEFAULT_DONATION_STORE) -> Path:
    """Append a signed bundle to the JSONL donation store (append-only)."""
    path = Path(store)
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(bundle.to_dict(), sort_keys=True, ensure_ascii=False) + "\n"
    with path.open("a", encoding="utf-8") as f:
        f.write(line)
    return path


def load_donations(store: Path | str = DEFAULT_DONATION_STORE) -> List[OutcomeBundle]:
    """Load all bundles from the donation store.  Skips blank/invalid lines."""
    path = Path(store)
    if not path.is_file():
        return []
    bundles: List[OutcomeBundle] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, dict):
                continue
            bundles.append(
                OutcomeBundle(
                    bundle_id=str(obj.get("bundle_id", "")),
                    donated_at=str(obj.get("donated_at", "")),
                    issuer=str(obj.get("issuer", "")),
                    carc_code=str(obj.get("carc_code", "")),
                    outcome=str(obj.get("outcome", "")),
                    signature=str(obj.get("signature", "")),
                    signature_alg=str(obj.get("signature_alg", SIGNATURE_ALG)),
                    key_id=str(obj.get("key_id", "donation-v1")),
                    hcpcs_code=obj.get("hcpcs_code"),
                    rating_area=obj.get("rating_area"),
                    service_date=obj.get("service_date"),
                    outcome_details=obj.get("outcome_details"),
                    schema_version=str(obj.get("schema_version", SCHEMA_VERSION)),
                    kind=str(obj.get("kind", KIND)),
                )
            )
    return bundles


def find_reversal_patterns(
    bundles: Iterable[OutcomeBundle],
    issuer: Optional[str] = None,
    carc_code: Optional[str] = None,
    min_sample: int = DEFAULT_MIN_SAMPLE,
) -> List[OutcomePattern]:
    """Aggregate reversal patterns grouped by (issuer, carc_code).

    Only groups meeting ``min_sample`` are reported with rates; smaller groups
    are returned with ``meets_threshold=False`` and ``None`` rates so callers
    can suppress them before publishing (small-group suppression).
    """
    groups: Dict[Tuple[str, str], List[OutcomeBundle]] = {}
    for b in bundles:
        if issuer is not None and b.issuer != issuer:
            continue
        if carc_code is not None and b.carc_code != carc_code:
            continue
        groups.setdefault((b.issuer, b.carc_code), []).append(b)

    patterns: List[OutcomePattern] = []
    for (iss, carc), group_bundles in groups.items():
        total = len(group_bundles)
        outcomes: Dict[str, int] = {}
        for b in group_bundles:
            outcomes[b.outcome] = outcomes.get(b.outcome, 0) + 1
        overturned = outcomes.get("overturned", 0)
        reduced = outcomes.get("reduced", 0)
        meets = total >= min_sample
        patterns.append(
            OutcomePattern(
                issuer=iss,
                carc_code=carc,
                total=total,
                outcomes=dict(outcomes),
                overturn_rate=(
                    overturned / total if meets and total > 0 else None
                ),
                reduction_rate=(
                    reduced / total if meets and total > 0 else None
                ),
                meets_threshold=meets,
            )
        )
    patterns.sort(key=lambda p: (p.issuer, p.carc_code))
    return patterns


# ---------------------------------------------------------------------------
# CLI smoke test
# ---------------------------------------------------------------------------


def _cli_main() -> None:
    import sys

    if len(sys.argv) < 2:
        print(
            "Usage: python -m src.overturn_schema <bundle_json> <secret_key>"
        )
        sys.exit(2)
    bundle_path = Path(sys.argv[1])
    secret_key = sys.argv[2]
    obj = json.loads(bundle_path.read_text(encoding="utf-8"))
    bundle = OutcomeBundle.from_dict(obj)
    try:
        verify_bundle(bundle, secret_key)
        print(json.dumps({"ok": True, "bundle_id": bundle.bundle_id}))
    except (UnsignedBundleError, InvalidBundleError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        sys.exit(1)


if __name__ == "__main__":
    _cli_main()
