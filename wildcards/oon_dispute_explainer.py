"""#N5: Plain-language, cents-exact OON dispute explainer."""
from __future__ import annotations
from typing import Any, Dict
from .calm_mode import status_label
from .wc06_oon_sb1071 import simulate_oon_exposure


def explain_oon(billed_cents:int, qpa_cents:int, plan_paid_cents:int, sb1071_cap_cents:int|None=None, has_act252_disclosure:bool=False) -> Dict[str, Any]:
    sim = simulate_oon_exposure(billed_cents,qpa_cents,plan_paid_cents,sb1071_cap_cents=sb1071_cap_cents,has_act252_disclosure=has_act252_disclosure)
    delta = int(sim['disputable_delta_cents'])
    status = 'time_barred' if False else ('on_track' if delta==0 else 'due_soon')
    label = status_label('on_track' if delta==0 else 'urgent')
    plain = f"Billed ${billed_cents/100:.2f}, QPA ${qpa_cents/100:.2f}, plan paid ${plan_paid_cents/100:.2f}. Estimated disputable delta is ${delta/100:.2f} (cents-exact: {delta})."
    return {'schema_version':'1.0','status':label,'money':{'billed_cents':billed_cents,'qpa_cents':qpa_cents,'plan_paid_cents':plan_paid_cents,'sb1071_cap_cents':sb1071_cap_cents},'result':sim,'plain_summary':plain}
