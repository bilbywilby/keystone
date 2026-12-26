"""Deterministic claim-variant generator and fixture evaluator (stdlib-only).

Purpose:
  - generate synthetic denial/case variants from a seed (no PHI)
  - load/validate denial-sim fixtures and compare expected outcomes

Use cases:
  - "show me realistic denial examples" (training/smoke tests)
  - golden-matrix checks: fixture code -> expected outcome
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

SCENARIOS = ("CO-16", "CO-197", "PR-96", "NSA", "COB", "CLEAN")
REQUIRED_KEYS = frozenset({
    "schema_version",
    "fixture_id",
    "denial_code",
    "currency",
    "billed_cents",
    "allowed_cents",
    "plan_paid_cents",
    "patient_resp_cents",
    "expected_outcome",
    "authority_ref",
    "required_evidence",
})


def generate_variants(seed: str, count: int = 6) -> list[dict]:
    """Deterministically generate synthetic scenario variants from a seed."""
    out = []
    for i in range(max(1, count)):
        digest = hashlib.sha256(f"{seed}:{i}".encode("utf-8")).hexdigest()
        code = SCENARIOS[int(digest[:2], 16) % len(SCENARIOS)]
        out.append({"id": f"sim-{i:02d}", "code": code, "seed_hash": digest[:16]})
    return out


def validate_fixture(data: dict) -> list[str]:
    """Return validation errors for a denial-sim fixture (fail-closed friendly)."""
    errors = []
    missing = sorted(REQUIRED_KEYS - set(data.keys()))
    if missing:
        errors.append(f"missing_keys:{','.join(missing)}")
    for k in ("billed_cents", "allowed_cents", "plan_paid_cents", "patient_resp_cents"):
        val = data.get(k)
        if type(val) is not int or val < 0:
            errors.append(f"invalid_cents:{k}")
    if not isinstance(data.get("required_evidence"), list) or not data.get("required_evidence"):
        errors.append("invalid_evidence")
    return errors


def load_fixtures_by_code(fixtures_dir: Path) -> dict[str, dict]:
    """Load denial-sim fixtures (claim_fixtures_denial_sim_*.json) keyed by denial_code."""
    by_code: dict[str, dict] = {}
    for path in sorted(fixtures_dir.glob("claim_fixtures_denial_sim_*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        errs = validate_fixture(payload)
        if errs:
            raise ValueError(f"{path.name}: {';'.join(errs)}")
        code = payload["denial_code"]
        if code in by_code:
            raise ValueError(f"duplicate_denial_code:{code}")
        by_code[code] = payload
    return by_code


def simulate_against_fixtures(seed: str, count: int, fixtures_dir: Path) -> list[dict]:
    """Generate variants and attach expected outcomes from matching fixtures."""
    matrix = load_fixtures_by_code(fixtures_dir)
    results = []
    for item in generate_variants(seed, count):
        code = item["code"]
        fx = matrix.get(code)
        results.append({
            "id": item["id"],
            "code": code,
            "fixture_id": fx["fixture_id"] if fx else None,
            "expected_outcome": fx["expected_outcome"] if fx else "CLEAN_PASS",
        })
    return results


if __name__ == "__main__":
    print(json.dumps(generate_variants("keystone-beta", 6), indent=2))
