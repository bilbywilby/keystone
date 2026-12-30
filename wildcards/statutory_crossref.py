"""Offline statutory cross-reference matrix (stdlib-only).

Loads a byte-sorted JSON index linking CARC/RARC denial codes and selected
CPT/HCPCS codes to federal and Pennsylvania statutory/regulatory citations.

Design goals:
- deterministic, offline, no network
- exact citations attached (no inference beyond index)
- fail-closed on unknown structure, but unknown codes return empty hooks (not an error)
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterable, List

DATA_PATH = Path(__file__).resolve().parent / "data" / "statutory_crossref.json"

DISCLAIMER = "Informational only, not legal advice. Verify citations against current official sources before use."


@lru_cache(maxsize=1)
def _load_index() -> Dict[str, Any]:
    obj = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    if not isinstance(obj, dict):
        raise ValueError("statutory_crossref.json must be an object")
    return obj


def index_metadata() -> Dict[str, Any]:
    idx = _load_index()
    return {
        "meta": dict(idx.get("meta") or {}),
        "federal_count": len(idx.get("federal") or []),
        "pa_count": len(idx.get("pa") or []),
        "carc_count": len(idx.get("carc") or {}),
        "rarc_count": len(idx.get("rarc") or {}),
        "cpt_hcpcs_count": len(idx.get("cpt_hcpcs") or {}),
        "disclaimer": DISCLAIMER,
    }


def _norm_code(code: Any) -> str:
    return str(code or "").strip().upper()


def lookup_carc(code: Any) -> List[Dict[str, str]]:
    idx = _load_index()
    table = idx.get("carc") or {}
    return [dict(x) for x in (table.get(_norm_code(code)) or []) if isinstance(x, dict)]


def lookup_rarc(code: Any) -> List[Dict[str, str]]:
    idx = _load_index()
    table = idx.get("rarc") or {}
    return [dict(x) for x in (table.get(_norm_code(code)) or []) if isinstance(x, dict)]


def lookup_cpt_hcpcs(code: Any) -> List[Dict[str, str]]:
    idx = _load_index()
    table = idx.get("cpt_hcpcs") or {}
    return [dict(x) for x in (table.get(_norm_code(code)) or []) if isinstance(x, dict)]


def lookup_codes(*, carc_codes: Iterable[Any] = (), rarc_codes: Iterable[Any] = (), cpt_codes: Iterable[Any] = (), include_pa: bool = True, include_federal: bool = True) -> Dict[str, Any]:
    """Return exact statutory hooks for the given codes (deduped, deterministic order)."""
    idx = _load_index()
    hooks: List[Dict[str, str]] = []
    seen = set()

    def add(items: List[Dict[str, str]], source_kind: str, source_code: str) -> None:
        for item in items:
            cit = str(item.get("citation") or "").strip()
            title = str(item.get("title") or "").strip()
            scope = str(item.get("scope") or "").strip()
            key = (cit, title, scope, source_kind, source_code)
            if not cit or key in seen:
                continue
            seen.add(key)
            hooks.append({"source_kind": source_kind, "source_code": source_code, "citation": cit, "title": title, "scope": scope})

    for c in carc_codes:
        add(lookup_carc(c), "carc", _norm_code(c))
    for c in rarc_codes:
        add(lookup_rarc(c), "rarc", _norm_code(c))
    for c in cpt_codes:
        add(lookup_cpt_hcpcs(c), "cpt_hcpcs", _norm_code(c))

    # Optionally include baseline federal/PA references when specific hooks found? No: "attach only the exact statutory hooks
    # that invalidate that specific denial code" — so only code-matched hooks. Baseline catalogs returned separately.
    result = {
        "hooks": hooks,
        "hook_count": len(hooks),
        "disclaimer": DISCLAIMER,
    }
    if include_federal:
        result["federal_catalog"] = [dict(x) for x in (idx.get("federal") or []) if isinstance(x, dict)]
    if include_pa:
        result["pa_catalog"] = [dict(x) for x in (idx.get("pa") or []) if isinstance(x, dict)]
    return result


def attach_hooks_to_flags(flags: List[Dict[str, Any]], *, carc_field: str = "adjustment_reasons", rarc_field: str = "remark_codes", cpt_field: str = "cpt") -> List[Dict[str, Any]]:
    """Return flags with an added `statutory_hooks` field (non-destructive copy)."""
    out = []
    for flag in flags:
        if not isinstance(flag, dict):
            continue
        carc = flag.get(carc_field) or []
        rarc = flag.get(rarc_field) or []
        cpt = flag.get(cpt_field)
        cpts = [cpt] if cpt else []
        if isinstance(carc, str):
            carc = [carc]
        if isinstance(rarc, str):
            rarc = [rarc]
        hooks = lookup_codes(carc_codes=carc, rarc_codes=rarc, cpt_codes=cpts, include_pa=False, include_federal=False)
        enriched = dict(flag)
        enriched["statutory_hooks"] = hooks["hooks"]
        out.append(enriched)
    return out
