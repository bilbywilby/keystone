"""UNVERIFIED_CONTRACT_TERM blocker ledger (stdlib-only, fail-closed, no PHI).

Purpose:
  Emit deterministic JSONL blockers when contract inputs are missing/unverified.
  Prevents silent zero-defaults and blocks final appeal/IDR math until resolved.

Use case:
  EOB exists but EOC/SBC/YTD accumulator/formulary term is missing -> record a
  HARD_BLOCK/SOFT_BLOCK instead of guessing deductible/OOP/coinsurance.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

CODE = "UNVERIFIED_CONTRACT_TERM"
SCHEMA_VERSION = "1.0.0"
ALLOWED_ARTIFACTS = {"EOC", "SBC", "FORMULARY", "YTD_ACCUMULATOR", "PROVIDER_NETWORK_ROSTER", "FEE_SCHEDULE"}
ALLOWED_TERMS = {"DEDUCTIBLE", "COINSURANCE", "COPAY", "OOP_MAX", "FORMULARY_TIER", "PRIOR_AUTH", "OUTPATIENT_CAP", "IN_NETWORK_STATUS"}
ALLOWED_SEVERITY = {"HARD_BLOCK", "SOFT_BLOCK"}
ALLOWED_STATUS = {"OPEN", "VERIFIED_BY_VOB", "DOCUMENT_INGESTED", "WAIVED_WITH_NOTE"}
ALLOWED_FALLBACK = {"NONE_NO_ZERO_DEFAULT", "FMV_ONLY_ESTIMATE", "PROVISIONAL_CAP_CHECK"}
RATING_AREAS = {"RA1","RA2","RA3","RA4","RA5","RA6","RA7","RA8","RA9","UNKNOWN"}
CLAIM_TOKEN_RE = re.compile(r"^tok_[0-9a-f]{16,64}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def canonical_blocker_id(*, claim_token: str, artifact_type: str, term_domain: str,
                        impacted_line_indices: list[int], manifest_sha256: str) -> str:
    key = {
        "claim_token": claim_token,
        "artifact_type": artifact_type,
        "term_domain": term_domain,
        "impacted_line_indices": sorted(impacted_line_indices),
        "manifest_sha256": manifest_sha256,
    }
    digest = hashlib.sha256(json.dumps(key, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest().upper()
    return f"BLK-{digest[:16]}"


def validate_blocker(record: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    req = ["schema_version","blocker_id","code","run_id","claim_token","rating_area","artifact_type","term_domain",
           "statute_context","blocking_severity","resolution_status","fallback_policy_used","manifest_sha256","recorded_at_utc"]
    for k in req:
        if k not in record:
            errors.append(f"missing:{k}")
    if record.get("schema_version") != SCHEMA_VERSION:
        errors.append("invalid:schema_version")
    if record.get("code") != CODE:
        errors.append("invalid:code")
    bid = record.get("blocker_id")
    if not isinstance(bid, str) or not re.match(r"^BLK-[A-Z0-9]{12,64}$", bid):
        errors.append("invalid:blocker_id")
    if not isinstance(record.get("run_id"), str) or not record.get("run_id"):
        errors.append("invalid:run_id")
    ct = record.get("claim_token")
    if not isinstance(ct, str) or not CLAIM_TOKEN_RE.match(ct):
        errors.append("invalid:claim_token")
    if record.get("rating_area") not in RATING_AREAS:
        errors.append("invalid:rating_area")
    if record.get("artifact_type") not in ALLOWED_ARTIFACTS:
        errors.append("invalid:artifact_type")
    if record.get("term_domain") not in ALLOWED_TERMS:
        errors.append("invalid:term_domain")
    sc = record.get("statute_context")
    if not isinstance(sc, list) or not all(isinstance(x, str) and x for x in sc):
        errors.append("invalid:statute_context")
    if record.get("blocking_severity") not in ALLOWED_SEVERITY:
        errors.append("invalid:blocking_severity")
    if record.get("resolution_status") not in ALLOWED_STATUS:
        errors.append("invalid:resolution_status")
    if record.get("fallback_policy_used") not in ALLOWED_FALLBACK:
        errors.append("invalid:fallback_policy_used")
    ili = record.get("impacted_line_indices", [])
    if not isinstance(ili, list) or not all(_is_int(x) and x >= 0 for x in ili):
        errors.append("invalid:impacted_line_indices")
    eec = record.get("estimated_exposure_cents", None)
    if eec is not None and (not _is_int(eec) or eec < 0):
        errors.append("invalid:estimated_exposure_cents")
    # No silent zeroing rule
    if record.get("resolution_status") == "OPEN" and record.get("artifact_type") in {"EOC","SBC","FORMULARY","YTD_ACCUMULATOR"} and eec == 0:
        errors.append("invalid:silent_zero_exposure")
    ms = record.get("manifest_sha256")
    if not isinstance(ms, str) or not SHA256_RE.match(ms):
        errors.append("invalid:manifest_sha256")
    ts = record.get("recorded_at_utc")
    if not isinstance(ts, str) or not ts.endswith("Z") or "T" not in ts:
        errors.append("invalid:recorded_at_utc")
    vpk = record.get("vob_prompt_key")
    if vpk is not None and (not isinstance(vpk, str) or not re.match(r"^[a-z0-9_]+$", vpk)):
        errors.append("invalid:vob_prompt_key")
    # idempotent key check
    if not errors and isinstance(ct, str) and isinstance(ms, str) and isinstance(record.get("artifact_type"), str) and isinstance(record.get("term_domain"), str) and isinstance(ili, list):
        expected = canonical_blocker_id(claim_token=ct, artifact_type=record["artifact_type"], term_domain=record["term_domain"], impacted_line_indices=ili, manifest_sha256=ms)
        if bid != expected:
            errors.append("invalid:blocker_id_mismatch")
    return errors


def make_blocker(*, run_id: str, claim_token: str, rating_area: str, artifact_type: str, term_domain: str,
                 statute_context: list[str], blocking_severity: str, resolution_status: str, fallback_policy_used: str,
                 manifest_sha256: str, recorded_at_utc: str, impacted_line_indices: list[int] | None = None,
                 estimated_exposure_cents: int | None = None, vob_prompt_key: str | None = None) -> dict[str, Any]:
    ili = list(impacted_line_indices or [])
    rec = {
        "schema_version": SCHEMA_VERSION,
        "blocker_id": canonical_blocker_id(claim_token=claim_token, artifact_type=artifact_type, term_domain=term_domain, impacted_line_indices=ili, manifest_sha256=manifest_sha256),
        "code": CODE,
        "run_id": run_id,
        "claim_token": claim_token,
        "rating_area": rating_area,
        "artifact_type": artifact_type,
        "term_domain": term_domain,
        "statute_context": list(statute_context),
        "blocking_severity": blocking_severity,
        "resolution_status": resolution_status,
        "fallback_policy_used": fallback_policy_used,
        "impacted_line_indices": ili,
        "estimated_exposure_cents": estimated_exposure_cents,
        "vob_prompt_key": vob_prompt_key,
        "manifest_sha256": manifest_sha256,
        "recorded_at_utc": recorded_at_utc,
    }
    errs = validate_blocker(rec)
    if errs:
        raise ValueError("invalid blocker: " + ",".join(errs))
    return rec


def append_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        for rec in records:
            errs = validate_blocker(rec)
            if errs:
                raise ValueError("invalid blocker: " + ",".join(errs))
            fh.write(json.dumps(rec, sort_keys=True, separators=(",", ":")) + "\n")


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    out = []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        rec = json.loads(line)
        errs = validate_blocker(rec)
        if errs:
            raise ValueError(f"invalid blocker line {i}: {','.join(errs)}")
        out.append(rec)
    return out


# --- Simple compatibility helper (used by wilds demo/tests) ---
def build_unknowns_ledger(known: dict[str, Any]) -> dict[str, Any]:
    """Simple fail-closed summary: missing required terms -> BLOCKED with blockers."""
    required = ("deductible_remaining_cents","oop_remaining_cents","coinsurance_percent","copay_cents")
    missing = [k for k in required if k not in known or known[k] is None]
    blockers = [f"UNVERIFIED_CONTRACT_TERM:{k}" for k in missing]
    return {"status": "BLOCKED" if blockers else "OK", "missing_terms": missing, "blockers": blockers,
            "known_terms": {k: known[k] for k in required if k in known and known[k] is not None}}


def compact_jsonl(*, source: Path, open_out: Path, resolved_out: Path) -> dict[str, int]:
    """Fail-closed atomic compaction: split ledger into open vs resolved JSONL files.

    - refuses symlinked source/outputs
    - validates every record
    - writes temp files then os.replace
    """
    import os, tempfile
    for p in (source, open_out, resolved_out):
        if p.exists() and p.is_symlink():
            raise ValueError(f"refusing symlink path: {p}")
    if not source.exists() or not source.is_file() or source.is_symlink():
        raise ValueError(f"refusing non-regular/symlink source: {source}")
    records = load_jsonl(source)
    resolved_status = {"VERIFIED_BY_VOB", "DOCUMENT_INGESTED", "WAIVED_WITH_NOTE"}
    buckets = {"open": [], "resolved": []}
    for rec in records:
        buckets["resolved" if rec.get("resolution_status") in resolved_status else "open"].append(rec)
    counts = {}
    for name, outp, rows in (("open", open_out, buckets["open"]), ("resolved", resolved_out, buckets["resolved"])):
        outp.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=outp.name + ".", dir=str(outp.parent))
        tmp = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                for rec in rows:
                    fh.write(json.dumps(rec, sort_keys=True, separators=(",", ":")) + "\n")
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, outp)
        except Exception:
            try:
                if tmp.exists():
                    tmp.unlink()
            except Exception:
                pass
            raise
        counts[name] = len(rows)
    return counts


def unresolved_hard_blocks(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return unresolved HARD_BLOCK records (fail-closed helper for appeal/IDR gates)."""
    out = []
    for rec in records:
        errs = validate_blocker(rec)
        if errs:
            raise ValueError("invalid blocker: " + ",".join(errs))
        if rec.get("blocking_severity") == "HARD_BLOCK" and rec.get("resolution_status") not in {"VERIFIED_BY_VOB", "DOCUMENT_INGESTED", "WAIVED_WITH_NOTE"}:
            out.append(rec)
    return out


def exposure_bounds_report(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute fail-closed exposure bounds from blocker records.

    - min_cents: sum of known estimated_exposure_cents (integer cents)
    - max_cents: same as min when all exposures are known; otherwise None (unknown/unbounded)
    - no guessing: unknown exposures never become 0
    """
    min_cents = 0
    unknown_count = 0
    known_count = 0
    for rec in records:
        errs = validate_blocker(rec)
        if errs:
            raise ValueError("invalid blocker: " + ",".join(errs))
        v = rec.get("estimated_exposure_cents")
        if v is None:
            unknown_count += 1
        else:
            min_cents += int(v)
            known_count += 1
    return {
        "status": "OK",
        "record_count": len(records),
        "known_exposure_count": known_count,
        "unknown_exposure_count": unknown_count,
        "min_exposure_cents": min_cents,
        "max_exposure_cents": min_cents if unknown_count == 0 else None,
        "max_exposure_is_unknown": unknown_count > 0,
    }
