"""#N2: Configurable preflight severity policy (block/warn)."""
from __future__ import annotations
from typing import Any, Dict, List
from .packet_preflight import preflight_packet

DEFAULT_POLICY = {
    'pa_sol_expired':'block','gatekeeper_block':'block','invalid_packet_request':'block','allowed_exceeds_billed':'block',
    'invalid_clock_input':'warn','invalid_oon_input':'warn','duplicate_cpt_billed_mismatch':'warn','unverified_vob_term':'warn'
}


def evaluate_preflight_policy(payload: Dict[str, Any], policy: Dict[str, str] | None = None) -> Dict[str, Any]:
    pol = dict(DEFAULT_POLICY)
    pol.update(policy or {})
    base = preflight_packet(payload or {})
    issues: List[Dict[str, Any]] = []
    blocked = False
    for issue in base.get('issues', []):
        code = str(issue.get('code'))
        disposition = pol.get(code, 'warn')
        item = dict(issue); item['disposition'] = disposition
        issues.append(item)
        if disposition == 'block':
            blocked = True
    return {'schema_version':'1.0','ok': not blocked, 'blocked': blocked, 'issues': issues, 'policy': pol, 'next_actions':[i['code'] for i in issues]}
