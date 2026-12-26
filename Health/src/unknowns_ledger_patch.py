"""Append-only VoB resolution patches for UNVERIFIED_CONTRACT_TERM ledger (stdlib-only).

Purpose:
  Apply fail-closed, hash-bound patches that transition blocker status (e.g. OPEN -> VERIFIED_BY_VOB)
  without overwriting the original ledger.

Use case:
  After a VoB call, record verified evidence and unlock HARD_BLOCKs deterministically.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

try:
    from unknowns_ledger import validate_blocker
except Exception:  # pragma: no cover
    from .unknowns_ledger import validate_blocker  # type: ignore

PATCH_SCHEMA_VERSION = "1.0.0"
ALLOWED_TO_STATUS = {"VERIFIED_BY_VOB", "DOCUMENT_INGESTED", "WAIVED_WITH_NOTE"}
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
CLAIM_TOKEN_RE = re.compile(r"^tok_[0-9a-f]{16,64}$")
BLOCKER_ID_RE = re.compile(r"^BLK-[A-Z0-9]{12,64}$")
PATCH_ID_RE = re.compile(r"^PAT-[A-Z0-9]{12,64}$")
ACTOR_RE = re.compile(r"^actor_[0-9a-f]{12,64}$")
VOB_KEY_RE = re.compile(r"^[a-z][a-z0-9_]{1,63}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_decimal_string(v: Any) -> bool:
    return isinstance(v, str) and bool(re.match(r"^-?(0|[1-9][0-9]*)(\.[0-9]{1,4})?$", v))


def canonical_patch_id(*, target_blocker_id: str, target_manifest_sha256: str, claim_token: str,
                       from_status: str, to_status: str, vob_prompt_key: str, vob_ref_sha256: str,
                       evidence_sha256: str, verified_at_utc: str, confirmed_values: dict[str, Any]) -> str:
    key = {
        "target_blocker_id": target_blocker_id, "target_manifest_sha256": target_manifest_sha256,
        "claim_token": claim_token, "from_status": from_status, "to_status": to_status,
        "vob_prompt_key": vob_prompt_key, "vob_ref_sha256": vob_ref_sha256,
        "evidence_sha256": evidence_sha256, "verified_at_utc": verified_at_utc,
        "confirmed_values": confirmed_values,
    }
    digest = hashlib.sha256(json.dumps(key, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest().upper()
    return f"PAT-{digest[:16]}"


def validate_patch(patch: dict[str, Any]) -> list[str]:
    errs: list[str] = []
    req = ["patch_schema_version","patch_id","target_blocker_id","target_manifest_sha256","claim_token","from_status","to_status","vob_prompt_key","vob_ref_sha256","evidence_sha256","verified_at_utc","confirmed_values","applied_by_token"]
    for k in req:
        if k not in patch:
            errs.append(f"missing:{k}")
    if patch.get("patch_schema_version") != PATCH_SCHEMA_VERSION:
        errs.append("invalid:patch_schema_version")
    if not isinstance(patch.get("patch_id"), str) or not PATCH_ID_RE.match(patch["patch_id"]):
        errs.append("invalid:patch_id")
    if not isinstance(patch.get("target_blocker_id"), str) or not BLOCKER_ID_RE.match(patch["target_blocker_id"]):
        errs.append("invalid:target_blocker_id")
    if not isinstance(patch.get("target_manifest_sha256"), str) or not SHA256_RE.match(patch["target_manifest_sha256"]):
        errs.append("invalid:target_manifest_sha256")
    if not isinstance(patch.get("claim_token"), str) or not CLAIM_TOKEN_RE.match(patch["claim_token"]):
        errs.append("invalid:claim_token")
    if patch.get("from_status") != "OPEN":
        errs.append("invalid:from_status")
    if patch.get("to_status") not in ALLOWED_TO_STATUS:
        errs.append("invalid:to_status")
    if not isinstance(patch.get("vob_prompt_key"), str) or not VOB_KEY_RE.match(patch["vob_prompt_key"]):
        errs.append("invalid:vob_prompt_key")
    for k in ("vob_ref_sha256","evidence_sha256"):
        if not isinstance(patch.get(k), str) or not SHA256_RE.match(patch[k]):
            errs.append(f"invalid:{k}")
    v = patch.get("verified_at_utc")
    if not isinstance(v, str) or not v.endswith("Z") or "T" not in v:
        errs.append("invalid:verified_at_utc")
    asof = patch.get("as_of_date_utc")
    if asof is not None and (not isinstance(asof, str) or not DATE_RE.match(asof)):
        errs.append("invalid:as_of_date_utc")
    cv = patch.get("confirmed_values")
    if not isinstance(cv, dict) or not cv:
        errs.append("invalid:confirmed_values")
    else:
        for kk, vv in cv.items():
            if not isinstance(kk, str) or not kk:
                errs.append("invalid:confirmed_values_key")
            # fail closed: no floats/bools/PII-like freeform blobs
            if isinstance(vv, bool):
                continue
            if _is_int(vv):
                if vv < 0:
                    errs.append("invalid:confirmed_values_negative")
                continue
            if _is_decimal_string(vv):
                continue
            if isinstance(vv, str) and len(vv) <= 64 and re.match(r"^[A-Za-z0-9_.:-]+$", vv):
                continue
            errs.append(f"invalid:confirmed_values_type:{kk}")
    if patch.get("to_status") == "WAIVED_WITH_NOTE":
        w = patch.get("waiver_reason_code")
        if not isinstance(w, str) or not re.match(r"^[A-Z0-9_]{3,64}$", w):
            errs.append("invalid:waiver_reason_code")
    if not isinstance(patch.get("applied_by_token"), str) or not ACTOR_RE.match(patch["applied_by_token"]):
        errs.append("invalid:applied_by_token")
    # deterministic id check
    if not errs:
        expected = canonical_patch_id(
            target_blocker_id=patch["target_blocker_id"], target_manifest_sha256=patch["target_manifest_sha256"],
            claim_token=patch["claim_token"], from_status=patch["from_status"], to_status=patch["to_status"],
            vob_prompt_key=patch["vob_prompt_key"], vob_ref_sha256=patch["vob_ref_sha256"],
            evidence_sha256=patch["evidence_sha256"], verified_at_utc=patch["verified_at_utc"],
            confirmed_values=patch["confirmed_values"],
        )
        if patch["patch_id"] != expected:
            errs.append("invalid:patch_id_mismatch")
    return errs


def make_patch(**kwargs: Any) -> dict[str, Any]:
    required = ["target_blocker_id","target_manifest_sha256","claim_token","to_status","vob_prompt_key","vob_ref_sha256","evidence_sha256","verified_at_utc","confirmed_values","applied_by_token"]
    for k in required:
        if k not in kwargs:
            raise ValueError(f"missing:{k}")
    patch = {
        "patch_schema_version": PATCH_SCHEMA_VERSION,
        "patch_id": "", # filled below
        "target_blocker_id": kwargs["target_blocker_id"],
        "target_manifest_sha256": kwargs["target_manifest_sha256"],
        "claim_token": kwargs["claim_token"],
        "from_status": "OPEN",
        "to_status": kwargs["to_status"],
        "vob_prompt_key": kwargs["vob_prompt_key"],
        "vob_ref_sha256": kwargs["vob_ref_sha256"],
        "evidence_sha256": kwargs["evidence_sha256"],
        "verified_at_utc": kwargs["verified_at_utc"],
        "confirmed_values": kwargs["confirmed_values"],
        "applied_by_token": kwargs["applied_by_token"],
    }
    if "as_of_date_utc" in kwargs and kwargs["as_of_date_utc"] is not None:
        patch["as_of_date_utc"] = kwargs["as_of_date_utc"]
    if "waiver_reason_code" in kwargs and kwargs["waiver_reason_code"] is not None:
        patch["waiver_reason_code"] = kwargs["waiver_reason_code"]
    patch["patch_id"] = canonical_patch_id(
        target_blocker_id=patch["target_blocker_id"], target_manifest_sha256=patch["target_manifest_sha256"],
        claim_token=patch["claim_token"], from_status=patch["from_status"], to_status=patch["to_status"],
        vob_prompt_key=patch["vob_prompt_key"], vob_ref_sha256=patch["vob_ref_sha256"],
        evidence_sha256=patch["evidence_sha256"], verified_at_utc=patch["verified_at_utc"],
        confirmed_values=patch["confirmed_values"],
    )
    errs = validate_patch(patch)
    if errs:
        raise ValueError("invalid patch: " + ",".join(errs))
    return patch


def load_patches_jsonl(path: Path) -> list[dict[str, Any]]:
    out = []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        rec = json.loads(line)
        errs = validate_patch(rec)
        if errs:
            raise ValueError(f"invalid patch line {i}: {','.join(errs)}")
        out.append(rec)
    return out


def apply_patches(ledger: list[dict[str, Any]], patches: list[dict[str, Any]],
                  *, allowed_evidence_sha256s: set[str] | None = None) -> list[dict[str, Any]]:
    """Return new materialized ledger (does not mutate inputs). Fail-closed CAS.

    If allowed_evidence_sha256s is provided, every patch evidence_sha256 must be present.
    """
    by_id = {}
    for rec in ledger:
        errs = validate_blocker(rec)
        if errs:
            raise ValueError("invalid ledger record: " + ",".join(errs))
        by_id[rec["blocker_id"]] = json.loads(json.dumps(rec))
    # deterministic order; fail-closed on conflicting confirmed_values for same blocker+manifest
    last_by_target: dict[str, dict[str, Any]] = {}
    for patch in sorted(patches, key=lambda p: (p["verified_at_utc"], p["patch_id"])):
        errs = validate_patch(patch)
        if errs:
            raise ValueError("invalid patch: " + ",".join(errs))
        target = by_id.get(patch["target_blocker_id"])
        if target is None:
            raise ValueError(f"missing target blocker: {patch['target_blocker_id']}")
        if target["claim_token"] != patch["claim_token"]:
            raise ValueError("claim_token mismatch")
        if target["manifest_sha256"] != patch["target_manifest_sha256"]:
            raise ValueError("manifest_sha256 mismatch")
        if target["resolution_status"] != patch["from_status"]:
            raise ValueError("from_status CAS mismatch")
        if target.get("vob_prompt_key") and target.get("vob_prompt_key") != patch["vob_prompt_key"]:
            raise ValueError("vob_prompt_key mismatch")
        if allowed_evidence_sha256s is not None and patch["evidence_sha256"] not in allowed_evidence_sha256s:
            raise ValueError("evidence_sha256 not in allowed evidence set")
        prev = last_by_target.get(patch["target_blocker_id"])
        if prev is not None:
            same_manifest = prev["target_manifest_sha256"] == patch["target_manifest_sha256"]
            same_values = prev["confirmed_values"] == patch["confirmed_values"]
            same_status = prev["to_status"] == patch["to_status"]
            if same_manifest and not (same_values and same_status):
                raise ValueError("conflicting patch for same target_blocker_id and manifest_sha256")
        last_by_target[patch["target_blocker_id"]] = patch
        target["resolution_status"] = patch["to_status"]
        target["vob_prompt_key"] = patch["vob_prompt_key"]
        target["verified_patch_id"] = patch["patch_id"]
        target["verified_at_utc"] = patch["verified_at_utc"]
        target["evidence_sha256"] = patch["evidence_sha256"]
        target["vob_ref_sha256"] = patch["vob_ref_sha256"]
        target["confirmed_values"] = patch["confirmed_values"]
    return [by_id[k] for k in sorted(by_id.keys())]
