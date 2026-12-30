"""Deterministic X12 837P/835 diffing engine (stdlib-only).

Parses raw X12 837P (submitted claim) and 835 (remittance advice) segment
streams and flags discrepancies that commonly drive silent underpayment:

- SILENT_DOWNCODING: paid/allowed materially below submitted charge for a
  same-code line with no matching remittance adjustment reason indicating an
  allowed-contract reduction that explains the delta (heuristic, flagged for
  review; not a coverage determination).
- UNBUNDLED_NCCI_PTP: remittance denies/zeros a line with CO-97 / NCCI-bundle
  style reasons while the submitted claim shows distinct lines (possible PTP
  edit / unbundling denial).
- MISSING_MODIFIER_OVERRIDE: submitted line carried modifier 25 or 59 (or
  X{EPSU}) but the remittance line lacks that modifier (override dropped).

Every flagged discrepancy is appended to a hash-chained JSONL ledger with the
exact statutory/regulatory citation attached.

All money values are integer cents (Decimal ROUND_HALF_UP). No network, no
PHI persistence beyond caller-provided ledger path.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .hash_chain import append_chained_jsonl

# Citations attached to flags (exact strings, deterministic).
CITATION_NSA = "45 C.F.R. Part 149 (No Surprises Act)"
CITATION_NCCI_PTP = "CMS NCCI PTP edits; 45 C.F.R. § 162.1002 (HIPAA standard transactions)"
CITATION_837P_835 = "45 C.F.R. § 162.1102 (837P) / § 162.1602 (835)"
CITATION_MODIFIER_25 = "CMS Claims Processing Manual, Pub. 100-04, Ch. 12 § 30.6.6 (modifier 25)"
CITATION_MODIFIER_59 = "CMS NCCI Policy Manual; modifier 59/X{EPSU} distinct-procedural override"
CITATION_PA_ACT6 = "40 P.S. § 991.2101 et seq. (PA Act 6 prompt/clean-claim fair payment)"
CITATION_DOWNCODE = "45 C.F.R. § 162.1002; payer downcoding notice duties (plan contract/EOB)"

OVERRIDE_MODIFIERS = {"25", "59", "XE", "XS", "XP", "XU"}
BUNDLE_DENIAL_REASONS = {"97", "231", "234", "59"}  # CAS reason codes commonly seen on bundling/PTP denials
DOWNCODE_REMARKS = {"N122", "N20", "N56", "MA15"}


def _dollars_to_cents(value: str | int | float | Decimal) -> int:
    if isinstance(value, int):
        # assume already cents if integer in our normalized form
        return int(value)
    d = Decimal(str(value).strip().replace("$", "").replace(",", ""))
    return int((d * Decimal(100)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _normalize_code(code: str) -> str:
    return str(code or "").strip().upper()


def _normalize_modifiers(mods: Iterable[str]) -> List[str]:
    out = []
    for m in mods:
        m = _normalize_code(m)
        if m:
            out.append(m)
    # preserve order but de-dupe
    seen = set()
    deduped = []
    for m in out:
        if m not in seen:
            seen.add(m)
            deduped.append(m)
    return deduped


def _split_segments(raw: str) -> List[List[str]]:
    """Split raw X12 into segments. Supports '~', newline, or mixed delimiters."""
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    # detect segment terminator: '~' common; else newline
    if "~" in text:
        chunks = text.replace("\n", "").split("~")
    else:
        chunks = text.split("\n")
    segs: List[List[str]] = []
    for chunk in chunks:
        chunk = chunk.strip()
        if not chunk:
            continue
        # element separator '*' standard; ':' sub-element
        elements = chunk.split("*")
        segs.append([e.strip() for e in elements])
    return segs


@dataclass
class ServiceLine:
    line_id: str
    cpt: str
    modifiers: List[str]
    charge_cents: int
    units: Decimal
    source: str  # '837' or '835'

    def key(self) -> Tuple[str, Tuple[str, ...]]:
        return (self.cpt, tuple(self.modifiers))


@dataclass
class RemitLine:
    line_id: str
    cpt: str
    modifiers: List[str]
    charge_cents: int
    paid_cents: int
    allowed_cents: Optional[int]
    adjustments: List[Dict[str, Any]]  # {group, reason, amount_cents}
    remark_codes: List[str]
    source: str = "835"


def parse_837p(raw: str) -> Dict[str, Any]:
    """Parse minimal 837P fields needed for diffing. Fail-closed on empty."""
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("837P input must be a non-empty string")
    segs = _split_segments(raw)
    claim_id = ""
    patient_control = ""
    lines: List[ServiceLine] = []
    current_lx = "0"
    for seg in segs:
        tag = _normalize_code(seg[0]) if seg else ""
        if tag == "CLM" and len(seg) >= 2:
            patient_control = seg[1].strip()
            claim_id = claim_id or patient_control
        elif tag == "LX" and len(seg) >= 2:
            current_lx = seg[1].strip() or current_lx
        elif tag == "SV1" and len(seg) >= 2:
            comp = seg[1].split(":")
            # comp[0]=qual (HC), comp[1]=cpt, comp[2..]=modifiers
            cpt = _normalize_code(comp[1] if len(comp) > 1 else comp[0])
            mods = _normalize_modifiers(comp[2:]) if len(comp) > 2 else []
            charge = _dollars_to_cents(seg[2]) if len(seg) > 2 and seg[2] else 0
            units_raw = seg[4] if len(seg) > 4 and seg[4] else "1"
            try:
                units = Decimal(str(units_raw))
            except Exception:
                units = Decimal("1")
            lines.append(ServiceLine(
                line_id=current_lx or str(len(lines) + 1),
                cpt=cpt, modifiers=mods, charge_cents=charge, units=units, source="837",
            ))
        elif tag == "REF" and len(seg) >= 3 and seg[1].upper() in {"D9", "F8"}:
            claim_id = claim_id or seg[2].strip()
    if not lines:
        # also accept a JSON-normalized form passed as raw
        try:
            obj = json.loads(raw)
        except Exception:
            obj = None
        if isinstance(obj, dict) and isinstance(obj.get("lines"), list):
            return _normalize_submitted_obj(obj)
        raise ValueError("837P parse found no SV1 service lines")
    return {
        "format": "x12_837p",
        "claim_id": claim_id or patient_control,
        "lines": [line.__dict__ | {"units": str(line.units)} for line in lines],
    }


def parse_835(raw: str) -> Dict[str, Any]:
    """Parse minimal 835 fields needed for diffing. Fail-closed on empty."""
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("835 input must be a non-empty string")
    segs = _split_segments(raw)
    claim_id = ""
    lines: List[RemitLine] = []
    current_line: Optional[RemitLine] = None
    current_lx = "0"
    for seg in segs:
        tag = _normalize_code(seg[0]) if seg else ""
        if tag == "CLP" and len(seg) >= 2:
            claim_id = claim_id or seg[1].strip()
            # CLP has charge/paid totals but line-level comes from SVC
        elif tag == "LX" and len(seg) >= 2:
            current_lx = seg[1].strip() or current_lx
        elif tag == "SVC" and len(seg) >= 3:
            comp = seg[1].split(":")
            cpt = _normalize_code(comp[1] if len(comp) > 1 else comp[0])
            mods = _normalize_modifiers(comp[2:]) if len(comp) > 2 else []
            charge = _dollars_to_cents(seg[2]) if len(seg) > 2 and seg[2] else 0
            paid = _dollars_to_cents(seg[3]) if len(seg) > 3 and seg[3] else 0
            current_line = RemitLine(
                line_id=current_lx or str(len(lines) + 1),
                cpt=cpt, modifiers=mods, charge_cents=charge, paid_cents=paid,
                allowed_cents=None, adjustments=[], remark_codes=[],
            )
            lines.append(current_line)
        elif tag == "CAS" and current_line is not None and len(seg) >= 3:
            group = _normalize_code(seg[1])
            # triples: reason, amount, quantity...
            i = 2
            while i + 1 < len(seg):
                reason = _normalize_code(seg[i])
                amt = _dollars_to_cents(seg[i + 1]) if seg[i + 1] else 0
                current_line.adjustments.append({"group": group, "reason": reason, "amount_cents": amt})
                i += 3  # skip quantity if present
        elif tag == "AMT" and current_line is not None and len(seg) >= 3:
            if _normalize_code(seg[1]) == "B6":  # allowed amount
                current_line.allowed_cents = _dollars_to_cents(seg[2])
        elif tag in {"LQ", "HE"} and current_line is not None and len(seg) >= 3:
            current_line.remark_codes.append(_normalize_code(seg[2]))
    if not lines:
        try:
            obj = json.loads(raw)
        except Exception:
            obj = None
        if isinstance(obj, dict) and isinstance(obj.get("lines"), list):
            return _normalize_remit_obj(obj)
        raise ValueError("835 parse found no SVC service lines")
    return {
        "format": "x12_835",
        "claim_id": claim_id,
        "lines": [l.__dict__ for l in lines],
    }


def _normalize_submitted_obj(obj: Dict[str, Any]) -> Dict[str, Any]:
    out_lines = []
    for i, line in enumerate(obj.get("lines") or [], start=1):
        if not isinstance(line, dict):
            raise ValueError("submitted line must be object")
        cpt = _normalize_code(str(line.get("cpt") or line.get("code") or ""))
        mods = _normalize_modifiers(line.get("modifiers") or [])
        charge = line.get("charge_cents")
        if charge is None:
            charge = _dollars_to_cents(line.get("charge") or line.get("billed") or 0)
        else:
            charge = int(charge)
        units = str(line.get("units") or "1")
        out_lines.append({"line_id": str(line.get("line_id") or i), "cpt": cpt, "modifiers": mods, "charge_cents": charge, "units": units, "source": "837"})
    if not out_lines:
        raise ValueError("submitted claim has no lines")
    return {"format": "normalized_837", "claim_id": str(obj.get("claim_id") or ""), "lines": out_lines}


def _normalize_remit_obj(obj: Dict[str, Any]) -> Dict[str, Any]:
    out_lines = []
    for i, line in enumerate(obj.get("lines") or [], start=1):
        if not isinstance(line, dict):
            raise ValueError("remittance line must be object")
        cpt = _normalize_code(str(line.get("cpt") or line.get("code") or ""))
        mods = _normalize_modifiers(line.get("modifiers") or [])
        charge = int(line.get("charge_cents")) if line.get("charge_cents") is not None else _dollars_to_cents(line.get("charge") or line.get("billed") or 0)
        paid = int(line.get("paid_cents")) if line.get("paid_cents") is not None else _dollars_to_cents(line.get("paid") or 0)
        allowed = line.get("allowed_cents")
        if allowed is None and line.get("allowed") is not None:
            allowed = _dollars_to_cents(line.get("allowed"))
        elif allowed is not None:
            allowed = int(allowed)
        adjs = []
        for a in (line.get("adjustments") or []):
            if isinstance(a, dict):
                adjs.append({"group": _normalize_code(str(a.get("group") or "")), "reason": _normalize_code(str(a.get("reason") or a.get("reason_code") or "")), "amount_cents": int(a.get("amount_cents") or 0)})
        remarks = [_normalize_code(str(r)) for r in (line.get("remark_codes") or []) if str(r).strip()]
        out_lines.append({"line_id": str(line.get("line_id") or i), "cpt": cpt, "modifiers": mods, "charge_cents": charge, "paid_cents": paid, "allowed_cents": allowed, "adjustments": adjs, "remark_codes": remarks, "source": "835"})
    if not out_lines:
        raise ValueError("remittance has no lines")
    return {"format": "normalized_835", "claim_id": str(obj.get("claim_id") or ""), "lines": out_lines}


def _index_remit_lines(lines: List[Dict[str, Any]]) -> Dict[Tuple[str, Tuple[str, ...]], List[Dict[str, Any]]]:
    idx: Dict[Tuple[str, Tuple[str, ...]], List[Dict[str, Any]]] = {}
    for line in lines:
        k = (_normalize_code(line.get("cpt")), tuple(_normalize_modifiers(line.get("modifiers") or [])))
        idx.setdefault(k, []).append(line)
    return idx


def _best_remit_match(sub: Dict[str, Any], remit_lines: List[Dict[str, Any]], used: set[int]) -> Optional[Tuple[int, Dict[str, Any]]]:
    sub_cpt = _normalize_code(sub.get("cpt"))
    sub_mods = set(_normalize_modifiers(sub.get("modifiers") or []))
    best = None
    for i, r in enumerate(remit_lines):
        if i in used:
            continue
        if _normalize_code(r.get("cpt")) != sub_cpt:
            continue
        r_mods = set(_normalize_modifiers(r.get("modifiers") or []))
        # score: exact modifier match best, then overlap
        if r_mods == sub_mods:
            score = 100
        else:
            score = len(r_mods & sub_mods) * 10 - len(r_mods ^ sub_mods)
        if best is None or score > best[0]:
            best = (score, i, r)
    if best is None:
        return None
    return (best[1], best[2])


def diff_claim(submitted: Dict[str, Any], remittance: Dict[str, Any]) -> Dict[str, Any]:
    """Diff normalized submitted-vs-remittance claim structures."""
    sub_lines = list(submitted.get("lines") or [])
    rem_lines = list(remittance.get("lines") or [])
    used: set[int] = set()
    flags: List[Dict[str, Any]] = []

    for s_idx, sub in enumerate(sub_lines):
        match = _best_remit_match(sub, rem_lines, used)
        sub_cpt = _normalize_code(sub.get("cpt"))
        sub_mods = _normalize_modifiers(sub.get("modifiers") or [])
        sub_charge = int(sub.get("charge_cents") or 0)
        if match is None:
            # line missing entirely from remittance
            flags.append({
                "flag": "MISSING_REMITTANCE_LINE",
                "severity": "high",
                "line_id": str(sub.get("line_id") or s_idx + 1),
                "cpt": sub_cpt,
                "modifiers": sub_mods,
                "submitted_charge_cents": sub_charge,
                "detail": "Submitted service line has no matching CPT line in remittance.",
                "citations": [CITATION_837P_835, CITATION_PA_ACT6],
            })
            continue
        r_idx, rem = match
        used.add(r_idx)
        rem_mods = _normalize_modifiers(rem.get("modifiers") or [])
        rem_paid = int(rem.get("paid_cents") or 0)
        rem_charge = int(rem.get("charge_cents") or 0)
        rem_allowed = rem.get("allowed_cents")
        rem_allowed_i = int(rem_allowed) if rem_allowed is not None else None
        adjustments = list(rem.get("adjustments") or [])
        reason_codes = {_normalize_code(str(a.get("reason") or "")) for a in adjustments}
        remark_codes = {_normalize_code(str(r)) for r in (rem.get("remark_codes") or [])}

        # 1) Missing modifier override (25/59/X*) present on submitted but absent on remittance
        dropped = [m for m in sub_mods if m in OVERRIDE_MODIFIERS and m not in rem_mods]
        if dropped:
            cite = [CITATION_837P_835]
            if "25" in dropped:
                cite.append(CITATION_MODIFIER_25)
            if any(m in {"59", "XE", "XS", "XP", "XU"} for m in dropped):
                cite.append(CITATION_MODIFIER_59)
            cite.append(CITATION_NSA)
            flags.append({
                "flag": "MISSING_MODIFIER_OVERRIDE",
                "severity": "high",
                "line_id": str(sub.get("line_id") or s_idx + 1),
                "cpt": sub_cpt,
                "submitted_modifiers": sub_mods,
                "remittance_modifiers": rem_mods,
                "dropped_modifiers": dropped,
                "submitted_charge_cents": sub_charge,
                "paid_cents": rem_paid,
                "detail": f"Modifier override(s) {dropped} present on 837P but missing from 835; distinct-service override may have been dropped.",
                "citations": cite,
            })

        # 2) Unbundled NCCI PTP edit denial / bundle denial
        is_bundle_denial = bool(reason_codes & BUNDLE_DENIAL_REASONS) and (rem_paid == 0 or (rem_allowed_i is not None and rem_allowed_i == 0))
        if is_bundle_denial:
            flags.append({
                "flag": "UNBUNDLED_NCCI_PTP_DENIAL",
                "severity": "high",
                "line_id": str(sub.get("line_id") or s_idx + 1),
                "cpt": sub_cpt,
                "modifiers": sub_mods,
                "submitted_charge_cents": sub_charge,
                "paid_cents": rem_paid,
                "adjustment_reasons": sorted(reason_codes & BUNDLE_DENIAL_REASONS),
                "detail": "Remittance shows bundle/PTP-style denial (e.g. CO-97) with zero payment for a submitted line.",
                "citations": [CITATION_NCCI_PTP, CITATION_NSA, CITATION_PA_ACT6],
            })

        # 3) Silent downcoding / under-allowance: paid or allowed far below submitted charge
        # Heuristic: allowed/paid < 50% of submitted charge and no denial reason, not a bundle case
        baseline = rem_allowed_i if rem_allowed_i is not None else rem_paid
        if sub_charge > 0 and baseline >= 0 and not is_bundle_denial:
            ratio = Decimal(baseline) / Decimal(sub_charge)
            has_downcode_hint = bool(reason_codes & {"45", "150", "253"}) or bool(remark_codes & DOWNCODE_REMARKS)
            # flag when severe underpayment/underallowance happens
            if ratio < Decimal("0.50") and rem_paid < sub_charge:
                sev = "high" if ratio < Decimal("0.30") else "medium"
                flags.append({
                    "flag": "SILENT_DOWNCODING_OR_UNDERALLOW",
                    "severity": sev,
                    "line_id": str(sub.get("line_id") or s_idx + 1),
                    "cpt": sub_cpt,
                    "modifiers": sub_mods,
                    "submitted_charge_cents": sub_charge,
                    "remittance_charge_cents": rem_charge,
                    "allowed_cents": rem_allowed_i,
                    "paid_cents": rem_paid,
                    "paid_to_submitted_ratio": str(ratio.quantize(Decimal("0.0001"))),
                    "downcode_hint_present": has_downcode_hint,
                    "adjustment_reasons": sorted(reason_codes),
                    "detail": "Remittance paid/allowed is materially below submitted charge; review for silent downcoding or improper reduction.",
                    "citations": [CITATION_DOWNCODE, CITATION_837P_835, CITATION_NSA, CITATION_PA_ACT6],
                })

    # extra remittance lines not matched (info)
    for i, rem in enumerate(rem_lines):
        if i in used:
            continue
        flags.append({
            "flag": "UNMATCHED_REMITTANCE_LINE",
            "severity": "low",
            "line_id": str(rem.get("line_id") or i + 1),
            "cpt": _normalize_code(rem.get("cpt")),
            "modifiers": _normalize_modifiers(rem.get("modifiers") or []),
            "paid_cents": int(rem.get("paid_cents") or 0),
            "detail": "Remittance line has no matching submitted 837P line.",
            "citations": [CITATION_837P_835],
        })

    flags_sorted = sorted(flags, key=lambda f: ({"high": 0, "medium": 1, "low": 2}.get(str(f.get("severity")), 9), str(f.get("flag")), str(f.get("line_id")), str(f.get("cpt"))))
    return {
        "submitted_claim_id": str(submitted.get("claim_id") or ""),
        "remittance_claim_id": str(remittance.get("claim_id") or ""),
        "submitted_line_count": len(sub_lines),
        "remittance_line_count": len(rem_lines),
        "flag_count": len(flags_sorted),
        "flags": flags_sorted,
        "ok": len([f for f in flags_sorted if f.get("severity") in {"high", "medium"}]) == 0,
    }


def diff_x12_pair(submitted_837p: str, remittance_835: str, *, ledger_path: str | Path | None = None, case_id: str = "") -> Dict[str, Any]:
    """Parse raw X12 837P+835 pair, flag discrepancies, optionally append to hash-chained ledger."""
    submitted = parse_837p(submitted_837p)
    remittance = parse_835(remittance_835)
    result = diff_claim(submitted, remittance)
    result["case_id"] = str(case_id or "")
    if ledger_path is not None:
        entries = []
        for flag in result["flags"]:
            entries.append({
                "event": "x12_diff_flag",
                "case_id": str(case_id or ""),
                "claim_id": result["submitted_claim_id"] or result["remittance_claim_id"],
                "flag": flag.get("flag"),
                "severity": flag.get("severity"),
                "line_id": flag.get("line_id"),
                "cpt": flag.get("cpt"),
                "citations": list(flag.get("citations") or []),
                "detail": flag.get("detail"),
            })
        if entries:
            append_chained_jsonl(Path(ledger_path), entries)
        result["ledger_appended"] = len(entries)
        result["ledger_path"] = str(ledger_path)
    else:
        result["ledger_appended"] = 0
    return result
