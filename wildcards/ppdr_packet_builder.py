"""GFE-vs-final-bill PPDR packet builder (45 CFR 149.620 triage, stdlib-only)."""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List

THRESHOLD_CENTS = 40000  # $400


def _sha(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()


def build_ppdr_packet(*, gfe: Dict[str, Any], final_bill: Dict[str, Any]) -> Dict[str, Any]:
    gfe_total = int(gfe.get("total_cents") or gfe.get("gfe_total_cents") or 0)
    bill_total = int(final_bill.get("total_cents") or final_bill.get("billed_cents") or 0)
    delta = bill_total - gfe_total
    eligible = delta >= THRESHOLD_CENTS
    exhibits = [
        {"id": "EX-01", "name": "good_faith_estimate.json", "sha256": _sha(gfe)},
        {"id": "EX-02", "name": "final_bill.json", "sha256": _sha(final_bill)},
    ]
    packet = {
        "engine": "ppdr_packet_builder",
        "gfe_total_cents": gfe_total,
        "final_bill_cents": bill_total,
        "variance_cents": delta,
        "threshold_cents": THRESHOLD_CENTS,
        "ppdr_eligible": eligible,
        "filing_window_days": 120,
        "exhibits": exhibits,
        "next_steps": [
            "Confirm selected provider/facility and PPDR filing window (120 days from bill; confirm current HHS rules).",
            "Attach GFE, final bill, and proof of payment/collection notice if applicable.",
        ] if eligible else ["Variance below $400 threshold; request written correction/itemized bill instead of PPDR."],
        "disclaimer": "Informational only. Verify PPDR eligibility, provider identity, and deadlines before filing.",
    }
    packet["summary"] = f"PPDR {'eligible' if eligible else 'not eligible'}: variance {delta} cents (threshold {THRESHOLD_CENTS})."
    packet["packet_sha256"] = _sha(packet)
    return packet
