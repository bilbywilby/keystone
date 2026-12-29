"""#3 Reversible statute-tolling & discovery scenario matrix (stdlib-only)."""
from __future__ import annotations
from datetime import date
from typing import Any, Dict, List


def _d(v: str) -> date: return date.fromisoformat(str(v))


def build_tolling_matrix(anchor_date: str, as_of: str, scenarios: List[Dict[str, Any]]) -> Dict[str, Any]:
    anchor=_d(anchor_date); cur=_d(as_of)
    out=[]
    for sc in scenarios or []:
        window=int(sc.get("window_days",0))
        toll=int(sc.get("toll_days",0))
        due=date.fromordinal(anchor.toordinal()+window+toll)
        remaining=due.toordinal()-cur.toordinal()
        out.append({
            "name": str(sc.get("name") or "scenario"),
            "window_days": window,
            "toll_days": toll,
            "due_date": due.isoformat(),
            "days_remaining": remaining,
            "expired": remaining < 0,
            "status": "expired" if remaining < 0 else ("due_today" if remaining == 0 else "open"),
        })
    out.sort(key=lambda x:(x["due_date"], x["name"]))
    return {"anchor_date":anchor.isoformat(),"as_of":cur.isoformat(),"scenarios":out}
