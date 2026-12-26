"""Deterministic IDR packet compiler (stdlib-only, fail-closed).

Purpose:
  Compile an IDR-ready packet only when every disputed line has verified evidence,
  paths are safe (no traversal/symlink escape), and cent totals reconcile exactly.

Fail-closed:
  - missing evidence / hash mismatch / path escape / amount mismatch => BLOCKED
  - rejects bool/float/non-int cents and raw PII keys
  - deterministic canonical JSON + SHA-256 packet digest
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

FORBIDDEN_PII_KEYS: frozenset[str] = frozenset(
    {
        "ssn",
        "dob",
        "date_of_birth",
        "patient_name",
        "first_name",
        "last_name",
        "member_name",
        "address",
    }
)


class IdrCompilerError(ValueError):
    """Raised when bundle inputs fail structural or privacy validation."""


@dataclass(frozen=True)
class EvidenceLink:
    evidence_id: str
    rel_path: str
    sha256: str


@dataclass(frozen=True)
class CompileResult:
    status: str  # "READY" | "BLOCKED"
    packet_sha256: str | None
    blockers: tuple[str, ...]
    line_count: int
    total_billed_cents: int
    total_disputed_cents: int
    packet: dict[str, Any] | None


def _require_cents(value: Any, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise IdrCompilerError(f"{label} must be integer cents")
    if value < 0:
        raise IdrCompilerError(f"{label} cannot be negative")
    return value


def _reject_pii_keys(obj: Any, path: str = "$") -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str):
                raise IdrCompilerError(f"Non-string key at {path}")
            if k.strip().lower() in FORBIDDEN_PII_KEYS:
                raise IdrCompilerError(f"Forbidden PII key at {path}.{k}")
            _reject_pii_keys(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _reject_pii_keys(v, f"{path}[{i}]")


def _is_within_root_and_no_symlink(evidence_root: Path, rel_path: str) -> tuple[bool, Path | None]:
    if not rel_path or os.path.isabs(rel_path):
        return False, None
    root_real = evidence_root.resolve()
    parts = Path(rel_path).parts
    if ".." in parts:
        return False, None

    probe = root_real
    for part in parts:
        if part in ("", "."):
            continue
        probe = probe / part
        if probe.is_symlink():
            return False, None

    target_real = probe.resolve()
    try:
        target_real.relative_to(root_real)
    except ValueError:
        return False, None
    if not target_real.is_file():
        return False, None
    return True, target_real


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _canonical_sha256(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def compile_idr_packet(
    claim_bundle: dict[str, Any],
    evidence_index: dict[str, EvidenceLink],
    evidence_root: Path,
) -> CompileResult:
    if not isinstance(claim_bundle, dict):
        raise IdrCompilerError("claim_bundle must be a dict")
    _reject_pii_keys(claim_bundle, "bundle")

    case_id = claim_bundle.get("case_id")
    if not isinstance(case_id, str) or not case_id.strip():
        raise IdrCompilerError("claim_bundle missing valid case_id")

    lines = claim_bundle.get("lines")
    if not isinstance(lines, list) or not lines:
        raise IdrCompilerError("claim_bundle lines must be a non-empty list")

    stated_billed_cents = _require_cents(claim_bundle.get("stated_billed_cents"), "stated_billed_cents")
    stated_disputed_cents = _require_cents(
        claim_bundle.get("stated_disputed_cents"), "stated_disputed_cents"
    )

    blockers: list[str] = []
    sum_billed = 0
    sum_disputed = 0
    compiled_lines: list[dict[str, Any]] = []

    for idx, line in enumerate(lines):
        if not isinstance(line, dict):
            raise IdrCompilerError(f"Line {idx} must be a dict")
        _reject_pii_keys(line, f"lines[{idx}]")

        line_id = line.get("line_id")
        if not isinstance(line_id, str) or not line_id.strip():
            raise IdrCompilerError(f"Line {idx} missing valid line_id")

        billed_cents = _require_cents(line.get("billed_cents"), f"{line_id}.billed_cents")
        disputed_cents = _require_cents(line.get("disputed_cents"), f"{line_id}.disputed_cents")
        sum_billed += billed_cents
        sum_disputed += disputed_cents

        evidence_ids = line.get("evidence_ids")
        if not isinstance(evidence_ids, list) or not evidence_ids:
            blockers.append(f"MISSING_EVIDENCE:{line_id}")
            continue

        verified_links: list[dict[str, str]] = []
        line_blocked = False
        for ev_id in evidence_ids:
            if not isinstance(ev_id, str) or ev_id not in evidence_index:
                blockers.append(f"MISSING_EVIDENCE:{line_id}")
                line_blocked = True
                continue

            link = evidence_index[ev_id]
            ok_path, resolved_file = _is_within_root_and_no_symlink(evidence_root, link.rel_path)
            if not ok_path or resolved_file is None:
                blockers.append(f"PATH_ESCAPE:{line_id}")
                line_blocked = True
                continue

            actual_hash = _file_sha256(resolved_file)
            expected_hash = link.sha256.strip().lower()
            if not hmac.compare_digest(actual_hash, expected_hash):
                blockers.append(f"EVIDENCE_HASH_MISMATCH:{line_id}")
                line_blocked = True
                continue

            verified_links.append(
                {
                    "evidence_id": link.evidence_id,
                    "rel_path": link.rel_path,
                    "sha256": actual_hash,
                }
            )

        if not line_blocked:
            compiled_lines.append(
                {
                    "line_id": line_id,
                    "cpt": str(line.get("cpt", "")),
                    "billed_cents": billed_cents,
                    "disputed_cents": disputed_cents,
                    "evidence": sorted(verified_links, key=lambda x: x["evidence_id"]),
                }
            )

    if sum_billed != stated_billed_cents or sum_disputed != stated_disputed_cents:
        blockers.append("AMOUNT_MISMATCH")

    if blockers:
        return CompileResult(
            status="BLOCKED",
            packet_sha256=None,
            blockers=tuple(sorted(set(blockers))),
            line_count=len(lines),
            total_billed_cents=sum_billed,
            total_disputed_cents=sum_disputed,
            packet=None,
        )

    packet_body = {
        "case_id": case_id,
        "statutory_basis": sorted(set(claim_bundle.get("statutory_basis", []))),
        "totals_cents": {
            "billed": sum_billed,
            "disputed": sum_disputed,
        },
        "lines": sorted(compiled_lines, key=lambda x: x["line_id"]),
    }
    packet_sha256 = _canonical_sha256(packet_body)
    packet = packet_body | {"packet_sha256": packet_sha256}

    return CompileResult(
        status="READY",
        packet_sha256=packet_sha256,
        blockers=(),
        line_count=len(lines),
        total_billed_cents=sum_billed,
        total_disputed_cents=sum_disputed,
        packet=packet,
    )
