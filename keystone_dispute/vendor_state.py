from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List

VENDOR_STATES = frozenset({"UNSENT", "DISPUTE_SENT", "VENDOR_REPLY", "COUNTER_OFFERED", "DEADLOCKED", "SETTLEMENT_CLOSED"})
TERMINAL_STATES = frozenset({"SETTLEMENT_CLOSED"})
ALLOWED_EVENT_TYPES = {"DISPUTE_SENT", "VENDOR_REPLY", "SETTLEMENT_CLOSED"}


class VendorTransitionError(ValueError):
    pass


@dataclass(frozen=True)
class TransitionResult:
    line_key: str
    from_state: str
    to_state: str
    disposition: str


def current_vendor_state(events: List[Dict[str, Any]], line_id: str | None = None) -> str:
    key = line_id or "__LEDGER__"
    state = "UNSENT"
    for ev in events:
        ev_type = ev.get("event_type")
        if ev_type not in ALLOWED_EVENT_TYPES:
            continue
        ev_key = ev.get("line_id") or "__LEDGER__"
        if ev_key != key:
            continue
        if ev_type == "VENDOR_REPLY" and ev.get("disposition") == "COUNTER":
            state = "COUNTER_OFFERED"
        elif ev_type == "VENDOR_REPLY" and ev.get("disposition") == "DEADLOCK":
            state = "DEADLOCKED"
        else:
            state = ev_type
    return state


def validate_vendor_transition(events: List[Dict[str, Any]], event_type: str, *, line_id: str | None = None, disposition: str | None = None, settled_cents: int | None = None, counter_offer_cents: int | None = None, proof_sha256: str | None = None, allow_reopen: bool = False) -> TransitionResult:
    if event_type not in ALLOWED_EVENT_TYPES:
        raise VendorTransitionError(f"unsupported reply event_type: {event_type}")
    key = line_id or "__LEDGER__"
    from_state = current_vendor_state(events, line_id=line_id)
    norm_disp = (disposition or "").strip().upper()
    if event_type == "DISPUTE_SENT":
        to_state = "DISPUTE_SENT"
        if not norm_disp:
            norm_disp = "INITIAL_DISPUTE"
    elif event_type == "SETTLEMENT_CLOSED":
        to_state = "SETTLEMENT_CLOSED"
        if settled_cents is None or not isinstance(settled_cents, int) or isinstance(settled_cents, bool) or settled_cents < 0:
            raise VendorTransitionError("SETTLEMENT_CLOSED requires non-negative int settled_cents")
        if not proof_sha256 or len(proof_sha256) != 64:
            raise VendorTransitionError("SETTLEMENT_CLOSED requires 64-hex proof_sha256")
        if not norm_disp:
            norm_disp = "SETTLED"
    else:
        if norm_disp not in {"ACCEPT_COUNTER", "COUNTER", "REJECT", "REQUEST_DOCS", "ESCALATE", "DEADLOCK"}:
            raise VendorTransitionError(f"invalid VENDOR_REPLY disposition: {norm_disp or '<empty>'}")
        if norm_disp == "COUNTER":
            if counter_offer_cents is None or not isinstance(counter_offer_cents, int) or isinstance(counter_offer_cents, bool) or counter_offer_cents < 0:
                raise VendorTransitionError("COUNTER disposition requires non-negative counter_offer_cents")
            to_state = "COUNTER_OFFERED"
        elif norm_disp == "DEADLOCK":
            to_state = "DEADLOCKED"
        else:
            to_state = "VENDOR_REPLY"
    if from_state in TERMINAL_STATES and not allow_reopen:
        raise VendorTransitionError(f"line {key} is already in terminal state {from_state}")
    allowed = {
        "UNSENT": {"DISPUTE_SENT"},
        "DISPUTE_SENT": {"VENDOR_REPLY", "SETTLEMENT_CLOSED"},
        "VENDOR_REPLY": {"VENDOR_REPLY", "SETTLEMENT_CLOSED"},
        "COUNTER_OFFERED": {"VENDOR_REPLY", "SETTLEMENT_CLOSED"},
        "DEADLOCKED": {"VENDOR_REPLY", "SETTLEMENT_CLOSED"},
        "SETTLEMENT_CLOSED": set(),
    }
    if event_type not in allowed.get(from_state, set()) and not (allow_reopen and event_type == "DISPUTE_SENT"):
        raise VendorTransitionError(f"illegal transition for {key}: {from_state} -> {event_type}")
    return TransitionResult(line_key=key, from_state=from_state, to_state=to_state, disposition=norm_disp)
