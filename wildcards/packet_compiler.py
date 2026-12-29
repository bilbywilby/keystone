"""Reproducible appeal/IDR packet compiler (stdlib-only).

Builds deterministic Markdown + JSON index with MANIFEST.sha256.
No timestamps unless explicitly provided.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from .atomic_io import atomic_write_text
from .bundle_attest import build_manifest

__all__ = ["compile_packet"]


def _canon(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compile_packet(
    out_dir: Path,
    *,
    case_id: str,
    summary: Dict[str, Any],
    findings: List[Dict[str, Any]],
    exhibits: List[Dict[str, Any]],
    citations: List[Dict[str, str]],
    generated_at: Optional[str] = None,
) -> Dict[str, Any]:
    """Write deterministic packet files and MANIFEST.sha256. Returns manifest."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    index = {
        "schema_version": "1.0",
        "case_id": case_id,
        "generated_at": generated_at,
        "summary": summary,
        "findings": findings,
        "exhibits": exhibits,
        "citations": citations,
    }
    atomic_write_text(out / "packet_index.json", _canon(index) + "\n", mode=0o600)

    lines = [f"# Appeal/IDR Packet {case_id}", "", "## Summary"]
    for k in sorted(summary.keys()):
        lines.append(f"- {k}: {summary[k]}")
    lines += ["", "## Findings"]
    for f in findings:
        lines.append(f"- [{f.get('severity','info')}] {f.get('rule_code','')}: {f.get('title','')}")
        if f.get("citation"):
            lines.append(f"  - citation: {f['citation']}")
    lines += ["", "## Exhibits"]
    for e in exhibits:
        lines.append(f"- {e.get('exhibit_id','')}: {e.get('filename','')} ({e.get('sha256','')})")
    lines += ["", "## Citations"]
    for c in citations:
        lines.append(f"- {c.get('id','')}: {c.get('citation','')} (effective: {c.get('effective_date','UNVERIFIED')})")
    lines.append("")
    atomic_write_text(out / "packet.md", "\n".join(lines), mode=0o600)

    manifest = build_manifest(out)
    manifest_text = "".join(f"{digest}  {name}\n" for name, digest in sorted(manifest.items()))
    atomic_write_text(out / "MANIFEST.sha256", manifest_text, mode=0o600)
    return manifest
