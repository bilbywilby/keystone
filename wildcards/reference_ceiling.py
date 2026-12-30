"""Lowest-defensible reference ceiling from provided reference packs (stdlib-only)."""
from __future__ import annotations
import hashlib, json
from typing import Any, Dict, List

def _c(v, n):
    if isinstance(v, bool) or not isinstance(v, int) or v < 0: raise TypeError(f"{n} must be non-negative int cents")
    return v

def compute_reference_ceiling(*, lines: List[Dict[str,Any]], posted_cash_rates: List[Dict[str,Any]]|None=None, state_median_rates: List[Dict[str,Any]]|None=None, medicare_rates: List[Dict[str,Any]]|None=None, threshold_pct:int=10, snapshot_source:str="", snapshot_date:str="") -> Dict[str,Any]:
    def idx(rows):
        m={}
        for r in rows or []:
            if isinstance(r,dict) and r.get("code"): m[str(r["code"])] = _c(r.get("cents", r.get("posted_cash_cents", r.get("median_cents", 0))), "cents")
        return m
    packs={"posted_cash":idx(posted_cash_rates),"state_median":idx(state_median_rates),"medicare_reference":idx(medicare_rates)}
    snap_hash=hashlib.sha256(json.dumps({"posted_cash":posted_cash_rates or [],"state_median":state_median_rates or [],"medicare":medicare_rates or []},sort_keys=True,separators=(",",":")).encode()).hexdigest()
    out=[]; flagged=0
    for i,line in enumerate(lines or []):
        code=str((line or {}).get("code") or ""); billed=_c((line or {}).get("billed_cents",0),"billed_cents")
        refs={k:v[code] for k,v in packs.items() if code in v and v[code]>0}
        lowest=min(refs.items(), key=lambda kv: kv[1]) if refs else None
        ceiling=(lowest[1]*(100+threshold_pct)//100) if lowest else None
        over = ceiling is not None and billed > ceiling
        if over: flagged+=1
        out.append({"line_id":str((line or {}).get("line_id") or f"line_{i+1}"),"code":code,"billed_cents":billed,"references_cents":refs,"lowest_reference_source":(lowest[0] if lowest else None),"lowest_reference_cents":(lowest[1] if lowest else None),"ceiling_cents":ceiling,"over_ceiling":over,"threshold_pct":threshold_pct})
    source_verified=bool(snapshot_source.strip()) and bool(snapshot_date.strip())
    return {"ok":source_verified and all(l["ceiling_cents"] is not None for l in out),"source_verified":source_verified,"snapshot_source":snapshot_source,"snapshot_date":snapshot_date,"snapshot_sha256":snap_hash,"threshold_pct":threshold_pct,"flagged_count":flagged,"lines":out,"issues":([] if source_verified else [{"code":"UNVERIFIED_BENCHMARK_SOURCE"}]),"disclaimer":"Informational only; verify reference pack source/date."}
