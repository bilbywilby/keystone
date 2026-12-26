"""Authority provenance linker for audit findings (stdlib-only).

Purpose: attach a source authority + excerpt hash to a finding for auditability.
Use case: show why a rule fired and which reference text/version was used.
"""
from __future__ import annotations
import hashlib

def attach_provenance(finding_id: str, authority: str, excerpt: str) -> dict:
    excerpt_sha = hashlib.sha256(excerpt.encode("utf-8")).hexdigest()
    return {
        "finding_id": finding_id,
        "authority": authority,
        "excerpt_sha256": excerpt_sha,
    }
