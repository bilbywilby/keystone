"""Chargemaster/rev-code to CPT/HCPCS crosswalk (stdlib-only)."""
from __future__ import annotations

from typing import Any, Dict, List


def apply_charge_code_crosswalk(
    *,
    lines: List[Dict[str, Any]],
    crosswalk: List[Dict[str, Any]] | None = None,
) -> Dict[str, Any]:
    xmap: Dict[str, Dict[str, Any]] = {}
    for row in (crosswalk or []):
        if not isinstance(row, dict):
            continue
        src = str(row.get("source_code") or row.get("rev_code") or row.get("charge_code") or "").strip().upper()
        cpt = str(row.get("cpt") or row.get("hcpcs") or row.get("code") or "").strip().upper()
        if src and cpt:
            xmap[src] = {"code": cpt, "modifiers": row.get("modifiers") or [], "description": row.get("description")}

    mapped = []
    unmapped = 0
    for idx, line in enumerate(lines or []):
        if not isinstance(line, dict):
            raise ValueError(f"lines[{idx}] must be an object")
        out = dict(line)
        src = str(line.get("code") or line.get("charge_code") or line.get("rev_code") or "").strip().upper()
        has_cpt = bool(str(line.get("cpt") or line.get("hcpcs") or "").strip())
        if not has_cpt and src in xmap:
            out["cpt"] = xmap[src]["code"]
            out["code"] = xmap[src]["code"]
            out["crosswalk_source_code"] = src
            out["crosswalk_mapped"] = True
            if not out.get("modifiers") and xmap[src].get("modifiers"):
                out["modifiers"] = list(xmap[src]["modifiers"])
        else:
            out["crosswalk_mapped"] = bool(has_cpt)
            if not has_cpt:
                unmapped += 1
        mapped.append(out)

    next_steps = ["Map unmapped rev/charge codes to CPT/HCPCS before variance scoring."] if unmapped else ["Codes mapped; proceed to benchmark/NCCI/PPDR checks."]
    return {"engine": "charge_code_crosswalk", "line_count": len(mapped), "unmapped_count": unmapped, "lines": mapped, "next_steps": next_steps, "disclaimer": "Informational only. Verify code mappings against itemized bill and coding records."}
