from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Any

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_ALLOWED_MODES = frozenset({
    "manual_entry",
    "ocr_offline",
    "html_table",
    "pdf_text",
    "structured_import",
    "html_table_parser",
    "pdf_text_layer",
    "api_snapshot",
})


@dataclass(frozen=True)
class ProvenanceAttestation:
    artifact_sha256: str | None = None
    extraction_mode: str | None = None
    source_locator: str | None = None

    def to_dict(self) -> dict[str, str]:
        out: dict[str, str] = {}
        if self.artifact_sha256 is not None:
            digest = self.artifact_sha256.strip().lower()
            if not _SHA256_RE.match(digest):
                raise ValueError("artifact_sha256 must be a 64-character lowercase hex digest")
            out["artifact_sha256"] = digest
        if self.extraction_mode is not None:
            mode = self.extraction_mode.strip()
            if mode not in _ALLOWED_MODES:
                raise ValueError(f"unsupported extraction_mode: {mode}")
            out["extraction_mode"] = mode
        if self.source_locator is not None:
            locator = " ".join(self.source_locator.split())
            if not locator or len(locator) > 160:
                raise ValueError("source_locator must be 1..160 normalized characters")
            if "\x00" in locator or locator.startswith("/") or re.match(r"^[A-Za-z]:\\", locator):
                raise ValueError("source_locator must not contain host filesystem paths/control chars")
            out["source_locator"] = locator
        return out


def attach_provenance(
    entry: dict[str, Any],
    attestation: ProvenanceAttestation | None = None,
) -> dict[str, Any]:
    """Return a shallow copy of an UNVERIFIED_CONTRACT_TERM entry with optional provenance."""
    updated = dict(entry)
    if attestation is None:
        return updated
    payload = attestation.to_dict()
    if payload:
        updated["provenance"] = payload
    return updated


def provenance_digest(entry: dict[str, Any]) -> str:
    """Compute a deterministic SHA-256 over the entry and any normalized provenance."""
    canonical = json.dumps(entry, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def normalize_provenance(raw: dict[str, Any] | None, *, term_key: str = "") -> dict[str, Any] | None:
    """Backward-compatible normalizer (additive).

    Accepts draft-style aliases (`source_artifact_sha256`, `locator`) and canonical keys.
    Returns canonical keys (`artifact_sha256`, `extraction_mode`, `source_locator`).
    When term_key is provided, also returns `attestation_sha256` scoped to term_key+normalized provenance.
    """
    if not raw:
        return None
    if not isinstance(raw, dict):
        raise ValueError("provenance must be a dict")
    data = dict(raw)
    if "artifact_sha256" not in data and "source_artifact_sha256" in data:
        data["artifact_sha256"] = data.pop("source_artifact_sha256")
    if "source_locator" not in data and "locator" in data:
        data["source_locator"] = data.pop("locator")
    # ignore unknown? no - fail closed
    allowed = {"artifact_sha256", "extraction_mode", "source_locator"}
    unknown = set(data.keys()) - allowed
    if unknown:
        raise ValueError(f"unknown provenance fields: {sorted(unknown)}")
    att = ProvenanceAttestation(**data)
    out = att.to_dict()
    if not out:
        return None
    if term_key:
        scoped = {"term_key": str(term_key), **out}
        out["attestation_sha256"] = hashlib.sha256(json.dumps(scoped, sort_keys=True, separators=(",",":"), ensure_ascii=True).encode("utf-8")).hexdigest()
    return out

__all__ = ["ProvenanceAttestation", "attach_provenance", "provenance_digest", "normalize_provenance"]
