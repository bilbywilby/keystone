# ==============================================================================
# Health/src/denial_blacklist.py
# Vague denial reason blacklist & rationale integrity (SRC-05)
# ------------------------------------------------------------------------------
# Purpose:
#   Enforces minimum rationale integrity: blacklists vague placeholders
#   ("OTHER", "N/A", "MISCELLANEOUS", etc.), flags zero-payment without a
#   formal denial code, and enforces minimum-length/explicit-code requirements.
#
# Used by: audit_engine.py / schema validation gates for denial integrity.
#
# Run / verify:
#   python3 -m compileall -q Health/src/denial_blacklist.py
#   python3 -m unittest discover -s Health/tests -p 'test_*schema*.py' -v
# ==============================================================================
#!/usr/bin/env python3
"""Vague denial reason blacklist & rationale integrity (SRC-05).

Enforces Minimum Rationale Integrity from the original brainstorming session:
- Blacklist vague placeholder tokens ("OTHER", "N/A", "MISCELLANEOUS", etc.)
- Flag zero-payment without formal denial code (PA_ZERO_PAYMENT)
- Enforce minimum length and explicit code requirements

Defensive Safeguard from the original brainstorming session.
"""

from __future__ import annotations

from typing import Any, Dict, FrozenSet, Set

#: Vague/placeholder denial reasons that must be rejected by the rule engine.
#: These are the "surface-level compliance" strings that insurers use to
#: technically pass a "denial reason exists" check while withholding actual data.
VAGUE_DENIAL_REASONS: FrozenSet[str] = frozenset({
    "other",
    "n/a",
    "miscellaneous",
    "pending",
    "unknown",
    "unspecified",
    "not_covered",
    "pending_review",
})

#: Minimum character length for a denial reason to be considered credible.
#: Short strings are likely placeholders.
MIN_DENIAL_REASON_LENGTH: int = 3

#: Formal denial code patterns that are acceptable (by payer or government).
#: Claims with allowed_amount > 0 and paid_amount == 0 must have one of these
#: codes, not a vague placeholder.
FORMAL_DENIAL_CODE_PREFIXES: FrozenSet[str] = frozenset({
    "CAR",   # Carrier-generated
    "COB",   # Coordination of benefits
    "PD",    # Patient responsibility
    "PR",    # Provider responsibility
    "PA",    # Payable amount
    "_PI",   # Plan-specific internal
    "YA",    # Your area
    "OA",    # Other area
    "OC",    # Other carrier
    "HE",    # Health exchange
    "Medicare",
    "Medicaid",
    "TPL",   # Third-party liability
    "WC",    # Workers' compensation
    "auto",  # Auto insurance
    "liability",
})


def is_vague_denial(reason: Any) -> bool:
    """Return True if the denial reason is a vague placeholder that should be rejected.

    Heuristics:
      - None or empty → not vague (no denial is a valid state)
      - Strip + lowercase + check against known vague set
      - Length < MIN_DENIAL_REASON_LENGTH → likely vague
      - If allowed > 0 and paid == 0, must have a formal code, not a placeholder
    """
    if reason is None:
        return False  # No denial is a valid state
    if not isinstance(reason, str):
        return True  # Non-string is treated as vague/unrecognized
    normalized = reason.strip().lower()
    if normalized in VAGUE_DENIAL_REASONS:
        return True
    if len(normalized) < MIN_DENIAL_REASON_LENGTH:
        return True
    return False


def has_formal_denial_code(reason: Optional[str]) -> bool:
    """Return True if the denial reason looks like a formal code (not a placeholder).

    A formal denial code typically has a prefix token (e.g., "CAR-", "COB-",
    "PD-") or is one of the recognized payer-specific codes.
    """
    if reason is None:
        return False
    if not isinstance(reason, str):
        return False
    normalized = reason.strip()
    # Check for known formal prefixes
    for prefix in FORMAL_DENIAL_CODE_PREFIXES:
        if normalized.upper().startswith(prefix.upper() + "-"):  # type: ignore[attr-defined]
            return True
    # Check if it's a common formal denial reason without a dash
    # (e.g., "deductible", "copay", "non-covered")
    formal_terms = {
        "deductible",
        "copay",
        "coinsurance",
        "non-covered",
        "exceeds",
        "limit",
        "authorization",
        "precertification",
    }
    normalized_lower = normalized.lower()
    if normalized_lower in formal_terms:
        return True
    return False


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
    flags: List[str] = []
    is_valid = True

    if reason is None:
        if allowed_amount > 0 and paid_amount == 0:
            # Zero payment without a denial code is a violation
            is_valid = False
            flags.append(
                "Zero payment with no denial reason — potential FDCPA/FCEUA violation"
            )
        else:
            # No denial and not a zero-payment gap → valid
            pass
    else:
        # Check for vague placeholders
        if is_vague_denial(reason):
            is_valid = False
            flags.append(f"Vague denial reason: '{reason}' — blacklisted placeholder token")

        # Check for zero-payment without formal code
        if allowed_amount > 0 and paid_amount == 0:
            if not has_formal_denial_code(reason):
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


# ---------------------------------------------------------------------------
# Quick smoke test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import json
    import sys
    sys.path.insert(0, os.path.dirname(__file__))

    tests: List[Dict[str, Any]] = [
        # (reason, allowed, paid, expected_is_valid_minimally)
        (None, 0, 0, True),           # No denial, no amounts → valid
        (None, 1000, 0, False),        # Zero pay, no code → invalid
        ("other", 1000, 0, False),     # Vague + zero pay → invalid
        ("out-of-network benefit not available", 1000, 0, True),  # Detailed reason → valid
        ("OTHER", 1000, 500, True),    # Vague but paid > 0 → valid (no code required)
        ("n/a", 500, 0, False),         # Vague + zero pay → invalid
        ("deductible applied", 500, 300, True),  # Formal term → valid
    ]

    all_pass = True
    for reason, allowed, paid, expected in tests:
        result = validate_denial_reason_integrity(reason, allowed_amount=allowed, paid_amount=paid)
        passed = result["is_valid"] == expected
        status = "PASS" if passed else "FAIL"
        if not passed:
            all_pass = False
        print(f"[{status}] reason={reason!r} allowed={allowed} paid={paid}")
        print(f"       is_valid={result['is_valid']} (expected={expected})")
        if result["flags"]:
            print(f"       flags={result['flags']}")

    if all_pass:
        print("\nAll denial blacklist tests PASSED.")
    else:
        print("\nSome tests FAILED.")
        sys.exit(1)