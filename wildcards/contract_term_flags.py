"""Shared additive UNVERIFIED_CONTRACT_TERM flag builder (stdlib only)."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

CODE_UNVERIFIED = "UNVERIFIED_CONTRACT_TERM"


def make_term_flag(
    field: str,
    reason: str,
    *,
    citation: str = "",
    severity: str = "warn",
    reason_key: str = "",
) -> dict[str, str]:
    flag: dict[str, str] = {
        "code": CODE_UNVERIFIED,
        "field": field,
        "reason": reason,
        "severity": severity,
    }
    if citation:
        flag["citation"] = citation
    if reason_key:
        flag["reason_key"] = reason_key
    return flag


def _is_missing(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip() == ""
    if isinstance(value, (list, tuple, set, dict)):
        return len(value) == 0
    return False


def attach_contract_term_flags(result: dict[str, Any], flags: Sequence[dict[str, str]]) -> dict[str, Any]:
    """Attach contract_term_flags additively without altering existing keys."""
    if not isinstance(result, dict):
        return result
    existing = result.get("contract_term_flags")
    merged: list[dict[str, str]] = list(existing) if isinstance(existing, list) else []
    merged.extend(flags)
    result["contract_term_flags"] = merged
    return result


def collect_bridge_contract_term_flags(action: str, payload: Mapping[str, Any]) -> list[dict[str, str]]:
    """Return additive UNVERIFIED_CONTRACT_TERM flags for known bridge actions."""
    p = payload or {}
    flags: list[dict[str, str]] = []
    if action == "dispute_packet_build":
        req = (p.get("request") or p) if isinstance(p.get("request") or p, dict) else {}
        citations = p.get("citations")
        evidence_ids = req.get("evidence_ids") if isinstance(req, dict) else None
        if _is_missing(citations):
            flags.append(make_term_flag("citations", "Missing statutory or contract citations for dispute packet.", citation="45 C.F.R. Part 149 / PA Act 146", reason_key="wc.missing_citations"))
        if _is_missing(evidence_ids):
            flags.append(make_term_flag("evidence_ids", "Missing linked evidence IDs; EOC/SBC/VoB support may be unverified.", citation="EOC/SBC verification record", reason_key="wc.missing_evidence_ids"))
    elif action == "packet_preflight":
        req = p.get("packet_request") if isinstance(p.get("packet_request"), dict) else {}
        if _is_missing(req.get("evidence_ids")):
            flags.append(make_term_flag("packet_request.evidence_ids", "Missing evidence IDs for preflight packet.", citation="EOC/SBC verification record", reason_key="wc.missing_evidence_ids"))
        # EOC/SBC/VoB terms are not represented in this payload; flag when no contract anchors provided.
        if _is_missing(p.get("clock")) and _is_missing(p.get("oon")):
            flags.append(make_term_flag("clock|oon", "Missing contract/coverage timing or OON term inputs; verification may be incomplete.", citation="EOC/SBC / VoB", reason_key="wc.missing_contract_terms"))
    elif action == "bridge_deadline_copilot":
        anchors = p.get("anchors") if isinstance(p.get("anchors"), dict) else {}
        if _is_missing(anchors):
            flags.append(make_term_flag("anchors", "Missing deadline anchors (service/notice/appeal dates).", citation="42 Pa.C.S. § 5525(a) / 45 C.F.R. § 149.510", reason_key="wc.missing_deadline_anchors"))
        if _is_missing(p.get("as_of")):
            flags.append(make_term_flag("as_of", "Missing as_of date; deadline status may be unverified.", citation="42 Pa.C.S. § 5525(a)", reason_key="wc.missing_as_of"))
    elif action == "bridge_sol_clock":
        claim = p.get("claim") if isinstance(p.get("claim"), dict) else {}
        has_anchor = any(not _is_missing(claim.get(k)) for k in ("service_date", "accrual_date", "notice_date", "last_payment_date"))
        if not has_anchor:
            flags.append(make_term_flag("claim.service_date|accrual_date|notice_date|last_payment_date", "Missing SOL anchor date; limitation clock is unverified.", citation="42 Pa.C.S. § 5525(a)", reason_key="wc.missing_sol_anchor"))
    elif action == "bridge_timeline":
        claim = p.get("claim") if isinstance(p.get("claim"), dict) else {}
        if _is_missing(claim.get("service_date")):
            flags.append(make_term_flag("claim.service_date", "Missing service date anchor for timeline.", citation="42 Pa.C.S. § 5525(a) / EOC/SBC contract term", reason_key="wc.missing_service_date"))
        if _is_missing(p.get("deadlines")):
            flags.append(make_term_flag("deadlines", "Missing deadline terms; timeline may omit contract/EOC dates.", citation="EOC/SBC verification record", reason_key="wc.missing_deadline_terms"))
    return flags


def apply_bridge_contract_term_flags(action: str, payload: Mapping[str, Any], result: dict[str, Any]) -> dict[str, Any]:
    flags = collect_bridge_contract_term_flags(action, payload)
    if not flags and not (isinstance(result, dict) and isinstance(result.get("contract_term_flags"), list)):
        # No-op when no flags and no existing key.
        return result
    return attach_contract_term_flags(result, flags)
