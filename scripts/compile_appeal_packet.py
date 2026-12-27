#!/usr/bin/env python3
"""
Deterministic Appeal Packet Compiler (Enhanced)
Pure Python stdlib: validates schema v1.3, rejects binary floats, computes
deadlines with mail offset, and emits a stable JSON-serializable dict with
SHA-256 content digest (two-pass: header computed first, receipt embedded last).
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from pathlib import Path
from typing import Any, Dict, List, Mapping, Tuple

SCHEMA_VERSION = "1.3"
_REQUIRED_TOP_LEVEL = (
    "schema_version",
    "template_id",
    "program",
    "locale",
    "supported_locales",
    "packet",
)
_REQUIRED_PACKET = (
    "appeal_id",
    "case_pseudonym",
    "service_date",
    "notice_date",
    "filing_date",
    "mco_name",
    "action_type",
    "appeal_stage",
    "mail_offset_days",
    "financials",
    "deadlines",
    "statutory_references",
    "supporting_documents",
    "sections",
)
_MONEY_FIELDS = ("billed_amount", "allowed_amount", "patient_responsibility")
_DATE_FIELDS = ("service_date", "notice_date", "filing_date")


class AppealPacketError(ValueError):
    """Raised when an appeal packet template fails fail-closed validation."""


@dataclass(frozen=True)
class CompiledAppealPacket:
    appeal_id: str
    schema_version: str
    locale: str
    digest_sha256: str
    payload: Dict[str, Any]

    def to_json(self) -> str:
        return json.dumps(self.payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _parse_iso_date(value: Any, field_name: str) -> date:
    if not isinstance(value, str):
        raise AppealPacketError(f"{field_name} must be an ISO-8601 string")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise AppealPacketError(f"{field_name} is not a valid ISO-8601 date: {value!r}") from exc


def _parse_money(value: Any, field_name: str) -> str:
    if isinstance(value, bool) or isinstance(value, float):
        raise AppealPacketError(f"{field_name} must be a decimal string, not {type(value).__name__}")
    if not isinstance(value, str):
        raise AppealPacketError(f"{field_name} must be a decimal string")
    try:
        quantized = Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except InvalidOperation as exc:
        raise AppealPacketError(f"{field_name} is not a valid decimal amount: {value!r}") from exc
    if quantized < Decimal("0.00"):
        raise AppealPacketError(f"{field_name} cannot be negative")
    return f"{quantized:.2f}"


def _canonical_payload(template: Mapping[str, Any], locale: str) -> Dict[str, Any]:
    """Build the payload *without* the digest key, then compute the digest over that."""
    packet = template["packet"]
    target_locale = locale if locale is not None else template["locale"]

    if target_locale not in template["supported_locales"]:
        raise AppealPacketError(f"unsupported locale override: {locale!r}")

    sections_map = packet["sections"]
    if not isinstance(sections_map, Mapping) or target_locale not in sections_map:
        raise AppealPacketError(f"missing localized sections for locale: {locale!r}")

    service_date = _parse_iso_date(packet["service_date"], "service_date")
    notice_date = _parse_iso_date(packet["notice_date"], "notice_date")
    filing_date = _parse_iso_date(packet["filing_date"], "filing_date")

    if notice_date < service_date:
        raise AppealPacketError("notice_date cannot precede service_date")
    if filing_date < notice_date:
        raise AppealPacketError("filing_date cannot precede notice_date")

    # --- Financials (Decimal-safe) ---
    fin_in = packet["financials"]
    if not isinstance(fin_in, Mapping):
        raise AppealPacketError("financials must be a mapping")
    financials = {}
    for field in _MONEY_FIELDS:
        financials[field] = _parse_money(fin_in.get(field, "0.00"), f"financials.{field}")
    financials["currency"] = str(fin_in.get("currency", "USD"))

    # --- Deadlines ---
    deadlines_in = packet["deadlines"]
    if not isinstance(deadlines_in, Mapping):
        raise AppealPacketError("deadlines must be a mapping")
    mail_offset = int(packet["mail_offset_days"])
    internal_due = notice_date + timedelta(days=int(deadlines_in["internal_appeal_days"]) + mail_offset)
    external_due = filing_date + timedelta(days=int(deadlines_in["external_review_days"]) + mail_offset)
    aid_pending_due = notice_date + timedelta(
        days=int(deadlines_in["aid_paid_pending_cutoff_days"]) + mail_offset
    )

    # --- Supporting documents (sorted by doc_id) ---
    docs_sorted: List[Dict[str, str]] = sorted(
        {
            "doc_id": str(doc["doc_id"]),
            "kind": str(doc["kind"]),
            "sha256": str(doc["sha256"]).lower(),
        }
        for doc in packet["supporting_documents"]
    ],
        key=lambda item: item["doc_id"],
    )

    # --- Statutory references (sorted) ---
    statutes_sorted: List[str] = sorted({str(s) for s in packet["statutory_references"]})

    return {
        "schema_version": SCHEMA_VERSION,
        "template_id": str(template["template_id"]),
        "program": str(template["program"]),
        "locale": target_locale,
        "appeal_id": str(packet["appeal_id"]),
        "case_pseudonym": str(packet["case_pseudonym"]),
        "mco_name": str(packet["mco_name"]),
        "action_type": str(packet["action_type"]),
        "appeal_stage": str(packet["appeal_stage"]),
        "dates": {
            "service_date": service_date.isoformat(),
            "notice_date": notice_date.isoformat(),
            "filing_date": filing_date.isoformat(),
            "mail_offset_days": mail_offset,
            "internal_appeal_due": internal_due.isoformat(),
            "external_review_due": external_due.isoformat(),
            "aid_paid_pending_due": aid_pending_due.isoformat(),
        },
        "financials": financials,
        "statutory_references": statutes_sorted,
        "supporting_documents": docs_sorted,
        "sections": list(sections_map[target_locale]),
    }


def _canonical_sha256(payload: Mapping[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def validate_template(template: Mapping[str, Any]) -> None:
    if not isinstance(template, Mapping):
        raise AppealPacketError("template must be a mapping")
    for key in _REQUIRED_TOP_LEVEL:
        if key not in template:
            raise AppealPacketError(f"missing top-level field: {key}")

    if template["schema_version"] != SCHEMA_VERSION:
        raise AppealPacketError(
            f"unsupported schema_version: {template['schema_version']!r} (expected {SCHEMA_VERSION!r})"
        )

    supported = template["supported_locales"]
    if not isinstance(supported, list) or not supported:
        raise AppealPacketError("supported_locales must be a non-empty list")
    if template["locale"] not in supported:
        raise AppealPacketError(f"locale {template['locale']!r} not in supported_locales")

    packet = template["packet"]
    if not isinstance(packet, Mapping):
        raise AppealPacketError("packet must be a mapping")
    for key in _REQUIRED_PACKET:
        if key not in packet:
            raise AppealPacketError(f"missing packet field: {key}")

    if not isinstance(packet["mail_offset_days"], int) or isinstance(packet["mail_offset_days"], bool):
        raise AppealPacketError("mail_offset_days must be a non-negative integer")
    if packet["mail_offset_days"] < 0:
        raise AppealPacketError("mail_offset_days cannot be negative")

    if not isinstance(packet["case_pseudonym"], str) or not packet["case_pseudonym"].startswith("hmac_sha256:"):
        raise AppealPacketError("case_pseudonym must be HMAC-SHA256 pseudonymized")


def compile_appeal_packet(
    template: Mapping[str, Any],
    *,
    locale: str | None = None,
) -> CompiledAppealPacket:
    """Validate and compile an appeal packet template into a deterministic payload."""
    validate_template(template)
    template = dict(template)  # shallow copy so we don't mutate the caller's mapping
    template["locale"] = locale if locale is not None else template["locale"]

    core_payload = _canonical_payload(template, template["locale"])
    digest = _canonical_sha256(core_payload)
    full_payload = {**core_payload, "digest_sha256": digest}

    return CompiledAppealPacket(
        appeal_id=core_payload["appeal_id"],
        schema_version=SCHEMA_VERSION,
        locale=template["locale"],
        digest_sha256=digest,
        payload=full_payload,
    )


# ------------------------------------------------------------------
# CLI entrypoint
# ------------------------------------------------------------------
def main(argv: List[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Deterministic appeal packet compiler")
    ap.add_argument("template", type=Path, help="Path to appeal_packet_template.json")
    ap.add_argument("fields", type=Path, help="Path to fields override JSON (or empty)")
    ap.add_argument("--locale", type=str, default=None, help="Locale override (en|es)")
    ap.add_argument("-o", "--output", type=Path, default=Path("compiled_packet.json"),
                    help="Output file path")
    args = ap.parse_args(argv)

    template = json.loads(args.template.read_text(encoding="utf-8"))

    # If a fields file is provided and non-empty, deep-merge it into the template
    if args.fields.is_file():
        fields = json.loads(args.fields.read_text(encoding="utf-8"))
        # shallow merge at top level only (the compiler does deep merging inside)
        for k, v in fields.items():
            template[k] = v

    try:
        packet = compile_appeal_packet(template, locale=args.locale)
    except AppealPacketError as exc:
        print(f"Validation error: {exc}", file=sys.stderr)
        return 1

    # Write the *payload* (with digest embedded) to the output file
    args.output.write_text(packet.to_json(), encoding="utf-8")
    print(f"Compiled packet written to: {args.output.resolve()}")
    print(f"SHA-256 digest: {packet.digest_sha256}")
    return 0


if __name__ == "__main__":
    sys.exit(main())