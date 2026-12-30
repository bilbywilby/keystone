"""Deterministic direct-pay junk-fee / facility-fee detector (stdlib-only)."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List


def _cents(v: Any) -> int:
    if isinstance(v, bool) or v is None or str(v).strip() == "":
        return 0
    if isinstance(v, int):
        return v
    s = str(v).strip()
    if "." in s:
        return int((Decimal(s) * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return int(s)


def detect_junk_fees(*, lines: List[Dict[str, Any]]) -> Dict[str, Any]:
    findings = []
    total = 0
    for idx, line in enumerate(lines or []):
        if not isinstance(line, dict):
            raise ValueError(f"lines[{idx}] must be an object")
        code = str(line.get("code") or line.get("cpt") or line.get("hcpcs") or "").strip().upper()
        rev = str(line.get("rev_code") or line.get("revenue_code") or "").strip()
        desc = str(line.get("description") or line.get("desc") or "").lower()
        pos = str(line.get("pos") or line.get("place_of_service") or "").strip()
        cents = _cents(line.get("billed_cents", line.get("charged_cents", line.get("amount_cents", 0))))
        flags = []
        if rev in {"0450", "0451", "0452", "0459", "0981"} or "facility fee" in desc or "facility charge" in desc:
            flags.append("FACILITY_FEE_REVIEW")
        if "observation" in desc and code.startswith("9928"):
            flags.append("OBSERVATION_ED_UPCODING_REVIEW")
        if "trauma activation" in desc or rev == "068X":
            flags.append("TRAUMA_ACTIVATION_REVIEW")
        if ("suppl" in desc or "supply" in desc) and cents > 5000:
            flags.append("HIGH_SUPPLY_CHARGE_REVIEW")
        if code in {"J3490", "J7999", "A9270"} and cents > 0:
            flags.append("UNSPECIFIED_CODE_REVIEW")
        disputed = cents if flags else 0
        if flags:
            total += disputed
        findings.append({"index": idx, "code": code, "rev_code": rev, "billed_cents": cents, "flags": flags, "disputed_cents": disputed, "status": "FLAGGED" if flags else "OK"})
    next_steps = ["Request itemized bill and clinical/operational support for flagged facility/supply/unclassified charges; dispute unsupported junk fees in writing."] if total else ["No junk-fee heuristics triggered from provided lines."]
    return {
        "engine": "junk_fee_detector",
        "line_count": len(lines or []),
        "flagged_count": sum(1 for f in findings if f["flags"]),
        "total_disputed_cents": total,
        "findings": findings,
        "next_steps": next_steps,
        "disclaimer": "Informational heuristic only. Verify coding, POS, and clinical documentation before dispute.",
    }
