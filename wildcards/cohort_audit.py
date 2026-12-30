"""Multi-bill/provider cohort audit (stdlib-only)."""
from __future__ import annotations

import csv
import io
from collections import defaultdict
from typing import Any, Dict, List


def audit_cohort(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    groups: Dict[tuple, List[int]] = defaultdict(list)
    for rec in records or []:
        if not isinstance(rec, dict):
            continue
        provider = str(rec.get("provider") or rec.get("facility") or rec.get("npi") or "UNKNOWN")
        code = str(rec.get("code") or rec.get("cpt") or rec.get("hcpcs") or "UNKNOWN").upper()
        amt = rec.get("billed_cents", rec.get("amount_cents", 0))
        try:
            amt_i = int(amt)
        except Exception:
            continue
        groups[(provider, code)].append(amt_i)
    rows = []
    for (provider, code), vals in sorted(groups.items()):
        avg = round(sum(vals) / len(vals))
        mn, mx = min(vals), max(vals)
        spread_pct = round(((mx - mn) / mn) * 100, 2) if mn > 0 else 0.0
        rows.append({"provider": provider, "code": code, "count": len(vals), "min_cents": mn, "avg_cents": avg, "max_cents": mx, "spread_pct": spread_pct})
    flagged = [r for r in rows if r["count"] >= 2 and r["spread_pct"] > 10]
    return {"engine": "cohort_audit", "group_count": len(rows), "flagged_count": len(flagged), "rows": rows,
            "summary": f"Audited {len(rows)} provider/code group(s); {len(flagged)} flagged for >10% spread.",
            "next_steps": ["Request written justification for flagged high-spread provider/code groups."] if flagged else ["No high-spread cohort flags detected."],
            "disclaimer": "Informational only. Verify same service scope/modifiers before comparing."}


def cohort_to_csv(report: Dict[str, Any]) -> str:
    buf = io.StringIO()
    fieldnames = ["provider", "code", "count", "min_cents", "avg_cents", "max_cents", "spread_pct"]
    w = csv.DictWriter(buf, fieldnames=fieldnames)
    w.writeheader()
    for row in report.get("rows") or []:
        w.writerow({k: row.get(k, "") for k in fieldnames})
    return buf.getvalue()
