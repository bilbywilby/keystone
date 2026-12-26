"""Deterministic metadata correlation datasets for scrubbed audit records (stdlib-only).

Purpose:
  Compute co-occurrence and simple association metrics over categorical metadata
  (denial_code, artifact_type, term_domain, rating_area, blocking_severity).
  No PHI, no network, no telemetry. Outputs are local analysis datasets.

Safety:
  - Fail-closed validation for blocker records.
  - k-anonymity suppression for aggregated counts (<k => suppressed).
  - Reports associations only; does NOT claim causation.
"""

from __future__ import annotations

from typing import Any

try:
    from unknowns_ledger import validate_blocker
except Exception:  # pragma: no cover
    from .unknowns_ledger import validate_blocker  # type: ignore


def _norm_denial(d: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(d, dict):
        raise ValueError("denial must be object")
    code = d.get("denial_code")
    if not isinstance(code, str) or not code.strip():
        raise ValueError("denial_code required")
    ct = d.get("claim_token")
    if ct is not None and (not isinstance(ct, str) or not ct.startswith("tok_")):
        raise ValueError("invalid claim_token")
    return {"denial_code": code.strip().upper(), "claim_token": ct}


def _rate(n: int, d: int) -> float:
    return 0.0 if d == 0 else round(n / d, 6)


def build_correlation_datasets(*, denials: list[dict[str, Any]], blockers: list[dict[str, Any]], k: int = 5) -> dict[str, Any]:
    if not isinstance(k, int) or k < 2:
        raise ValueError("k must be int >= 2")
    denials_n = [_norm_denial(d) for d in denials]
    blockers_n = []
    for b in blockers:
        errs = validate_blocker(b)
        if errs:
            raise ValueError("invalid blocker: " + ",".join(errs))
        blockers_n.append(b)

    # index denials by claim
    denials_by_claim: dict[str, set[str]] = {}
    for d in denials_n:
        ct = d.get("claim_token")
        if isinstance(ct, str):
            denials_by_claim.setdefault(ct, set()).add(d["denial_code"])
    all_claims = set(denials_by_claim.keys()) | {b["claim_token"] for b in blockers_n}
    total_claims = len(all_claims)

    # blocker features by claim
    by_claim: dict[str, dict[str, set[str]]] = {}
    for b in blockers_n:
        ct = b["claim_token"]
        rec = by_claim.setdefault(ct, {"artifact_type": set(), "term_domain": set(), "rating_area": set(), "blocking_severity": set()})
        for f in ("artifact_type", "term_domain", "rating_area", "blocking_severity"):
            rec[f].add(str(b[f]))

    dimensions = [
        ("denial_code", "artifact_type"),
        ("denial_code", "term_domain"),
        ("denial_code", "rating_area"),
        ("artifact_type", "term_domain"),
        ("term_domain", "blocking_severity"),
    ]

    datasets = []
    for left, right in dimensions:
        # count pair co-occurrence at claim level
        pair_counts: dict[tuple[str,str], int] = {}
        left_counts: dict[str,int] = {}
        right_counts: dict[str,int] = {}
        for ct in all_claims:
            left_vals = denials_by_claim.get(ct, {"(NO_DENIAL_CODE)"}) if left == "denial_code" else by_claim.get(ct, {}).get(left, {"(NONE)"})
            right_vals = denials_by_claim.get(ct, {"(NO_DENIAL_CODE)"}) if right == "denial_code" else by_claim.get(ct, {}).get(right, {"(NONE)"})
            for lv in left_vals:
                left_counts[lv] = left_counts.get(lv, 0) + 1
            for rv in right_vals:
                right_counts[rv] = right_counts.get(rv, 0) + 1
            for lv in left_vals:
                for rv in right_vals:
                    pair_counts[(lv, rv)] = pair_counts.get((lv, rv), 0) + 1

        rows = []
        for (lv, rv), n in sorted(pair_counts.items()):
            suppressed = n < k
            n_left = left_counts.get(lv, 0)
            n_right = right_counts.get(rv, 0)
            # simple local association metrics (not causal)
            jaccard = _rate(n, (n_left + n_right - n)) if not suppressed else None
            lift = round((n * total_claims) / (n_left * n_right), 6) if (not suppressed and n_left and n_right and total_claims) else None
            rows.append({
                "left_field": left, "left_value": lv,
                "right_field": right, "right_value": rv,
                "cooccurrence_count": n if not suppressed else None,
                "count_display": str(n) if not suppressed else f"<{k}",
                "suppressed": suppressed,
                "left_claim_count": n_left if n_left >= k else None,
                "right_claim_count": n_right if n_right >= k else None,
                "jaccard": jaccard,
                "lift": lift,
            })
        datasets.append({
            "name": f"{left}__x__{right}",
            "left_field": left,
            "right_field": right,
            "row_count": len(rows),
            "rows": rows,
        })

    return {
        "status": "OK",
        "k": k,
        "total_claims": total_claims,
        "claim_count_with_denials": len(denials_by_claim),
        "claim_count_with_blockers": len(by_claim),
        "datasets": datasets,
        "notes": [
            "Associations only; not causal.",
            "Counts < k suppressed to reduce re-identification risk.",
            "Use only with scrubbed tokens (tok_*) and no PHI.",
        ],
    }
