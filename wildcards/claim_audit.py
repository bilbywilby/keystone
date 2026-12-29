"""One-call claim audit summary composing wildcard guards (stdlib-only).

Deterministic, fail-closed for malformed inputs. Outputs are review signals,
not legal/coverage determinations. Policy/statute IDs must be verified by caller.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from .disclosure_check import evaluate_disclosures
from .eob_ledger import compute_eob_totals, multiply_cents_half_up
from .nsa_guard import evaluate_nsa_claim
from .outpatient_cap import evaluate_outpatient_cap
from .pii_guard import redact_record_nested
from .rationale_guard import audit_rationale

__all__ = ["audit_claim", "safe_audit_claim", "format_claim_audit"]


def _as_int(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field} must be an integer")
    return value


def audit_claim(claim: Dict[str, Any], *, salt: Optional[bytes] = None) -> Dict[str, Any]:
    """Run available wildcard guards on a claim dict and return a report.

    Expected (optional) fields:
      denial_reason, denial_code, allowed_amount/allowed_cents, paid_amount,
      emergency, in_network, billed_cents, qualifying_payment_amount_cents/qpa_cents,
      patient_balance_billing_cents, deductible_cents/deductible_applied_cents,
      coinsurance_cents/reported_coinsurance_cents, copay_cents,
      policy_coinsurance_cap_bps, present_disclosures, rating_area.
    """
    if not isinstance(claim, dict):
        raise ValueError(f"claim must be a dict, got {type(claim)!r}")

    flags: List[str] = []
    checks: Dict[str, Any] = {}

    # Rationale / zero-payment (uses amount names used by rationale_guard)
    rationale = audit_rationale({
        "denial_reason": claim.get("denial_reason"),
        "denial_code": claim.get("denial_code"),
        "allowed_amount": claim.get("allowed_amount", 0),
        "paid_amount": claim.get("paid_amount", 0),
    })
    checks["rationale"] = rationale
    flags.extend(rationale.get("flags") or [])

    # NSA balance-billing (only when relevant fields are present)
    nsa_keys = {"emergency", "in_network", "billed_cents", "patient_balance_billing_cents", "qualifying_payment_amount_cents", "qpa_cents"}
    if any(k in claim for k in nsa_keys):
        nsa = evaluate_nsa_claim(claim)
        checks["nsa"] = nsa
        if not nsa.get("ok"):
            flags.extend([f for f in (nsa.get("flags") or []) if f != "PASS"])

    # EOB totals / cap (only when cents fields are present)
    if "allowed_cents" in claim:
        allowed = _as_int(claim.get("allowed_cents"), "allowed_cents")
        deductible = _as_int(claim.get("deductible_cents", claim.get("deductible_applied_cents", 0)), "deductible_cents")
        coinsurance = _as_int(claim.get("coinsurance_cents", claim.get("reported_coinsurance_cents", 0)), "coinsurance_cents")
        copay = _as_int(claim.get("copay_cents", 0), "copay_cents")
        totals = compute_eob_totals(
            allowed_cents=allowed,
            deductible_cents=deductible,
            coinsurance_cents=coinsurance,
            copay_cents=copay,
        )
        checks["eob_totals"] = totals.as_dict()
        if "policy_coinsurance_cap_bps" in claim or coinsurance > 0:
            cap = evaluate_outpatient_cap(
                allowed_cents=allowed,
                deductible_applied_cents=deductible,
                reported_coinsurance_cents=coinsurance,
                policy_coinsurance_cap_bps=_as_int(claim.get("policy_coinsurance_cap_bps", 2000), "policy_coinsurance_cap_bps"),
                rule_id=str(claim.get("cap_rule_id", "CONFIG_OUTPATIENT_COINSURANCE_CAP")),
                provenance=str(claim.get("cap_provenance", "UNVERIFIED_POLICY_FIXTURE")),
            )
            checks["outpatient_cap"] = cap.as_dict()
            if cap.flagged:
                flags.append("OUTPATIENT_COINSURANCE_CAP_EXCEEDED")

    # Disclosure presence (only when provided)
    if "present_disclosures" in claim:
        required = claim.get("required_disclosures")
        eval_kwargs = {"provenance": str(claim.get("disclosure_provenance", "UNVERIFIED_POLICY_FIXTURE"))}
        if required is not None:
            eval_kwargs["required"] = required
        disc = evaluate_disclosures(claim.get("present_disclosures") or [], **eval_kwargs)
        checks["disclosures"] = disc.as_dict()
        if not disc.is_complete:
            flags.append("MISSING_DISCLOSURES")

    # Optional PII redaction preview (never include raw values when salt provided)
    redacted = None
    quarantined = False
    if salt is not None:
        redacted, quarantined = redact_record_nested(claim, salt)
        checks["pii"] = {"quarantined": quarantined, "redacted": redacted}

    # de-dupe flags preserving order
    seen = set()
    uniq_flags: List[str] = []
    for f in flags:
        if f not in seen:
            seen.add(f)
            uniq_flags.append(f)

    report = {
        "schema_version": "1.0",
        "claim_id": claim.get("claim_id"),
        "ok": len(uniq_flags) == 0,
        "review_required": True,
        "flags": uniq_flags,
        "checks": checks,
    }
    report["summary"] = format_claim_audit(report)
    return report


def safe_audit_claim(claim: Any, *, salt: Optional[bytes] = None) -> Dict[str, Any]:
    """Fail-closed wrapper: never raises; returns an error report on bad input."""
    try:
        return audit_claim(claim, salt=salt)
    except Exception as exc:
        claim_id = claim.get("claim_id") if isinstance(claim, dict) else None
        return {
            "schema_version": "1.0",
            "claim_id": claim_id,
            "ok": False,
            "review_required": True,
            "flags": ["INVALID_INPUT"],
            "error": f"{type(exc).__name__}: {exc}",
            "checks": {},
            "summary": f"{claim_id or '(no claim_id)'}: FLAGGED [INVALID_INPUT] — review required.",
        }


def format_claim_audit(report: Dict[str, Any]) -> str:
    """One-line human-readable summary."""
    claim_id = report.get("claim_id") or "(no claim_id)"
    flags = report.get("flags") or []
    if not flags:
        return f"{claim_id}: OK (no flags) — review still required."
    return f"{claim_id}: FLAGGED [{', '.join(flags)}] — review required."
