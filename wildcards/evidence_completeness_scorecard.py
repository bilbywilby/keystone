"""#N4: Evidence completeness scorecard (urgency x missing proof x integrity)."""
from __future__ import annotations
from typing import Any, Dict, List
from .deadline_evidence_binder import bind_deadlines
from .evidence_integrity import verify_chain


def build_scorecard(claim_id_hash: str, as_of: str, anchors: Dict[str,str], evidence_present: List[str], artifacts: List[Dict[str,Any]]|None=None, urgent_days: int=30) -> Dict[str, Any]:
    bind = bind_deadlines(claim_id_hash, as_of, anchors, evidence_present=evidence_present, urgent_days=urgent_days)
    integrity = verify_chain(artifacts or [])
    items=[]; total=0
    for b in bind.get('bindings',[]):
        urgency = 3 if b.get('status')=='overdue' else 2 if b.get('status')=='due_soon' else 1
        missing = len(b.get('missing_evidence') or [])
        integ_penalty = 0 if integrity.get('ok', True) else 1
        score = urgency*max(missing,0) + integ_penalty
        total += score
        items.append({'task_id':b.get('task_id'),'label':b.get('label'),'urgency':urgency,'missing_count':missing,'integrity_penalty':integ_penalty,'score':score,'next':'collect: '+', '.join(b.get('missing_evidence') or []) if missing else 'ready'})
    items.sort(key=lambda x:(-x['score'], x['label']))
    return {'schema_version':'1.0','claim_id_hash':claim_id_hash,'overall_status':bind.get('overall_status'),'integrity_ok':integrity.get('ok',True),'total_score':total,'items':items}
