"""#N6: PA tolling/anchor scenario simulator (side-by-side)."""
from __future__ import annotations
from datetime import date
from typing import Any, Dict, List
from .wc03_statutory_clock import evaluate_clocks


def simulate_scenarios(service_date: str, as_of: str, scenarios: List[Dict[str, Any]]) -> Dict[str, Any]:
    sd = date.fromisoformat(service_date); ao = date.fromisoformat(as_of)
    out=[]
    for sc in scenarios or []:
        ev = evaluate_clocks(sd, ao, toll_days=int(sc.get('toll_days',0)), appeal_window_days=int(sc.get('appeal_window_days',180)), pa_sol_years=int(sc.get('pa_sol_years',4)))
        out.append({'name':str(sc.get('name') or 'scenario'),'inputs':sc, 'result':ev})
    return {'schema_version':'1.0','service_date':sd.isoformat(),'as_of':ao.isoformat(),'scenarios':out}
