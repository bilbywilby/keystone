"""Deterministic X12 837P/835 diffing engine (stdlib-only).

Parses a minimal, deterministic X12 subset and diffs a submitted claim
(transaction set 837P) against a remittance advice (transaction set 835).

Auto-dispute triggers:
* SILENT_DOWNCODING - remittance allowed_cents < submitted allowed_cents
  without a downcode reason ("DR") in remittance reason codes.
* UNBUNDLED_NCCI_PTP - remittance denial present ("DEN", "AL", "DENIED")
  without a bundling indicator ("BUNDLE", "BUNDLED").
* MISSING_MODIFIER_OVERRIDE - submitted line carries modifier "25" or "59"
  missing from the corresponding remittance line.
* MISSING_LINE / EXTRA_LINE - service line IDs present on only one side.

Grammar (envelope tags such as ISA, GS, TA1 are ignored):
    ST*<type>*<control>
    CLM*<claim_id>
    SVC*<svc_id>*<service_code>*<modifiers>*<billed_cents>*<allowed_cents>*<paid_cents>[*<reason_codes>]
        - 837P: 6 fields after tag
        - 835:  7 fields after tag (last is comma-separated reason_codes, may be empty)
    SE*<count>*<control>
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .hash_chain import append_chained_jsonl

FLAG_SILENT_DOWNCODING = "SILENT_DOWNCODING"
FLAG_UNBUNDLED_NCCI_PTP = "UNBUNDLED_NCCI_PTP"
FLAG_MISSING_MODIFIER_OVERRIDE = "MISSING_MODIFIER_OVERRIDE"
FLAG_MISSING_LINE = "MISSING_LINE"
FLAG_EXTRA_LINE = "EXTRA_LINE"

DOWNCODE_REASONS = {"DR"}
DENIAL_REASONS = {"DEN", "AL", "DENIED"}
BUNDLE_REASONS = {"BUNDLE", "BUNDLED"}
TRACKED_MODIFIERS = {"25", "59"}

STATUTE_CITATIONS = {
    FLAG_SILENT_DOWNCODING: "45 C.F.R. Part 149",
    FLAG_UNBUNDLED_NCCI_PTP: "45 C.F.R. Part 149",
    FLAG_MISSING_MODIFIER_OVERRIDE: "45 C.F.R. Part 149",
    FLAG_MISSING_LINE: "45 C.F.R. Part 149",
    FLAG_EXTRA_LINE: "45 C.F.R. Part 149",
}

DISCLAIMER = (
    "Informational diff only; not legal or billing advice. "
    "Verify flagged lines against payer contracts, CMS NCCI PTP edits, and full X12 835/837P records."
)


def _split_segments(text: str) -> List[Tuple[str, List[str]]]:
    if not isinstance(text, str):
        raise TypeError("X12 payload must be a string")
    segments: List[Tuple[str, List[str]]] = []
    for raw in text.splitlines():
        line = raw.strip("\r").strip()
        if not line:
            continue
        if "*" not in line:
            raise ValueError(f"Malformed X12 segment (missing '*'): {line!r}")
        parts = line.rstrip("~").split("*")
        segments.append((parts[0], parts[1:]))
    return segments


def _extract_transaction(
    segments: List[Tuple[str, List[str]]], expected_type: str
) -> List[Tuple[str, List[str]]]:
    matches: List[List[Tuple[str, List[str]]]] = []
    current_type: Optional[str] = None
    current_body: List[Tuple[str, List[str]]] = []

    for tag, fields in segments:
        if tag == "ST":
            if current_type is not None:
                raise ValueError("Nested ST segment without closing SE")
            if len(fields) < 1:
                raise ValueError("ST segment missing transaction set type")
            current_type = fields[0]
            current_body = []
        elif tag == "SE":
            if current_type is None:
                raise ValueError("SE segment without matching ST")
            if current_type == expected_type:
                matches.append(current_body)
            current_type = None
            current_body = []
        elif current_type is not None:
            current_body.append((tag, fields))

    if current_type is not None:
        raise ValueError(f"Unclosed ST transaction set: {current_type}")
    if len(matches) != 1:
        raise ValueError(
            f"Expected exactly one ST*{expected_type} transaction set, found {len(matches)}"
        )
    return matches[0]


def _parse_nonneg_int(value: str, field_name: str) -> int:
    if not value.isdigit():
        raise ValueError(f"Invalid non-negative integer for {field_name}: {value!r}")
    return int(value)


def _parse_csv_codes(value: str) -> List[str]:
    if not value.strip():
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def _parse_claim(text: str, expected_type: str) -> Tuple[str, Dict[str, Dict[str, Any]]]:
    segments = _split_segments(text)
    body = _extract_transaction(segments, expected_type)
    claim_id = ""
    lines: Dict[str, Dict[str, Any]] = {}
    is_remittance = expected_type == "835"
    expected_fields = 7 if is_remittance else 6

    for tag, fields in body:
        if tag == "CLM" and not claim_id:
            if not fields or not fields[0].strip():
                raise ValueError("CLM segment missing claim_id")
            claim_id = fields[0].strip()
        elif tag == "SVC":
            if len(fields) != expected_fields:
                raise ValueError(
                    f"SVC segment in {expected_type} requires {expected_fields} fields, got {len(fields)}"
                )
            svc_id = fields[0].strip()
            if not svc_id:
                raise ValueError("SVC segment missing svc_id")
            if svc_id in lines:
                raise ValueError(f"Duplicate svc_id in {expected_type}: {svc_id!r}")
            entry: Dict[str, Any] = {
                "svc_id": svc_id,
                "service_code": fields[1].strip(),
                "modifiers": _parse_csv_codes(fields[2]),
                "billed_cents": _parse_nonneg_int(fields[3], "billed_cents"),
                "allowed_cents": _parse_nonneg_int(fields[4], "allowed_cents"),
                "paid_cents": _parse_nonneg_int(fields[5], "paid_cents"),
            }
            if is_remittance:
                entry["reason_codes"] = _parse_csv_codes(fields[6])
            lines[svc_id] = entry

    return claim_id, lines


def _make_flag(
    code: str,
    svc_id: str,
    detail: str,
    submitted: Optional[Dict[str, Any]],
    remittance: Optional[Dict[str, Any]],
    delta_cents: Optional[int] = None,
) -> Dict[str, Any]:
    return {
        "code": code,
        "svc_id": svc_id,
        "detail": detail,
        "submitted": submitted,
        "remittance": remittance,
        "statute_citation": STATUTE_CITATIONS[code],
        "delta_cents": delta_cents,
    }


def diff_x12_835_837(
    *,
    submitted_x12: str,
    remittance_x12: str,
    claim_id: str = "",
    ledger_path: Optional[str | Path] = None,
) -> Dict[str, Any]:
    """Diff an X12 837P submitted claim against an X12 835 remittance advice."""
    sub_claim_id, sub_lines = _parse_claim(submitted_x12, "837P")
    rem_claim_id, rem_lines = _parse_claim(remittance_x12, "835")
    resolved_claim_id = claim_id or sub_claim_id or rem_claim_id

    flags: List[Dict[str, Any]] = []
    for svc_id in sorted(set(sub_lines) | set(rem_lines)):
        sub = sub_lines.get(svc_id)
        rem = rem_lines.get(svc_id)

        if sub is not None and rem is None:
            flags.append(
                _make_flag(
                    FLAG_MISSING_LINE,
                    svc_id,
                    f"Submitted line {svc_id} ({sub['service_code']}) missing from 835 remittance.",
                    sub,
                    None,
                    sub["allowed_cents"],
                )
            )
            continue

        if rem is not None and sub is None:
            flags.append(
                _make_flag(
                    FLAG_EXTRA_LINE,
                    svc_id,
                    f"Remittance line {svc_id} ({rem['service_code']}) not found in 837P claim.",
                    None,
                    rem,
                    None,
                )
            )
            continue

        assert sub is not None and rem is not None
        reasons = set(rem["reason_codes"])

        # 1. Silent downcoding
        if rem["allowed_cents"] < sub["allowed_cents"] and not (reasons & DOWNCODE_REASONS):
            delta = sub["allowed_cents"] - rem["allowed_cents"]
            flags.append(
                _make_flag(
                    FLAG_SILENT_DOWNCODING,
                    svc_id,
                    (
                        f"Remittance allowed_cents ({rem['allowed_cents']}) is below submitted "
                        f"({sub['allowed_cents']}) without DR downcode reason."
                    ),
                    sub,
                    rem,
                    delta,
                )
            )

        # 2. Unbundled NCCI PTP denial
        if (reasons & DENIAL_REASONS) and not (reasons & BUNDLE_REASONS):
            flags.append(
                _make_flag(
                    FLAG_UNBUNDLED_NCCI_PTP,
                    svc_id,
                    f"Denial reason(s) {sorted(reasons & DENIAL_REASONS)} without bundling indicator.",
                    sub,
                    rem,
                    sub["allowed_cents"] - rem["paid_cents"],
                )
            )

        # 3. Missing modifier override (25/59)
        sub_mods = set(sub["modifiers"])
        rem_mods = set(rem["modifiers"])
        missing_overrides = sorted((sub_mods & TRACKED_MODIFIERS) - rem_mods)
        if missing_overrides:
            flags.append(
                _make_flag(
                    FLAG_MISSING_MODIFIER_OVERRIDE,
                    svc_id,
                    f"Submitted modifier override(s) {missing_overrides} missing in remittance.",
                    sub,
                    rem,
                    None,
                )
            )

    if ledger_path and flags:
        entries = [
            {
                "kind": "x12_835_837_flag",
                "claim_id": resolved_claim_id,
                "flag": flag,
            }
            for flag in flags
        ]
        append_chained_jsonl(Path(ledger_path), entries)

    return {
        "claim_id": resolved_claim_id,
        "submitted_lines": len(sub_lines),
        "remittance_lines": len(rem_lines),
        "flag_count": len(flags),
        "ok": len(flags) == 0,
        "flags": flags,
        "disclaimer": DISCLAIMER,
    }
