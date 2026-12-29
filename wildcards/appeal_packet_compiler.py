"""#8 Bilingual appeal/IDR packet compiler (deterministic, stdlib-only)."""
from __future__ import annotations
import hashlib, json
from typing import Any, Dict, List


def compile_appeal_packet(*, case_id_hash: str, lang: str, facts: List[str], citations: List[Dict[str,str]], exhibits: List[Dict[str,str]], form_id: str = "KH-IDX") -> Dict[str, Any]:
    if lang not in ('en','es'):
        raise ValueError('unsupported lang')
    cites = list(citations or [])
    exs = list(exhibits or [])
    for i,c in enumerate(cites):
        if not isinstance(c, dict):
            raise TypeError(f"citation {i} must be object")
    for i,e in enumerate(exs):
        if not isinstance(e, dict):
            raise TypeError(f"exhibit {i} must be object")
    missing = [e.get('id','?') for e in exs if not e.get('sha256')]
    blocked = len(missing) > 0
    payload = {
        'schema_version':'1.0',
        'case_id_hash': case_id_hash,
        'lang': lang,
        'form_id': form_id,
        'facts': list(facts or []),
        'citations': cites,
        'exhibits': exs,
        'missing_exhibit_digests': missing,
        'ok': not blocked,
    }
    payload['packet_sha256'] = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',',':'), ensure_ascii=False).encode()).hexdigest()
    return payload
