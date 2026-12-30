"""Case workspace layout helper (stdlib-only, no overwrites of symlinks)."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List

SUBDIRS = ["bill", "mrf", "gfe", "packet", "letters", "manifest", "timeline"]


def _safe_case_id(case_id: str) -> str:
    cid = re.sub(r"[^A-Za-z0-9._-]+", "_", str(case_id or "").strip()).strip("_")
    if not cid:
        raise ValueError("case_id required")
    return cid[:120]


def init_case_workspace(*, cases_root: str | Path, case_id: str) -> Dict[str, Any]:
    root = Path(cases_root)
    cid = _safe_case_id(case_id)
    case_dir = root / cid
    if case_dir.exists() and case_dir.is_symlink():
        raise ValueError("case_dir must not be symlink")
    case_dir.mkdir(parents=True, exist_ok=True)
    created: List[str] = []
    for name in SUBDIRS:
        p = case_dir / name
        if p.exists() and p.is_symlink():
            raise ValueError(f"subdir must not be symlink: {name}")
        if not p.exists():
            p.mkdir()
            created.append(name)
    return {"engine": "case_workspace", "case_id": cid, "case_dir": str(case_dir), "subdirs": SUBDIRS, "created": created,
            "summary": f"Case workspace ready: {case_dir}",
            "next_steps": ["Put bill.json in bill/, optional MRF/GFE in mrf/gfe/, then run direct_pay_autopilot into packet/."],
            "disclaimer": "Informational only. Keep PII minimal and use local storage permissions."}
