"""Fail-closed export gate for appeal packets (stdlib-only)."""
from __future__ import annotations

from typing import Any, Dict, List

from . import appeal_packet_compiler, disclosure_preflight


def gate_packet_export(*, case_id_hash: str, lang: str, facts: List[str], citations: List[Dict[str, str]], exhibits: List[Dict[str, str]], text: str = "", cohort_size: int | None = None, min_k: int = 5, strict_k: int = 11, form_id: str = "KH-IDX") -> Dict[str, Any]:
    packet = appeal_packet_compiler.compile_appeal_packet(case_id_hash=case_id_hash, lang=lang, facts=facts, citations=citations, exhibits=exhibits, form_id=form_id)
    disclosure = disclosure_preflight.preflight_disclosure(text or "\n".join(facts or []), cohort_size=cohort_size, min_k=min_k, strict_k=strict_k)
    issues = []
    if not packet.get("ok"):
        issues.append({"code": "PACKET_INVALID", "detail": {"missing_exhibit_digests": packet.get("missing_exhibit_digests", [])}})
    if not disclosure.get("ok"):
        issues.append({"code": "DISCLOSURE_BLOCKED", "detail": disclosure.get("issues", [])})
    return {
        "ok": len(issues) == 0,
        "packet": packet,
        "disclosure": disclosure,
        "issues": issues,
    }
