"""Deterministic proof/attestation bundle (stdlib-only)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict

from . import wildcard_contract_snapshot, release_bundle_gate


def build_proof_bundle(*, repo_root: str = ".", manifest_path: str = "MANIFEST.sha256", include_snapshot: bool = True) -> Dict[str, Any]:
    root = Path(repo_root)
    manifest = release_bundle_gate.verify_manifest_entries(root, root / manifest_path)
    out: Dict[str, Any] = {
        "schema_version": "1.0",
        "ok": bool(manifest.get("ok")),
        "manifest_path": manifest_path,
        "manifest": manifest,
    }
    if include_snapshot:
        snap = wildcard_contract_snapshot.run_contract_snapshot(repo_root=str(root))
        # keep only stable fields
        out["contract_snapshot"] = {
            "schema_version": snap.get("schema_version"),
            "snapshot_sha256": snap.get("snapshot_sha256"),
            "action_count": snap.get("action_count"),
            "replay_ok": snap.get("replay_ok"),
        }
        out["ok"] = bool(out["ok"] and snap.get("replay_ok"))
    payload = {k: v for k, v in out.items() if k != "proof_sha256"}
    out["proof_sha256"] = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",",":"), ensure_ascii=False).encode()).hexdigest()
    return out
