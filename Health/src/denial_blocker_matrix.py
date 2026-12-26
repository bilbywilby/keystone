"""Denial-code + UNVERIFIED_CONTRACT_TERM blocker co-occurrence matrix (stdlib-only).

Purpose:
  Deterministic local report showing which denial codes co-occur with open contract blockers.
  No telemetry/network. Aggregated counts enforce k-anonymity suppression.

Use case:
  Distinguish documentation/contract-unknown blockers from pure denial-code issues.
"""

from __future__ import annotations

from typing import Any

try:
    from unknowns_ledger import validate_blocker
except Exception:  # pragma: no cover
    from .unknowns_ledger import validate_blocker  # type: ignore


def _validate_denial(denial: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(denial, dict):
        raise ValueError("denial must be object")
    code = denial.get("denial_code")
    if not isinstance(code, str) or not code.strip():
        raise ValueError("denial_code required")
    claim_token = denial.get("claim_token")
    if claim_token is not None and (not isinstance(claim_token, str) or not claim_token.startswith("tok_")):
        raise ValueError("invalid claim_token")
    return {"denial_code": code.strip().upper(), "claim_token": claim_token}


def build_denial_blocker_matrix(*, denials: list[dict[str, Any]], blockers: list[dict[str, Any]], k: int = 5) -> dict[str, Any]:
    """Build deterministic co-occurrence matrix.

    Suppression rule: any aggregated count < k is reported as "<k" (and numeric count omitted)
    when aggregate_mode is True. Raw per-claim mapping is local-only input/output structure; callers
    should not publish raw mappings.
    """
    if not isinstance(k, int) or k < 2:
        raise ValueError("k must be int >= 2")
    clean_denials = [_validate_denial(d) for d in denials]
    clean_blockers = []
    for b in blockers:
        errs = validate_blocker(b)
        if errs:
            raise ValueError("invalid blocker: " + ",".join(errs))
        clean_blockers.append(b)

    by_claim_denials: dict[str, set[str]] = {}
    for d in clean_denials:
        ct = d.get("claim_token")
        if isinstance(ct, str):
            by_claim_denials.setdefault(ct, set()).add(d["denial_code"])

    cells: dict[tuple[str, str, str], int] = {}
    blocker_claims: set[str] = set()
    for b in clean_blockers:
        ct = b["claim_token"]
        blocker_claims.add(ct)
        codes = by_claim_denials.get(ct, {"(NO_DENIAL_CODE)"})
        for code in codes:
            key = (code, b["artifact_type"], b["term_domain"])
            cells[key] = cells.get(key, 0) + 1

    rows = []
    for (code, artifact, term), count in sorted(cells.items()):
        suppressed = count < k
        rows.append({
            "denial_code": code,
            "artifact_type": artifact,
            "term_domain": term,
            "count": count if not suppressed else None,
            "count_display": str(count) if not suppressed else f"<{k}",
            "suppressed": suppressed,
            "k": k,
        })

    return {
        "status": "OK",
        "k": k,
        "claim_count_with_denials": len(by_claim_denials),
        "claim_count_with_blockers": len(blocker_claims),
        "row_count": len(rows),
        "rows": rows,
        "privacy_note": "Aggregated counts < k are suppressed. Do not publish raw per-claim mappings.",
    }
