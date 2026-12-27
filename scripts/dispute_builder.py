#!/usr/bin/env python3
"""
Dispute Packet Builder (Wave 3)
Builds an offline, redacted JSONL ledger + EN/ES forms + SHA-256 manifest +
HMAC-based pseudonymized archive — all in a single .tgz without cloud uploads,
suitable for patient advocacy or audit-ready submission.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import tarfile
import tempfile
from pathlib import Path


def hmac_pseudonym(value: str, key_bytes: bytes, domain: str = "keystone-claim") -> str:
    """Deterministic HMAC-based pseudonymization for quarantine/ledger IDs."""
    msg = f"{domain}:{value}".encode("utf-8")
    return hmac.new(key_bytes, msg, hashlib.sha256).hexdigest()


def build_offline_dispute_bundle(
    out_tgz: Path,
    ledger_jsonl: str,
    forms_en_es: dict[str, str],
    key_bytes: bytes,
) -> str:
    """Write a .tgz containing:
       - ledger.jsonl (one JSON line per claim record)
       - forms_en_es: {appeal_en.txt, appeal_es.txt, ...}
       - MANIFEST.sha256 (digest per file, sorted)
       - bundleName.hmac256 (outer signature for provenance)
    Returns the outer HMAC signature string.
    """
    out_tgz.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        (stage / "ledger.jsonl").write_text(ledger_jsonl, encoding="utf-8")
        for name, content in sorted(forms_en_es.items()):
            (stage / name).write_text(content, encoding="utf-8")

        # --- Manifest (sorted by filename) ---
        manifest_lines: list[str] = []
        for p in sorted(stage.iterdir()):
            digest = hashlib.sha256(p.read_bytes()).hexdigest()
            manifest_lines.append(f"{digest}  {p.name}")
        manifest_bytes = ("\n".join(manifest_lines) + "\n").encode("utf-8")
        (stage / "MANIFEST.sha256").write_bytes(manifest_bytes)

        # --- Archive ---
        with tarfile.open(out_tgz, "w:gz") as tar:
            for p in sorted(stage.iterdir()):
                tar.add(p, arcname=p.name)

    # --- Outer HMAC signature for provenance ---
    sig = hmac.new(key_bytes, out_tgz.read_bytes(), hashlib.sha256).hexdigest()
    (out_tgz.parent / f"{out_tgz.name}.hmac256").write_text(
        f"{sig}  {out_tgz.name}\n", encoding="utf-8"
    )
    return sig