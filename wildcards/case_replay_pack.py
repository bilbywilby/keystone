"""#W10: One-command case replay pack (vectors + outputs + manifest)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from .common import atomic_write_bytes, canonical_json, write_manifest
from .golden_drift_sentinel import evaluate_vectors
from .wc10_replay_harness import run_golden_replay


def build_case_replay_pack(out_dir: Path, vectors: List[Dict[str, Any]] | None = None, salt: bytes = b"0123456789abcdef") -> Dict[str, Any]:
    out_dir = Path(out_dir)
    out_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    replay = run_golden_replay(salt=salt)
    vector_report = evaluate_vectors(vectors or [])
    summary = {
        "schema_version": "1.0",
        "replay_ok": all(replay.values()),
        "replay": replay,
        "vectors_ok": bool(vector_report.get("ok")),
        "vector_summary": {k: vector_report.get(k) for k in ("total", "passed", "failed", "ok")},
    }
    files = []
    for name, payload in [("replay_report.json", replay), ("vector_report.json", vector_report), ("summary.json", summary)]:
        atomic_write_bytes(out_dir / name, canonical_json(payload))
        files.append(name)
    manifest = write_manifest(out_dir, files)
    summary["manifest"] = str(manifest)
    summary["files"] = files
    atomic_write_bytes(out_dir / "summary.json", canonical_json(summary))
    # rewrite manifest to include updated summary.json hash
    manifest = write_manifest(out_dir, files)
    summary["manifest"] = str(manifest)
    atomic_write_bytes(out_dir / "summary.json", canonical_json(summary))
    manifest = write_manifest(out_dir, files)
    summary["manifest"] = str(manifest)
    return summary
