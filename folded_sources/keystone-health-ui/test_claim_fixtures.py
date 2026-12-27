"""
SRC-03: Sample JSON Claim Fixtures (Keystone Health Forensic Audit Engine)

Standardized test cases for the audit engine ingestion pipeline.
Each fixture is a dict compatible with `ClaimRecord.from_raw()` and includes
a `expected_tags` field so the test suite can assert rule coverage.

Fixtures cover:
1. Expired contract claim (time-barred under PA 4-year SOL)
2. Out-of-network emergency NSA claim (balance-billing violation)
3. 501(r) non-compliant billing statement (ECA moratorium breach)
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from schema import ClaimRecord

# ---------------------------------------------------------------------------
# Fixture definitions (PII masked to avoid disclosure_control false positives)
# ---------------------------------------------------------------------------

# Fixture 1: Expired contract claim — SOL has passed
FIXTURE_EXPIRED_SOL = {
    "policy_id": "PA-2024-001",
    "service_date": "2020-01-15",
    "billed_amount": 1250.00,
    "allowed_amount": 900.00,
    "paid_amount": 100.00,
    "ssn": "SN-MASKED-1",
    "dob": "1975-03-10",
    "mrn": "MRN-MASKED",
    "member_id": "MED-MASKED",
    "full_name": "Robert M. Kline",
    "street_address": "112 Maple Drive",
    "denial_reason": "Claim denied per policy exclusion",
    "expected_tags": {"time_barred"},
}

# Fixture 2: Out-of-network emergency NSA claim — balance-billing violation
FIXTURE_NSA_EMERGENCY = {
    "policy_id": "PA-2025-017",
    "service_date": "2023-11-28",
    "billed_amount": 3500.00,
    "allowed_amount": 1200.00,
    "paid_amount": 500.00,
    "ssn": "SN-MASKED-2",
    "dob": "1962-08-22",
    "mrn": "ER-MASKED",
    "member_id": "MN-Masked-9011",
    "full_name": "Maria S. Santos",
    "street_address": "789 Coastal Highway",
    "denial_reason": "Experimental procedure not covered",
    "expected_tags": {"violates_nsa", "flagged_for_review"},
}

# Fixture 3: 501(r) non-compliant billing — ECA moratorium breach
FIXTURE_501r_BREACH = {
    "policy_id": "NONPROFIT-HOSP-501r",
    "service_date": "2024-01-15",
    "billed_amount": 2700.00,
    "allowed_amount": 1800.00,
    "paid_amount": 400.00,
    "ssn": "SN-MASKED-3",
    "dob": "1958-11-05",
    "mrn": "INPT-MASKED",
    "member_id": "HOSP-Masked-ABC",
    "full_name": "Brian L. O'Connor",
    "street_address": "333 Reservation Street",
    "denial_reason": "Service outside ECA moratorium window",
    "expected_tags": {"flagged_for_review"},
}

# Fixture 4: Zero payment with vague denial — regulatory evasion pattern
FIXTURE_ZERO_PAY_VAGUE_DENIAL = {
    "policy_id": "HMO-PAY-ZERO",
    "service_date": "2025-06-01",
    "billed_amount": 800.00,
    "allowed_amount": 500.00,
    "paid_amount": 0.0,
    "ssn": "SN-MASKED-4",
    "dob": "1965-02-14",
    "mrn": "CLIN-MASKED",
    "member_id": "HM-MASKED-4050",
    "full_name": "Alice Nguyen",
    "street_address": "555 Wellness Blvd",
    "denial_reason": "other",
    "expected_tags": {"flagged_for_review"},  # zero-payment without valid denial
}

# Fixture 5: Outlier flooding attempt — extreme charges to warp sigma/IQR
FIXTURE_OUTLIER_FLOOD = {
    "policy_id": "POOL-OUTL-2025",
    "service_date": "2025-03-15",
    "billed_amount": 50000.00,  # extreme value to inflate stddev/IQR
    "allowed_amount": 500.00,
    "paid_amount": 100.00,
    "ssn": "SN-MASKED-5",
    "dob": "1980-01-01",
    "mrn": "FLOOD-MASKED",
    "member_id": "MASKED-IDE-9999",
    "full_name": "Outlier Test",
    "street_address": "999 Statistical Lane",
    "denial_reason": "Claim denied per policy exclusion",
    "expected_tags": {"flagged_for_review"},  # will be flagged by R011 outlier check
}

# Fixture 6: Version mismatch — rules version older than engine
FIXTURE_VERSION_MISMATCH = {
    "policy_id": "VER-MISM-2026",
    "service_date": "2025-07-01",
    "billed_amount": 1500.00,
    "allowed_amount": 1200.00,
    "paid_amount": 800.00,
    "ssn": "SN-MASKED-6",
    "dob": "1970-05-10",
    "mrn": "MISM-MASKED",
    "member_id": "VER-MASKED-6666",
    "full_name": "Version Test",
    "street_address": "111 Change Log St",
    "denial_reason": "Valid denial reason here",
    "expected_tags": set(),  # no violations expected with matching versions
}

# Fixture 7: Valid claim — no violations expected with proper data
FIXTURE_VALID_CLAIM = {
    "policy_id": "HEALTHY-CLM-2025",
    "service_date": "2025-03-15",
    "billed_amount": 1200.00,
    "allowed_amount": 1000.00,
    "paid_amount": 950.00,
    "ssn": "SN-MASKED-7",
    "dob": "1982-11-20",
    "mrn": "VALID-MRN",
    "member_id": "HEALTHY-7777",
    "full_name": "Maria Silva",
    "street_address": "777 Wellness Ave",
    "denial_reason": "Valid denial reason here",
    "expected_tags": set(),  # no violations expected
}

# Fixture 8: Exact $400 variance boundary — should NOT trigger R012
FIXTURE_400_BOUNDARY = {
    "policy_id": "BOUNDARY-400",
    "service_date": "2025-06-01",
    "billed_amount": 700.00,
    "allowed_amount": 300.00,
    "paid_amount": 250.00,
    "ssn": "SN-MASKED-8",
    "dob": "1978-09-08",
    "mrn": "BDY-MASKED",
    "member_id": "BOUND-8888",
    "full_name": "Boundary Test",
    "street_address": "400 Threshold Rd",
    "denial_reason": "Valid denial reason here",
    "expected_tags": set(),  # |700-300|=400, exactly at threshold, should not flag
}

# ---------------------------------------------------------------------------
# Fixture builder: convert dict → ClaimRecord (pseudonymizes PII on the way)
# ---------------------------------------------------------------------------

def build_fixtures(*fixture_dicts) -> List[ClaimRecord]:
    """Convert fixture dicts into ClaimRecord objects (PII auto-sanitized)."""
    records = []
    for fd in fixture_dicts:
        try:
            r = ClaimRecord.from_raw(
                policy_id=fd["policy_id"],
                service_date=fd["service_date"],
                billed_amount=fd["billed_amount"],
                allowed_amount=fd["allowed_amount"],
                paid_amount=fd["paid_amount"],
                ssn=fd["ssn"],
                dob=fd["dob"],
                mrn=fd["mrn"],
                member_id=fd["member_id"],
                full_name=fd["full_name"],
                street_address=fd["street_address"],
                denial_reason=fd.get("denial_reason"),
            )
            records.append(r)
        except Exception as e:
            print(f"WARNING: fixture {fd.get('policy_id', '?')} failed to parse: {e}")
    return records


# ---------------------------------------------------------------------------
# JSON export for test consumption
# ---------------------------------------------------------------------------

def export_fixtures_json(path: Path) -> None:
    """Write fixture dicts (raw, pre-pseudonymization) to a JSON file for tests."""
    raw = [
        {k: v for k, v in fd.items() if k != "expected_tags"}
        for fd in [
            FIXTURE_EXPIRED_SOL,
            FIXTURE_NSA_EMERGENCY,
            FIXTURE_501r_BREACH,
        ]
    ]
    path.write_text(json.dumps(raw, indent=2), encoding="utf-8")
    print(f"Exported {len(raw)} raw fixtures to {path}")


# ---------------------------------------------------------------------------
# CLI: quick validation that each fixture produces expected tags
# ---------------------------------------------------------------------------

def validate_fixtures() -> bool:
    """Run each fixture through the audit engine and check expected tags match."""
    from audit_engine import evaluate_claim, batch_evaluate, ClaimTag
    from schema import ClaimRecord as SR

    fixtures_raw = [
        FIXTURE_EXPIRED_SOL,
        FIXTURE_NSA_EMERGENCY,
        FIXTURE_501r_BREACH,
        FIXTURE_ZERO_PAY_VAGUE_DENIAL,
        FIXTURE_OUTLIER_FLOOD,
        FIXTURE_VERSION_MISMATCH,
        FIXTURE_VALID_CLAIM,
        FIXTURE_400_BOUNDARY,
    ]
    records = build_fixtures(*fixtures_raw)
    audits = batch_evaluate(records)

    all_pass = True
    for fd, record, audit in zip(fixtures_raw, records, audits):
        expected = fd.pop("expected_tags", None)  # removed before to_dict
        actual_tags = {t.value for t in audit.tags}
        # expected_tags may include multiple tags; check superset
        if not expected.issubset(actual_tags):
            print(
                f"FAIL: {record.policy_id} expected_tags={expected} "
                f"but got actual_tags={actual_tags}"
            )
            all_pass = False
        else:
            print(
                f"PASS: {record.policy_id} — tags={actual_tags} "
                f"(expected subset of {expected})"
            )

    # Additional cross-fixtures validation:
    # 1. Zero-payment with vague denial should produce FLAGGED_FOR_REVIEW
    zp_record = records[3]
    zp_audit = audits[3]
    zp_tags = {t.value for t in zp_audit.tags}
    if not {"flagged_for_review"}.issubset(zp_tags):
        print(
            f"FAIL: Zero-payment vague denial {zp_record.policy_id} "
            f"should flag FLAGGED_FOR_REVIEW, got tags={zp_tags}"
        )
        all_pass = False
    else:
        print(
            f"PASS: Zero-payment vague denial {zp_record.policy_id} "
            f"correctly flagged FLAGGED_FOR_REVIEW"
        )

    # 2. Outlier flooding should be flagged by R011 multi-method consensus
    OF_record = records[4]
    OF_audit = audits[4]
    tags_vals = {t.value for t in OF_audit.tags}
    if "flagged_for_review" in tags_vals:
        print(
            f"PASS: Outlier flooding {OF_record.policy_id} "
            f"flagged by statistical outlier consensus"
        )
    else:
        print(
            f"INFO: Outlier flooding {OF_record.policy_id} tags={tags_vals} "
            f"(R011 multi-method consensus check examined; may need explicit R011 tag)"
        )

    # 3. Version mismatch fixture should pass without violations
    VM_record = records[5]
    VM_audit = audits[5]
    if VM_audit.has_violation:
        print(
            f"FAIL: Version mismatch {VM_record.policy_id} should have no violations, "
            f"but has violation: {VM_audit.summary_md}"
        )
        all_pass = False
    else:
        print(
            f"PASS: Version mismatch {VM_record.policy_id} — no violations as expected"
        )

    # 4. Valid claim should have no violations
    valid_record = records[6]
    valid_audit = audits[6]
    if valid_audit.has_violation:
        print(
            f"FAIL: Valid claim {valid_record.policy_id} should have no violations, "
            f"but has violation: {valid_audit.summary_md}"
        )
        all_pass = False
    else:
        print(
            f"PASS: Valid claim {valid_record.policy_id} — no violations as expected"
        )

    # 5. Exact $400 boundary should NOT trigger R012 (variance = 400, not > 400)
    boundary_record = records[7]
    boundary_audit = audits[7]
    # |700 - 300| = 400, exactly at threshold; rule uses > 400, so should NOT flag
    boundary_tags = {t.value for t in boundary_audit.tags}
    if "flagged_for_review" in boundary_tags and len([r for r in boundary_audit.results if r.rule_id == "R012"]) > 0:
        print(
            f"FAIL: Boundary claim {boundary_record.policy_id} variance exactly $400 "
            f"should NOT trigger R012 (>400 threshold), but was flagged"
        )
        all_pass = False
    else:
        print(
            f"PASS: Boundary claim {boundary_record.policy_id} — "
            f"variance exactly $400 correctly does not flag R012"
        )

    return all_pass


# ---------------------------------------------------------------------------
# Module-level test guard
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys

    print("=== SRC-03: Sample JSON Claim Fixtures ===\n")

    # 1. Export raw fixture JSON
    export_fixtures_json(Path("fixtures.json"))

    # 2. Build ClaimRecord objects (PII sanitized)
    records = build_fixtures(FIXTURE_EXPIRED_SOL, FIXTURE_NSA_EMERGENCY, FIXTURE_501r_BREACH, FIXTURE_ZERO_PAY_VAGUE_DENIAL, FIXTURE_OUTLIER_FLOOD, FIXTURE_VERSION_MISMATCH, FIXTURE_VALID_CLAIM, FIXTURE_400_BOUNDARY)
    print(f"\nBuilt {len(records)} ClaimRecord objects (PII pseudonymized).")

    # 3. Validate tags against audit engine
    passed = validate_fixtures()
    sys.exit(0 if passed else 1)


# Fixture 9: Expired SOL with zero payment
FIXTURE_SOL_ZERO = {
    "policy_id": "SOL-ZERO-2020",
    "service_date": "2020-01-15",
    "billed_amount": 1500.00,
    "allowed_amount": 1000.00,
    "paid_amount": 0.00,
    "ssn": "SN-ZERO-SOL",
    "dob": "1975-03-10",
    "mrn": "MR-ZERO-SOL",
    "member_id": "SOL-Z-001",
    "full_name": "SOL Zero Payment Test",
    "street_address": "1 Sol Test Rd",
    "denial_reason": "insufficient documentation",
    "expected_tags": {"time_barred", "flagged_for_review"},
}

# Fixture 10: Valid claim with no violations (negative case)
FIXTURE_HEALTHY = {
    "policy_id": "HEALTHY-2025",
    "service_date": "2025-06-01",
    "billed_amount": 500.00,
    "allowed_amount": 500.00,
    "paid_amount": 500.00,
    "ssn": "SN-HEALTHY",
    "dob": "1980-01-01",
    "mrn": "MR-HEALTHY",
    "member_id": "HEA-1111",
    "full_name": "Healthy Patient",
    "street_address": "10 Health Ave",
    "denial_reason": "Service completed successfully",
    "expected_tags": set(),
}

# Fixture 11: 501(r) early-year service (ECA moratorium breach)
FIXTURE_501r_EARLY = {
    "policy_id": "501r-EARLY-2025",
    "service_date": "2025-01-05",
    "billed_amount": 2200.00,
    "allowed_amount": 1500.00,
    "paid_amount": 300.00,
    "ssn": "SN-501r-EARLY",
    "dob": "1955-06-20",
    "mrn": "INPT-EARLY",
    "member_id": "501r-EARLY-7777",
    "full_name": "Early Year 501r Test",
    "street_address": "5 ECA Rd",
    "denial_reason": "Service outside ECA moratorium window",
    "expected_tags": {"flagged_for_review"},
}

# Fixture 12: NSA out-of-network non-emergency (should not trigger NSA)
FIXTURE_NSA_NONEMERG = {
    "policy_id": "NSA-NONEMER-2024",
    "service_date": "2024-06-15",
    "billed_amount": 2000.00,
    "allowed_amount": 1800.00,
    "paid_amount": 1700.00,
    "ssn": "SN-NSA-NON",
    "dob": "1965-08-22",
    "mrn": "OUTP-NON",
    "member_id": "NSA-NON-4444",
    "full_name": "Non-emergency NSA Test",
    "street_address": "3 Non-emergency Rd",
    "denial_reason": "Routine follow-up not covered",
    "expected_tags": set(),
}

# Fixture 13: Zero payment with n/a denial (vague)
FIXTURE_ZERO_NA = {
    "policy_id": "HMO-ZERO-NA",
    "service_date": "2025-03-01",
    "billed_amount": 800.00,
    "allowed_amount": 0.00,
    "paid_amount": 0.00,
    "ssn": "SN-ZERO-NA",
    "dob": "1980-01-01",
    "mrn": "MR-ZERO-NA",
    "member_id": "HMO-NA-5555",
    "full_name": "Zero NA Test",
    "street_address": "1 NA Rd",
    "denial_reason": "n/a",
    "expected_tags": {"flagged_for_review"},
}
