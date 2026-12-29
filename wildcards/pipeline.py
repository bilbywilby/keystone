from __future__ import annotations

from pathlib import Path

from .common import atomic_write_bytes, canonical_json, write_manifest
from .wc10_replay_harness import run_golden_replay


def export_replay_bundle(out_dir: Path, salt: bytes = b"0123456789abcdef") -> Path:
    report = run_golden_replay(salt=salt)
    rel = "replay_report.json"
    atomic_write_bytes(out_dir / rel, canonical_json(report))
    return write_manifest(out_dir, [rel])
