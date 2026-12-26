"""Differential replay harness for audit-engine output parity (stdlib-only).

Purpose:
  Compare baseline vs candidate claim-audit rows and emit deterministic drift
  report (cent deltas, rule/GPCI diffs, missing/extra claims).

Fail-closed:
  - rejects missing claim_id / duplicate IDs / missing cent fields
  - rejects bool/float/non-int cent values and negative cents
  - rejects raw PII keys (ssn/dob/name etc.) before diffing
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

CENT_FIELDS: tuple[str, ...] = (
    "allowed_cents",
    "deductible_cents",
    "coinsurance_cents",
    "patient_resp_cents",
)
FORBIDDEN_PII_KEYS: frozenset[str] = frozenset(
    {"ssn", "dob", "date_of_birth", "patient_name", "first_name", "last_name", "member_name"}
)


class ReplayValidationError(ValueError):
    """Raised when input rows fail schema, cent-type, or PII-guard checks."""


@dataclass(frozen=True)
class ClaimDelta:
    claim_id: str
    status: str
    deltas_cents: dict[str, int]
    rules_diff: dict[str, list[str]]


@dataclass(frozen=True)
class DiffReport:
    status: str
    matched: tuple[str, ...]
    drifted: tuple[ClaimDelta, ...]
    missing_in_candidate: tuple[str, ...]
    extra_in_candidate: tuple[str, ...]
    report_sha256: str


def _reject_forbidden_keys(obj: Any, path: str = "$") -> None:
    if isinstance(obj, dict):
        for key, value in obj.items():
            if not isinstance(key, str):
                raise ReplayValidationError(f"Non-string key at {path}")
            if key.strip().lower() in FORBIDDEN_PII_KEYS:
                raise ReplayValidationError(f"Forbidden PII key detected: {path}.{key}")
            _reject_forbidden_keys(value, f"{path}.{key}")
    elif isinstance(obj, list):
        for idx, value in enumerate(obj):
            _reject_forbidden_keys(value, f"{path}[{idx}]")


def _validate_cents(value: Any, field: str, claim_id: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ReplayValidationError(f"Claim {claim_id} field {field} must be int cents")
    if value < 0:
        raise ReplayValidationError(f"Claim {claim_id} field {field} cannot be negative")
    return value


def _normalize_row(row: Any, side: str) -> tuple[str, dict[str, Any]]:
    if not isinstance(row, dict):
        raise ReplayValidationError(f"{side} row must be a dict")
    _reject_forbidden_keys(row, side)
    claim_id = row.get("claim_id")
    if not isinstance(claim_id, str) or not claim_id.strip():
        raise ReplayValidationError(f"{side} row missing valid claim_id")

    normalized: dict[str, Any] = {"claim_id": claim_id}
    for field in CENT_FIELDS:
        if field not in row:
            raise ReplayValidationError(f"Claim {claim_id} missing {field}")
        normalized[field] = _validate_cents(row[field], field, claim_id)

    rules = row.get("rules", [])
    if not isinstance(rules, list) or not all(isinstance(r, str) for r in rules):
        raise ReplayValidationError(f"Claim {claim_id} rules must be list[str]")
    normalized["rules"] = sorted(set(rules))

    gpci = row.get("gpci_multiplier", "1.000")
    if isinstance(gpci, bool) or not isinstance(gpci, (str, int)):
        raise ReplayValidationError(f"Claim {claim_id} invalid gpci_multiplier")
    normalized["gpci_multiplier"] = str(gpci)
    return claim_id, normalized


def _canonical_sha256(payload: dict[str, Any]) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def replay_diff(
    baseline_rows: list[dict[str, Any]],
    candidate_rows: list[dict[str, Any]],
) -> DiffReport:
    baseline_map: dict[str, dict[str, Any]] = {}
    for row in baseline_rows:
        cid, norm = _normalize_row(row, "baseline")
        if cid in baseline_map:
            raise ReplayValidationError(f"Duplicate baseline claim_id: {cid}")
        baseline_map[cid] = norm

    candidate_map: dict[str, dict[str, Any]] = {}
    for row in candidate_rows:
        cid, norm = _normalize_row(row, "candidate")
        if cid in candidate_map:
            raise ReplayValidationError(f"Duplicate candidate claim_id: {cid}")
        candidate_map[cid] = norm

    all_ids = sorted(set(baseline_map) | set(candidate_map))
    matched: list[str] = []
    drifted: list[ClaimDelta] = []
    missing_in_candidate: list[str] = []
    extra_in_candidate: list[str] = []

    for cid in all_ids:
        in_base = cid in baseline_map
        in_cand = cid in candidate_map
        if in_base and not in_cand:
            missing_in_candidate.append(cid)
            continue
        if in_cand and not in_base:
            extra_in_candidate.append(cid)
            continue

        base = baseline_map[cid]
        cand = candidate_map[cid]
        deltas: dict[str, int] = {}
        for field in CENT_FIELDS:
            diff = cand[field] - base[field]
            if diff != 0:
                deltas[field] = diff

        base_rules = set(base["rules"])
        cand_rules = set(cand["rules"])
        rules_diff: dict[str, list[str]] = {}
        if base_rules != cand_rules or base["gpci_multiplier"] != cand["gpci_multiplier"]:
            rules_diff["removed"] = sorted(base_rules - cand_rules)
            rules_diff["added"] = sorted(cand_rules - base_rules)
            if base["gpci_multiplier"] != cand["gpci_multiplier"]:
                rules_diff["gpci_multiplier"] = [
                    base["gpci_multiplier"],
                    cand["gpci_multiplier"],
                ]

        if not deltas and not rules_diff:
            matched.append(cid)
        else:
            drifted.append(
                ClaimDelta(
                    claim_id=cid,
                    status="DRIFT",
                    deltas_cents=deltas,
                    rules_diff=rules_diff,
                )
            )

    status = (
        "MATCH"
        if not drifted and not missing_in_candidate and not extra_in_candidate
        else "DRIFT"
    )

    digest_payload = {
        "status": status,
        "matched": matched,
        "drifted": [
            {
                "claim_id": d.claim_id,
                "status": d.status,
                "deltas_cents": d.deltas_cents,
                "rules_diff": d.rules_diff,
            }
            for d in drifted
        ],
        "missing_in_candidate": missing_in_candidate,
        "extra_in_candidate": extra_in_candidate,
    }

    return DiffReport(
        status=status,
        matched=tuple(matched),
        drifted=tuple(drifted),
        missing_in_candidate=tuple(missing_in_candidate),
        extra_in_candidate=tuple(extra_in_candidate),
        report_sha256=_canonical_sha256(digest_payload),
    )
