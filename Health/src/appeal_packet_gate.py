"""Evidence-gated appeal packet manifest builder (stdlib-only).

Purpose: fail closed when required evidence is missing for an appeal packet.
Use case: before exporting an appeal packet, confirm required docs are present.
"""
from __future__ import annotations
from dataclasses import dataclass

@dataclass(frozen=True)
class PacketSpec:
    denial_code: str
    required_evidence: tuple[str, ...]
    provided_evidence: tuple[str, ...]

def build_packet_status(spec: PacketSpec) -> dict:
    missing = sorted(set(spec.required_evidence) - set(spec.provided_evidence))
    return {
        "denial_code": spec.denial_code,
        "ready": len(missing) == 0,
        "missing_evidence": missing,
    }
