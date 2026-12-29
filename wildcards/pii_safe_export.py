"""#W3: PII-safe case export bundle with fail-closed proof report."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from .common import atomic_write_bytes, canonical_json, write_manifest
from .evidence_integrity import artifact_status
from .pii_redaction_studio import build_redaction_report


def build_safe_export(case_id_hash: str, record: Dict[str, Any], salt: bytes, out_dir: Path) -> Dict[str, Any]:
    """Redact record, write export files, and return proof/manifest."""
    out_dir = Path(out_dir)
    out_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    red = build_redaction_report(record, salt)
    # fail closed if anything was found but not scrubbed
    report_items = red.get("report") or []
    scrubbed = int(red.get("fields_scrubbed") or 0)
    found = int(red.get("fields_found") or 0)
    blocked = found != scrubbed
    proof = {
        "schema_version": "1.0",
        "case_id_hash": case_id_hash,
        "pii_fields_found": found,
        "pii_fields_scrubbed": scrubbed,
        "export_safe": not blocked,
        "blocked": blocked,
    }
    files: List[str] = []
    if not blocked:
        atomic_write_bytes(out_dir / "record.redacted.json", canonical_json(red.get("redacted_record")))
        files.append("record.redacted.json")
    atomic_write_bytes(out_dir / "redaction_report.json", canonical_json(red))
    files.append("redaction_report.json")
    atomic_write_bytes(out_dir / "export_proof.json", canonical_json(proof))
    files.append("export_proof.json")
    manifest_path = write_manifest(out_dir, files)
    artifacts = []
    for name in files:
        b = (out_dir / name).read_bytes()
        artifacts.append(artifact_status(name, b))
    proof["manifest"] = str(manifest_path)
    proof["artifacts"] = artifacts
    return proof
