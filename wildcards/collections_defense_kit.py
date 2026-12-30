"""Collections-defense timeline kit (FDCPA/Reg F safe scaffolding, stdlib-only)."""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List


def build_collections_kit(*, collector: str = "Collector", account_ref: str = "ACCOUNT", notice_date: str = "", contact_log: List[Dict[str, Any]] | None = None) -> Dict[str, Any]:
    events: List[Dict[str, Any]] = []
    events.append({"date": notice_date, "action": "NOTICE_RECEIVED", "note": f"Collector: {collector}"})
    events.append({"date": notice_date, "action": "DEBT_VALIDATION_REQUESTED", "note": "Request itemized validation and original creditor details (15 U.S.C. § 1692g; Reg F)."})
    events.append({"date": notice_date, "action": "DISPUTE_PRESERVED", "note": "Preserve evidence and pause payment until validation/review."})
    for e in (contact_log or []):
        if isinstance(e, dict):
            events.append({"date": str(e.get("date") or notice_date), "action": str(e.get("action") or "CONTACT_LOG"), "note": str(e.get("note") or "")})
    chained = []
    prev = "GENESIS"
    for ev in events:
        entry = {**ev, "prev_hash": prev}
        h = hashlib.sha256(json.dumps(entry, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()
        entry["hash"] = h
        chained.append(entry)
        prev = h
    letter_en = (
        f"To: {collector}\nAccount: {account_ref}\nDate: {notice_date}\n\n"
        "I am requesting written validation of this debt, including itemization, original creditor, and amount basis. "
        "I dispute any amount not verified. Please communicate in writing and preserve all records."
    )
    return {"engine": "collections_defense_kit", "account_ref": account_ref, "collector": collector,
            "events": chained, "event_count": len(chained), "head_hash": prev,
            "validation_letter_en": letter_en,
            "summary": f"Built collections defense kit with {len(chained)} chained event(s).",
            "next_steps": ["Send validation request by trackable method.", "Keep all notices/call logs and do not ignore deadlines."],
            "disclaimer": "Informational only. Not legal advice. Confirm FDCPA/Reg F applicability for your case."}
