"""Privacy-safe advocate handoff summary (no raw PII; informational)."""
from __future__ import annotations
from typing import Any, Dict, List

def build_advocate_handoff_summary(*, case_id:str, flagged_lines:List[Dict[str,Any]], total_billed_cents:int, total_target_cents:int, citation_ids:List[str], evidence_hashes:List[str], next_steps:List[str]) -> Dict[str,Any]:
    return {
        "case_id": case_id,
        "flagged_line_count": len(flagged_lines or []),
        "total_billed_cents": int(total_billed_cents),
        "total_target_cents": int(total_target_cents),
        "potential_reduction_cents": int(total_billed_cents)-int(total_target_cents),
        "citation_ids": list(citation_ids or []),
        "evidence_hashes": list(evidence_hashes or []),
        "next_steps": list(next_steps or []),
        "contains_raw_pii": False,
        "disclaimer":"Informational only, not legal/financial advice. Share only redacted/HMAC-masked evidence.",
    }
