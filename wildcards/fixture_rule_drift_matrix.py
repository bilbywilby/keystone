"""#N1: Fixture-to-rule drift matrix (expected vs actual by action/field)."""
from __future__ import annotations

import hashlib, json
from typing import Any, Dict, List


def _hash(v: Any) -> str:
    return hashlib.sha256(json.dumps(v, sort_keys=True, separators=(',',':'), ensure_ascii=False).encode()).hexdigest()


def build_drift_matrix(vectors: List[Dict[str, Any]]) -> Dict[str, Any]:
    from .wc_api import dispatch
    rows = []
    for i, vec in enumerate(vectors or []):
        action = str((vec or {}).get('action') or '')
        payload = (vec or {}).get('payload') or {}
        expect = (vec or {}).get('expect') or {}
        actual = dispatch(action, payload).get('result')
        for k in sorted(expect.keys()):
            av = actual.get(k) if isinstance(actual, dict) else None
            ev = expect[k]
            rows.append({'index': i, 'action': action, 'field': k, 'ok': av == ev, 'expected': ev, 'actual': av, 'expected_hash': _hash(ev), 'actual_hash': _hash(av)})
    return {'schema_version':'1.0','ok': all(r['ok'] for r in rows), 'rows': rows, 'total': len(rows), 'failed': sum(1 for r in rows if not r['ok'])}
