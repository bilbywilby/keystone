"""Deterministic direct-bill NCCI PTP unbundling analyzer (stdlib only)."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

_CENT = Decimal("0.01")
_ALLOWED_MODIFIERS = frozenset({"59", "XE", "XP", "XS", "XU"})


def _to_cents(value: Any) -> int:
    if isinstance(value, bool):
        raise ValueError("Boolean is not valid currency")
    dec = Decimal(str(value)).quantize(_CENT, rounding=ROUND_HALF_UP)
    return int(dec * 100)


def _from_cents(cents: int) -> str:
    return f"{(Decimal(cents) / Decimal(100)).quantize(_CENT, rounding=ROUND_HALF_UP):.2f}"


def evaluate_direct_bill_ncci(payload: dict[str, Any]) -> dict[str, Any]:
    """Evaluate direct-bill line items against CMS NCCI PTP column-1/column-2 pairs.

    Expected payload keys:
      - lines: list of dicts with code, charge, modifiers (optional list[str]), dos (optional str)
      - ptp_pairs: list of dicts with col1, col2, indicator (0|1|9), effective_start, effective_end
    """
    if not isinstance(payload, dict):
        raise ValueError("payload must be an object")
    lines = list(payload.get("lines") or [])
    pairs = list(payload.get("ptp_pairs") or [])

    by_code: dict[str, list[dict[str, Any]]] = {}
    quarantined: list[dict[str, Any]] = []
    accepted: list[dict[str, Any]] = []
    for idx, line in enumerate(lines):
        if not isinstance(line, dict):
            quarantined.append({"index": idx, "reasons": ["MALFORMED_LINE_NOT_OBJECT"]})
            continue
        code = str(line.get("code", "")).strip().upper()
        raw_mods = line.get("modifiers") or []
        if not isinstance(raw_mods, list):
            quarantined.append({"index": idx, "reasons": ["INVALID_MODIFIERS_NOT_LIST"]})
            continue
        mods = [str(m).strip().upper() for m in raw_mods]
        try:
            charge_cents = _to_cents(line.get("charge", "0.00"))
        except Exception as e:
            quarantined.append({"index": idx, "reasons": [f"INVALID_CHARGE:{e}"]})
            continue
        entry = {
            "index": idx,
            "code": code,
            "charge_cents": charge_cents,
            "modifiers": mods,
            "dos": str(line.get("dos", "")),
        }
        by_code.setdefault(code, []).append(entry)
        accepted.append(entry)

    findings: list[dict[str, Any]] = []
    flagged_cents = 0

    for pair in sorted(
        pairs,
        key=lambda p: (str(p.get("col1", "")).upper(), str(p.get("col2", "")).upper()),
    ):
        col1 = str(pair.get("col1", "")).strip().upper()
        col2 = str(pair.get("col2", "")).strip().upper()
        indicator = str(pair.get("indicator", "0")).strip()
        if col1 not in by_code or col2 not in by_code:
            continue

        for c2_entry in by_code[col2]:
            has_exempt_mod = any(m in _ALLOWED_MODIFIERS for m in c2_entry["modifiers"])
            if indicator == "0":
                status = "NCCI_BUNDLED_NO_OVERRIDE"
                reason = "INDICATOR_0_NEVER_BYPASS"
                disputed_cents = c2_entry["charge_cents"]
            elif indicator == "1" and not has_exempt_mod:
                status = "NCCI_UNBUNDLING_SUSPECT"
                reason = "MISSING_59_X_MODIFIER"
                disputed_cents = c2_entry["charge_cents"]
            elif indicator == "1" and has_exempt_mod:
                status = "NCCI_MODIFIER_PRESENT_VERIFY_CHART"
                reason = "EXEMPT_MODIFIER_REQUIRES_DOCUMENTATION"
                disputed_cents = 0
            else:
                status = "NCCI_INDICATOR_9_REVIEW"
                reason = "NON_PTP_OR_NA_INDICATOR"
                disputed_cents = 0

            flagged_cents += disputed_cents
            findings.append(
                {
                    "col1": col1,
                    "col2": col2,
                    "col2_line_index": c2_entry["index"],
                    "indicator": indicator,
                    "modifiers": c2_entry["modifiers"],
                    "status": status,
                    "reason_code": reason,
                    "line_charge": _from_cents(c2_entry["charge_cents"]),
                    "disputed_amount": _from_cents(disputed_cents),
                }
            )

    total_billed_cents = sum(int(e["charge_cents"]) for e in accepted)
    next_steps = []
    if quarantined:
        next_steps.append("Quarantined malformed line(s); fix line objects/modifiers/charges before relying on NCCI results.")
    if findings:
        next_steps.append("Request itemized bill/coding notes and dispute flagged unbundled lines in writing (cite NCCI PTP pair/indicator); verify modifier documentation where present.")
    else:
        next_steps.append("No NCCI PTP unbundling flags detected from provided lines/pairs; verify against current payer/NCCI tables.")
    return {
        "engine": "ncci_unbundling_engine",
        "line_count": len(lines),
        "accepted_line_count": len(lines) - len(quarantined),
        "quarantined_count": len(quarantined),
        "quarantined": quarantined,
        "finding_count": len(findings),
        "total_billed": _from_cents(total_billed_cents),
        "total_disputed": _from_cents(flagged_cents),
        "findings": findings,
        "next_steps": next_steps,
    }
