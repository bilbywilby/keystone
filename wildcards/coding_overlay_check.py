"""Deterministic local coding sanity checks (duplicate/unbundle/modifier hints; stdlib-only)."""
from __future__ import annotations
from typing import Any, Dict, List


def check_coding_overlays(lines: List[Dict[str, Any]]) -> Dict[str, Any]:
    issues: List[Dict[str, Any]] = []
    seen: Dict[tuple, str] = {}
    for i, line in enumerate(lines or []):
        if not isinstance(line, dict):
            issues.append({"code":"INVALID_LINE","index":i}); continue
        lid = str(line.get("line_id") or f"line_{i+1}")
        code = str(line.get("code") or "").strip()
        dos = str(line.get("date_of_service") or "")
        modifiers = [str(m).upper() for m in (line.get("modifiers") or [])]
        units = line.get("units", 1)
        if isinstance(units, bool) or not isinstance(units, int) or units <= 0:
            issues.append({"code":"INVALID_UNITS","line_id":lid})
        key = (code, dos, tuple(sorted(modifiers)))
        if code and dos and key in seen:
            issues.append({"code":"DUPLICATE_LINE_SUSPECT","line_id":lid,"other_line_id":seen[key],"cpt":code,"date_of_service":dos})
        elif code and dos:
            seen[key] = lid
        if code and "25" in modifiers and code.startswith("99"):
            issues.append({"code":"MODIFIER_25_REVIEW","line_id":lid,"cpt":code,"severity":"WARN"})
        if not code:
            issues.append({"code":"MISSING_CODE","line_id":lid})
    return {"ok": len([i for i in issues if i["code"] not in ("MODIFIER_25_REVIEW",)]) == 0, "line_count": len(lines or []), "issue_count": len(issues), "issues": issues, "disclaimer":"Informational coding sanity checks only; verify with authoritative coding/NCCI rules."}
