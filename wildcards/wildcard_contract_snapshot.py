"""#N10: Deterministic wildcard contract snapshot for CI drift detection."""
from __future__ import annotations
import hashlib, json
from pathlib import Path
from typing import Any, Dict, List
from .wc10_replay_harness import run_golden_replay


def _sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode('utf-8')).hexdigest()


def build_contract_snapshot(repo_root: Path, actions: List[str], fixture_paths: List[str]) -> Dict[str, Any]:
    root = Path(repo_root)
    fixtures = []
    for rel in sorted(set(fixture_paths)):
        p = root / rel
        data = p.read_bytes()
        fixtures.append({'path': rel, 'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)})
    replay = run_golden_replay()
    snap = {
        'schema_version':'1.0',
        'actions': sorted(set(actions)),
        'fixtures': fixtures,
        'replay_ok': all(replay.values()),
        'replay': replay,
    }
    snap['snapshot_sha256'] = _sha256_text(json.dumps(snap, sort_keys=True, separators=(',',':')))
    return snap
