"""Fail-closed public telemetry/export gate (stdlib-only)."""
from __future__ import annotations
from typing import Any, Dict
from .disclosure_preflight import preflight_disclosure


def gate_telemetry_export(text: str, *, cohort_size: int | None = None, min_k: int = 5, strict_k: int = 11) -> Dict[str, Any]:
    issues = []
    if cohort_size is None:
        issues.append({"code":"MISSING_COHORT_SIZE","detail":"cohort_size required for public telemetry export"})
        # still run disclosure scan for visibility
    result = preflight_disclosure(text or "", cohort_size=cohort_size, min_k=min_k, strict_k=strict_k)
    if not result.get("ok"):
        issues.extend(result.get("issues", []))
    return {"ok": len(issues) == 0, "issues": issues, "disclosure": result}
