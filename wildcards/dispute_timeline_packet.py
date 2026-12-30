"""Build a neutral dispute timeline from ledger-like events (informational)."""
from __future__ import annotations
import json
from typing import Any, Dict, List

def build_dispute_timeline(*, case_id:str="", events:List[Dict[str,Any]]) -> Dict[str,Any]:
    out=[]
    for e in events or []:
        if not isinstance(e,dict): continue
        out.append({
            "ts_utc": e.get("ts_utc") or e.get("occurred_at"),
            "event_type": e.get("event_type"),
            "line_id": e.get("line_id"),
            "disposition": e.get("disposition"),
            "dispute_hold_until": e.get("dispute_hold_until"),
            "proof_sha256": e.get("proof_sha256"),
            "note": e.get("note",""),
        })
    out.sort(key=lambda x: (str(x.get("ts_utc") or ""), str(x.get("event_type") or "")))
    return {"case_id":case_id,"event_count":len(out),"events":out,"has_hold":any(e.get("dispute_hold_until") for e in out),"disclaimer":"Informational timeline only; keep original proofs and verify dates."}
