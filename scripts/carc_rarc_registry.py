"""Versioned CARC/RARC registry loader (stdlib-only).

Fail-closed metadata lookup for code activity/group constraints.
Data is informational; verify against current CMS/WPC/X12 releases before use.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Optional

VALID_GROUPS = frozenset({"PR", "CO", "OA", "PI"})


@dataclass(frozen=True)
class CodeEntry:
    code: str
    kind: str  # CARC | RARC
    effective_date: date
    deactivated_date: Optional[date]
    nsa_idr_eligible: bool
    allowed_groups: frozenset[str]
    source: str = ""


class CodeRegistry:
    def __init__(self, entries: dict[tuple[str, str], CodeEntry], version: str = "") -> None:
        self._entries = entries
        self.version = version

    @classmethod
    def from_json(cls, path: Path) -> "CodeRegistry":
        raw = json.loads(path.read_text(encoding="utf-8"))
        entries: dict[tuple[str, str], CodeEntry] = {}
        for row in raw.get("codes", []):
            kind = str(row["kind"]).upper().strip()
            code = str(row["code"]).upper().strip()
            if kind not in ("CARC", "RARC"):
                raise ValueError(f"invalid kind: {kind!r}")
            if not code:
                raise ValueError("code required")
            deact = row.get("deactivated_date")
            groups = row.get("allowed_groups", sorted(VALID_GROUPS))
            if not isinstance(groups, list) or not groups:
                raise ValueError(f"allowed_groups required for {kind}:{code}")
            norm_groups = frozenset(str(g).upper().strip() for g in groups)
            bad = norm_groups - VALID_GROUPS
            if bad:
                raise ValueError(f"invalid groups for {kind}:{code}: {sorted(bad)}")
            entry = CodeEntry(
                code=code,
                kind=kind,
                effective_date=date.fromisoformat(str(row["effective_date"])),
                deactivated_date=date.fromisoformat(str(deact)) if deact else None,
                nsa_idr_eligible=bool(row.get("nsa_idr_eligible", False)),
                allowed_groups=norm_groups,
                source=str(row.get("source") or raw.get("version") or ""),
            )
            key = (kind, code)
            if key in entries:
                raise ValueError(f"duplicate entry: {kind}:{code}")
            entries[key] = entry
        return cls(entries, version=str(raw.get("version") or ""))

    def get(self, kind: str, code: str) -> Optional[CodeEntry]:
        return self._entries.get((kind.upper(), str(code).upper().strip()))

    def is_active(self, kind: str, code: str, as_of: date) -> Optional[CodeEntry]:
        entry = self.get(kind, code)
        if entry is None or as_of < entry.effective_date:
            return None
        if entry.deactivated_date is not None and as_of >= entry.deactivated_date:
            return None
        return entry

    def validate_pair(self, group: str, carc: str, as_of: date) -> dict[str, Any]:
        g = str(group).upper().strip()
        c = str(carc).upper().strip()
        if g not in VALID_GROUPS:
            return {"ok": False, "reason": "invalid_group", "group": g, "carc": c}
        entry = self.is_active("CARC", c, as_of)
        if entry is None:
            return {"ok": False, "reason": "inactive_or_unknown_carc", "group": g, "carc": c}
        if g not in entry.allowed_groups:
            return {"ok": False, "reason": "group_mismatch", "group": g, "carc": c, "allowed_groups": sorted(entry.allowed_groups)}
        return {"ok": True, "group": g, "carc": c, "nsa_idr_eligible": entry.nsa_idr_eligible}

    def validate_rarc(self, rarc: str, as_of: date) -> dict[str, Any]:
        code = str(rarc).upper().strip()
        entry = self.is_active("RARC", code, as_of)
        if entry is None:
            return {"ok": False, "reason": "inactive_or_unknown_rarc", "rarc": code}
        return {"ok": True, "rarc": code, "nsa_idr_eligible": entry.nsa_idr_eligible}
