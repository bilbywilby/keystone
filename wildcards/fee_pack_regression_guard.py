"""#N7: Fee-pack regression guard with replay-style impact summary."""
from __future__ import annotations
from typing import Any, Dict, List
from .fee_pack_impact import compute_fee_pack_impact


def run_fee_pack_guard(cases: List[Dict[str, Any]], previous: List[Dict[str,Any]], current: List[Dict[str,Any]]) -> Dict[str, Any]:
    results=[]
    total=0; affected=0
    for case in cases or []:
        r = compute_fee_pack_impact(list(case.get('lines') or []), previous, current)
        delta = int(r.get('total_delta_cents',0))
        total += delta
        if delta!=0: affected += 1
        results.append({'case_id': case.get('case_id'), 'total_delta_cents': delta, 'line_impacts': r.get('line_impacts', [])})
    return {'schema_version':'1.0','ok':True,'case_count':len(results),'affected_cases':affected,'total_delta_cents':total,'results':results}
