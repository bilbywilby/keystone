"""#N9: Merge claim timeline events with evidence hash checkpoints."""
from __future__ import annotations
from typing import Any, Dict, List
from .timeline_rail import build_timeline
from .wc08_vault_sync import build_hash_chain


def merge_timeline(claim: Dict[str,Any], evidence_entries: List[Dict[str,Any]]|None=None) -> Dict[str, Any]:
    tl = build_timeline(claim)
    entries = evidence_entries or []
    chain = build_hash_chain(entries)
    merged = []
    for e in tl.get('events', []):
        merged.append({'kind':'claim_event','date':e.get('date'),'label':e.get('type'),'source':e.get('source')})
    for i, c in enumerate(chain):
        merged.append({'kind':'evidence_checkpoint','seq':c.get('seq'),'prev':c.get('prev'),'hash':c.get('hash'),'label':(entries[i].get('label') if i < len(entries) else 'checkpoint')})
    return {'schema_version':'1.0','timeline':tl,'evidence_chain':chain,'merged':merged}
