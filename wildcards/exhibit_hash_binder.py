"""Deterministic exhibit hash binder (stdlib-only)."""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List


def _sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def bind_exhibits(*, exhibits: List[Dict[str, Any]]) -> Dict[str, Any]:
    rows = []
    for idx, ex in enumerate(exhibits or []):
        if not isinstance(ex, dict):
            raise ValueError(f"exhibits[{idx}] must be an object")
        name = str(ex.get("name") or ex.get("filename") or f"exhibit_{idx+1}")
        content = ex.get("content")
        if isinstance(content, (dict, list)):
            raw = json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        elif isinstance(content, str):
            raw = content.encode("utf-8")
        elif isinstance(content, bytes):
            raw = content
        else:
            raw = b""
        rows.append({"name": name, "sha256": _sha256_bytes(raw), "bytes": len(raw), "role": str(ex.get("role") or "evidence")})
    rows.sort(key=lambda r: (r["name"], r["sha256"]))
    manifest = "\n".join(f"{r['sha256']}  {r['name']}" for r in rows) + ("\n" if rows else "")
    return {"engine": "exhibit_hash_binder", "exhibit_count": len(rows), "exhibits": rows, "manifest_sha256_text": manifest, "binder_sha256": _sha256_bytes(manifest.encode("utf-8")), "next_steps": ["Include the manifest with the dispute packet and keep original source files unchanged."], "disclaimer": "Informational only. Preserve original records."}
