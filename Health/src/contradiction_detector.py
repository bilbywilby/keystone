"""Fail-closed contradiction checks for case artifacts (stdlib-only).

Purpose:
  Detect obvious contradictions before export (cents mismatch, blocked unknowns with final packet).
No PHI. No guessing.
"""
from __future__ import annotations
from typing import Any

try:
    from unknowns_ledger import validate_blocker
except Exception:  # pragma: no cover
    from .unknowns_ledger import validate_blocker  # type: ignore


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def detect_contradictions(*, claim_summary: dict[str, Any] | None = None, blockers: list[dict[str, Any]] | None = None, packet: dict[str, Any] | None = None) -> dict[str, Any]:
    findings = []
    blockers = blockers or []
    for b in blockers:
        errs = validate_blocker(b)
        if errs:
            findings.append({"code":"INVALID_BLOCKER","detail":",".join(errs)})
    unresolved_hard = [b for b in blockers if not any(e.startswith('invalid') for e in validate_blocker(b)) and b.get('blocking_severity')=='HARD_BLOCK' and b.get('resolution_status') not in {"VERIFIED_BY_VOB","DOCUMENT_INGESTED","WAIVED_WITH_NOTE"}]

    if claim_summary is not None:
        if not isinstance(claim_summary, dict):
            findings.append({"code":"INVALID_CLAIM_SUMMARY","detail":"claim_summary must be object"})
        else:
            required = ["billed_cents","allowed_cents","paid_cents","patient_resp_cents"]
            vals = {}
            for k in required:
                v = claim_summary.get(k)
                if not _is_int(v) or v < 0:
                    findings.append({"code":"INVALID_CENTS_FIELD","field":k})
                else:
                    vals[k] = v
            if len(vals) == 4:
                # basic sanity: paid + patient_resp should not exceed billed by absurd mismatch? not always strict; but allowed can differ
                if vals["paid_cents"] + vals["patient_resp_cents"] > vals["billed_cents"] + vals["allowed_cents"]:
                    findings.append({"code":"CENTS_RECONCILIATION_WARNING","detail":"paid+patient_resp exceeds billed+allowed"})
                if vals["allowed_cents"] > vals["billed_cents"]:
                    findings.append({"code":"CENTS_RECONCILIATION_WARNING","detail":"allowed exceeds billed"})

    if packet is not None:
        if not isinstance(packet, dict):
            findings.append({"code":"INVALID_PACKET","detail":"packet must be object"})
        else:
            totals = packet.get("totals_cents")
            if isinstance(totals, dict):
                for k in ("billed","disputed"):
                    v = totals.get(k)
                    if not _is_int(v) or v < 0:
                        findings.append({"code":"INVALID_PACKET_TOTAL","field":k})
            if unresolved_hard:
                findings.append({"code":"EXPORT_BLOCKED_UNRESOLVED_HARD_BLOCK","count":len(unresolved_hard),"blocker_ids":[b["blocker_id"] for b in unresolved_hard]})
            if claim_summary and isinstance(totals, dict) and _is_int(totals.get("billed")) and _is_int(claim_summary.get("billed_cents")):
                if totals["billed"] != claim_summary["billed_cents"]:
                    findings.append({"code":"BILLED_CENTS_MISMATCH","packet_billed_cents":totals["billed"],"claim_billed_cents":claim_summary["billed_cents"]})

    status = "BLOCKED" if any(f["code"] in {"INVALID_BLOCKER","INVALID_CLAIM_SUMMARY","INVALID_CENTS_FIELD","INVALID_PACKET","INVALID_PACKET_TOTAL","BILLED_CENTS_MISMATCH","EXPORT_BLOCKED_UNRESOLVED_HARD_BLOCK"} for f in findings) else ("WARN" if findings else "OK")
    return {"status": status, "finding_count": len(findings), "findings": findings}
