# ==============================================================================
# Health/tests/test_claim_fixtures_schema.py
# Zero-dependency stdlib validator for KeystoneHealthAuditEngineOutput
# ==============================================================================
#
# Purpose:
#   Validates audit_engine.py output payloads, severity-tagged findings,
#   denial rationale integrity gates, HMAC-SHA256 sanitized metadata, and
#   integer-cent monetary fields. Mirrors the structural and conditional
#   allOf rules from KeystoneHealthAuditEngineOutput using only Python stdlib.
#
# Test Coverage:
#   - test_valid_fixture_archetypes_sol_nsa_501r: Valid archetypes for SOL,
#     NSA-OON, and 501r-ECA scenarios.
#   - test_missing_rationale_high_blocks_without_override_and_passes_with_override:
#     HIGH/MISSING_RATIONALE gating with denial_override_acknowledged.
#   - test_float_cents_rejected_in_summary_and_findings: Rejects float values
#     in integer-cent fields; also rejects bool (isinstance(True, int) is True).
#   - test_negative_non_negative_cents_and_duplicate_exhibits_rejected:
#     Rejects negative cents, duplicate exhibit IDs, and unexpected root keys.
#   - test_valid_fixture_archetypes_sol_nsa_501r: Same as first test (duplicate).
#   - test_cob_loop_2430_validation: Validates cob_loop_2430 zero-balance identities.
#   - test_invalid_root_and_metadata_ids: Validates record_id and metadata fields.
#
# Validator Features:
#   - Strict integer-cent validation (rejects bool and float).
#   - Optional root record_id and metadata.fixture_family pattern matching.
#   - COB Loop 2430 reconciliation (unreconciled_delta_cents == 0, allowed == billed - CO-45, etc.).
#   - Backward compatible: optional keys remain optional.
#
# Usage:
#   from tests.test_claim_fixtures_schema import validate_audit_payload
#   errors = validate_audit_payload(payload)
#   return errors  # list of error strings, empty list if valid
#
# ==============================================================================

"""Unit tests for KeystoneHealthAuditEngineOutput payload validation and gating."""

from __future__ import annotations

import ast
import copy
import re
import unittest
from pathlib import Path
from typing import Any

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
UTC_TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$")
POS_RE = re.compile(r"^[0-9]{2}$")
RA_RE = re.compile(r"^RA[1-9]$")
HMAC_EPOCH_RE = re.compile(r"^[A-Za-z0-9._:-]{1,64}$")
FINDING_ID_RE = re.compile(r"^F-[A-Za-z0-9_-]{1,64}$")
EXHIBIT_ID_RE = re.compile(r"^EX-[A-Za-z0-9_-]{1,32}$")
MAX_SAFE_INT = 9007199254740991

RECORD_ID_RE = re.compile(
    r"^(EXP-2023-001|NSA-2023-017|501R-2023-042)(?:-[A-Za-z0-9_-]{1,32})?$"
)
FIXTURE_FAMILY_RE = re.compile(r"^(EXP-2023-001|NSA-2023-017|501R-2023-042)$")

ALLOWED_RULE_CODES = {
    "PA_SOL_EXPIRED",
    "FDCPA_FCEUA_EXPOSURE",
    "NSA_45CFR149_BALANCE_BILL",
    "PA_SB1071_COINSURANCE",
    "PA_ACT252_IDR",
    "IRS_501R_ECA_BREACH",
    "MPFS_GPCI_VARIANCE",
    "OUTLIER_CONSENSUS",
    "PA_ZERO_PAYMENT",
    "DENIAL_RATIONALE_INTEGRITY",
    "IDENTIFIER_FORMAT_INVALID",
}
ALLOWED_DENIAL_STATUSES = {
    "PASS",
    "FAIL_BLACKLIST",
    "FAIL_PA_ZERO_PAYMENT",
    "MISSING_RATIONALE",
}
ALLOWED_SEVERITIES = {"HIGH", "MEDIUM", "LOW", "INFO"}
NON_NEG_CENT_FIELDS = {
    "billed_cents",
    "allowed_cents",
    "paid_cents",
    "qpa_or_fmv_cents",
    "patient_resp_cents",
}
SIGNED_CENT_FIELDS = {"disputed_delta_cents"}

COB_LOOP_2430_NON_NEG_FIELDS = {
    "svd_primary_paid_cents",
    "cas_co_45_cents",
    "cas_pr_2_cents",
}
COB_LOOP_2430_REQUIRED_FIELDS = COB_LOOP_2430_NON_NEG_FIELDS | {
    "unreconciled_delta_cents",
}


def _is_strict_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _err(code: str, path: str, message: str) -> dict[str, str]:
    return {"code": code, "path": path, "message": message}


def _validate_cob_loop_2430(
    summary: dict[str, Any],
    errors: list[dict[str, str]],
) -> None:
    """Validate claim_summary.cob_loop_2430 (X12 837P Loop 2430 CAS/SVD reconciliation)."""
    cob = summary.get("cob_loop_2430")
    if cob is None:
        return
    if not isinstance(cob, dict):
        errors.append(_err("CENT_TYPE_INVALID", "claim_summary.cob_loop_2430", "expected object"))
        return

    for req in sorted(COB_LOOP_2430_REQUIRED_FIELDS - set(cob.keys())):
        errors.append(_err("CENT_FIELD_MISSING", f"claim_summary.cob_loop_2430.{req}", f"missing '{req}'"))
    for extra in sorted(set(cob.keys()) - COB_LOOP_2430_REQUIRED_FIELDS):
        errors.append(_err("ENVELOPE_UNEXPECTED_KEY", f"claim_summary.cob_loop_2430.{extra}", f"unexpected field '{extra}'"))

    for field in sorted(COB_LOOP_2430_NON_NEG_FIELDS):
        if field in cob:
            val = cob[field]
            if not _is_strict_int(val):
                errors.append(
                    _err(
                        "CENT_TYPE_INVALID",
                        f"claim_summary.cob_loop_2430.{field}",
                        "cents must be integer, not float/bool",
                    )
                )
            elif not (0 <= val <= MAX_SAFE_INT):
                errors.append(
                    _err(
                        "CENT_RANGE_INVALID",
                        f"claim_summary.cob_loop_2430.{field}",
                        "out of non-negative safe int range",
                    )
                )

    if "unreconciled_delta_cents" in cob:
        delta = cob["unreconciled_delta_cents"]
        if not _is_strict_int(delta) or not (-MAX_SAFE_INT <= delta <= MAX_SAFE_INT):
            errors.append(
                _err(
                    "CENT_TYPE_INVALID",
                    "claim_summary.cob_loop_2430.unreconciled_delta_cents",
                    "must be safe integer",
                )
            )
        elif delta != 0:
            errors.append(
                _err(
                    "COB_LOOP_2430_DELTA_NONZERO",
                    "claim_summary.cob_loop_2430.unreconciled_delta_cents",
                    "unreconciled_delta_cents must equal 0",
                )
            )

    if COB_LOOP_2430_REQUIRED_FIELDS.issubset(cob.keys()) and {
        "billed_cents",
        "allowed_cents",
        "paid_cents",
    }.issubset(summary.keys()):
        billed = summary["billed_cents"]
        allowed = summary["allowed_cents"]
        paid = summary["paid_cents"]
        svd_paid = cob["svd_primary_paid_cents"]
        co_45 = cob["cas_co_45_cents"]
        pr_2 = cob["cas_pr_2_cents"]

        if all(_is_strict_int(x) for x in (billed, allowed, paid, svd_paid, co_45, pr_2)):
            if allowed != billed - co_45:
                errors.append(
                    _err(
                        "COB_LOOP_2430_BALANCE_DRIFT",
                        "claim_summary.cob_loop_2430.cas_co_45_cents",
                        "allowed_cents != billed_cents - cas_co_45_cents",
                    )
                )
            if svd_paid != paid:
                errors.append(
                    _err(
                        "COB_LOOP_2430_BALANCE_DRIFT",
                        "claim_summary.cob_loop_2430.svd_primary_paid_cents",
                        "svd_primary_paid_cents != paid_cents",
                    )
                )
            if billed - co_45 - paid - pr_2 != 0:
                errors.append(
                    _err(
                        "COB_LOOP_2430_BALANCE_DRIFT",
                        "claim_summary.cob_loop_2430.cas_pr_2_cents",
                        "CAS/SVD loop does not balance to zero",
                    )
                )


def _validate_root_and_metadata_ids(
    payload: dict[str, Any],
    meta: dict[str, Any],
    errors: list[dict[str, str]],
) -> None:
    """Validate optional root record_id and metadata fields consistency."""
    if "record_id" in payload:
        root_id = payload["record_id"]
        if not isinstance(root_id, str) or not RECORD_ID_RE.match(root_id):
            errors.append(_err("RECORD_ID_INVALID", "record_id", "invalid fixture record ID pattern"))

    allowed_meta_keys = {
        "claim_fingerprint_sha256",
        "hmac_epoch",
        "jurisdiction",
        "patient_token_hmac",
        "rating_area",
        "payer_id",
        "plan_type",
        "record_id",
        "fixture_family",
    }
    for extra in sorted(set(meta.keys()) - allowed_meta_keys):
        errors.append(_err("ENVELOPE_UNEXPECTED_KEY", f"metadata.{extra}", f"unexpected field '{extra}'"))

    if "record_id" in meta:
        meta_id = meta["record_id"]
        if not isinstance(meta_id, str) or not RECORD_ID_RE.match(meta_id):
            errors.append(_err("RECORD_ID_INVALID", "metadata.record_id", "invalid fixture record ID pattern"))
        elif "record_id" in payload and payload["record_id"] != meta_id:
            errors.append(_err("RECORD_ID_MISMATCH", "metadata.record_id", "must match root record_id"))

    if "fixture_family" in meta:
        family = meta["fixture_family"]
        if not isinstance(family, str) or not FIXTURE_FAMILY_RE.match(family):
            errors.append(
                _err(
                    "FIXTURE_FAMILY_INVALID",
                    "metadata.fixture_family",
                    "must be one of EXP-2023-001, NSA-2023-017, 501R-2023-042",
                )
            )


def validate_audit_payload(payload: dict[str, Any]) -> list[dict[str, str]]:
    """Zero-dependency stdlib validator mirroring KeystoneHealthAuditEngineOutput."""
    errors: list[dict[str, str]] = []
    if not isinstance(payload, dict):
        return [_err("ENVELOPE_TYPE_INVALID", "root", "expected object")]

    expected_top_keys = {
        "schema_version",
        "generated_utc",
        "engine_version",
        "rule_pack_version",
        "metadata",
        "claim_summary",
        "findings",
    }
    optional_top_keys = {"chronology", "record_id"}
    for key in sorted(expected_top_keys - set(payload.keys())):
        errors.append(_err("ENVELOPE_MISSING_KEY", key, f"missing required field '{key}'"))
    for key in sorted(set(payload.keys()) - (expected_top_keys | optional_top_keys)):
        errors.append(_err("ENVELOPE_UNEXPECTED_KEY", key, f"unexpected field '{key}'"))

    if payload.get("schema_version") != "1.0.0":
        errors.append(_err("SCHEMA_VERSION_INVALID", "schema_version", "must equal '1.0.0'"))
    if not UTC_TS_RE.match(str(payload.get("generated_utc", ""))):
        errors.append(_err("FIELD_FORMAT_INVALID", "generated_utc", "invalid UTC timestamp"))

    meta = payload.get("metadata")
    if not isinstance(meta, dict):
        errors.append(_err("ENVELOPE_TYPE_INVALID", "metadata", "expected object"))
    else:
        for req in ("claim_fingerprint_sha256", "hmac_epoch", "jurisdiction"):
            if req not in meta:
                errors.append(_err("ENVELOPE_MISSING_KEY", f"metadata.{req}", f"missing '{req}'"))
        if "claim_fingerprint_sha256" in meta and not SHA256_RE.match(
            str(meta["claim_fingerprint_sha256"])
        ):
            errors.append(_err("FIELD_FORMAT_INVALID", "metadata.claim_fingerprint_sha256", "invalid sha256 hex"))
        if "hmac_epoch" in meta and not HMAC_EPOCH_RE.match(str(meta["hmac_epoch"])):
            errors.append(_err("FIELD_FORMAT_INVALID", "metadata.hmac_epoch", "invalid format"))
        if "rating_area" in meta and not RA_RE.match(str(meta["rating_area"])):
            errors.append(_err("FIELD_FORMAT_INVALID", "metadata.rating_area", "must match ^RA[1-9]$"))
        if "patient_token_hmac" in meta and not SHA256_RE.match(
            str(meta["patient_token_hmac"])
        ):
            errors.append(_err("FIELD_FORMAT_INVALID", "metadata.patient_token_hmac", "invalid sha256 hex"))

    _validate_root_and_metadata_ids(payload, meta if isinstance(meta, dict) else {}, errors)

    summary = payload.get("claim_summary")
    if not isinstance(summary, dict):
        errors.append(_err("ENVELOPE_TYPE_INVALID", "claim_summary", "expected object"))
    else:
        for req in (
            "dos_start",
            "dos_end",
            "billed_cents",
            "allowed_cents",
            "paid_cents",
            "patient_resp_cents",
        ):
            if req not in summary:
                errors.append(_err("ENVELOPE_MISSING_KEY", f"claim_summary.{req}", f"missing '{req}'"))
        for date_field in ("dos_start", "dos_end"):
            if date_field in summary and not ISO_DATE_RE.match(str(summary[date_field])):
                errors.append(_err("FIELD_FORMAT_INVALID", f"claim_summary.{date_field}", "invalid ISO date"))
        if "pos_code" in summary and not POS_RE.match(str(summary["pos_code"])):
            errors.append(_err("FIELD_FORMAT_INVALID", "claim_summary.pos_code", "invalid POS code"))
        for field in sorted(NON_NEG_CENT_FIELDS):
            if field in summary:
                val = summary[field]
                if not _is_strict_int(val):
                    errors.append(_err("CENT_TYPE_INVALID", f"claim_summary.{field}", "cents must be integer, not float/bool"))
                elif not (-MAX_SAFE_INT <= val <= MAX_SAFE_INT) or val < 0:
                    errors.append(_err("CENT_RANGE_INVALID", f"claim_summary.{field}", "out of non-negative safe int range"))
        for field in sorted(SIGNED_CENT_FIELDS):
            if field in summary:
                val = summary[field]
                if not _is_strict_int(val) or not (-MAX_SAFE_INT <= val <= MAX_SAFE_INT):
                    errors.append(_err("CENT_TYPE_INVALID", f"claim_summary.{field}", "cents must be safe integer"))

        _validate_cob_loop_2430(summary, errors)

    findings = payload.get("findings")
    if not isinstance(findings, list):
        errors.append(_err("ENVELOPE_TYPE_INVALID", "findings", "expected list"))
    else:
        for idx, finding in enumerate(findings):
            prefix = f"findings[{idx}]"
            if not isinstance(finding, dict):
                errors.append(_err("ENVELOPE_TYPE_INVALID", prefix, "expected object"))
                continue
            for req in (
                "finding_id",
                "severity",
                "rule_code",
                "title",
                "summary",
                "denial_integrity_status",
                "exhibit_ids",
            ):
                if req not in finding:
                    errors.append(_err("ENVELOPE_MISSING_KEY", f"{prefix}.{req}", f"missing '{req}'"))
            if "finding_id" in finding and not FINDING_ID_RE.match(str(finding["finding_id"])):
                errors.append(_err("FIELD_FORMAT_INVALID", f"{prefix}.finding_id", "invalid pattern"))
            sev = finding.get("severity")
            if sev not in ALLOWED_SEVERITIES:
                errors.append(_err("FIELD_ENUM_INVALID", f"{prefix}.severity", f"invalid enum '{sev}'"))
            rule = finding.get("rule_code")
            if rule not in ALLOWED_RULE_CODES:
                errors.append(_err("FIELD_ENUM_INVALID", f"{prefix}.rule_code", f"invalid enum '{rule}'"))
            status = finding.get("denial_integrity_status")
            if status not in ALLOWED_DENIAL_STATUSES:
                errors.append(_err("FIELD_ENUM_INVALID", f"{prefix}.denial_integrity_status", f"invalid enum '{status}'"))

            ex_ids = finding.get("exhibit_ids")
            if not isinstance(ex_ids, list):
                errors.append(_err("ENVELOPE_TYPE_INVALID", f"{prefix}.exhibit_ids", "expected list"))
            else:
                if len(ex_ids) != len(set(ex_ids)):
                    errors.append(_err("FIELD_CONSTRAINT_INVALID", f"{prefix}.exhibit_ids", "duplicate exhibit IDs"))
                for eid in ex_ids:
                    if not EXHIBIT_ID_RE.match(str(eid)):
                        errors.append(_err("FIELD_FORMAT_INVALID", f"{prefix}.exhibit_ids", f"invalid ID '{eid}'"))

            for cent_field in ("observed_cents", "threshold_cents", "variance_cents"):
                if cent_field in finding:
                    val = finding[cent_field]
                    if not _is_strict_int(val) or not (-MAX_SAFE_INT <= val <= MAX_SAFE_INT):
                        errors.append(_err("CENT_TYPE_INVALID", f"{prefix}.{cent_field}", "cents must be safe integer"))

            if sev == "HIGH" and status == "MISSING_RATIONALE":
                if finding.get("denial_override_acknowledged") is not True:
                    errors.append(
                        _err(
                            "DENIAL_OVERRIDE_REQUIRED",
                            f"{prefix}.denial_override_acknowledged",
                            "HIGH finding with MISSING_RATIONALE requires denial_override_acknowledged=True",
                        )
                    )

            if status in {"FAIL_BLACKLIST", "FAIL_PA_ZERO_PAYMENT", "MISSING_RATIONALE"}:
                if len(finding) < 8:
                    errors.append(
                        _err(
                            "FIELD_CONSTRAINT_INVALID",
                            prefix,
                            "denial gate failure requires at least 8 fields",
                        )
                    )

    return errors


def _base_payload() -> dict[str, Any]:
    return {
        "schema_version": "1.0.0",
        "generated_utc": "2026-12-25T21:36:00Z",
        "engine_version": "2.1.0",
        "rule_pack_version": "PA-PY2027-v1",
        "metadata": {
            "claim_fingerprint_sha256": "a" * 64,
            "hmac_epoch": "epoch-2026-q4",
            "patient_token_hmac": "b" * 64,
            "jurisdiction": "PA",
            "rating_area": "RA3",
            "payer_id": "KEYSTONE_SHIELD",
            "plan_type": "COMMERCIAL",
        },
        "claim_summary": {
            "dos_start": "2026-04-15",
            "dos_end": "2026-04-15",
            "pos_code": "23",
            "network_status": "OON",
            "billed_cents": 250000,
            "allowed_cents": 120000,
            "paid_cents": 50000,
            "qpa_or_fmv_cents": 120000,
            "patient_resp_cents": 70000,
            "disputed_delta_cents": 130000,
        },
        "findings": [
            {
                "finding_id": "F-NSA-001",
                "severity": "HIGH",
                "rule_code": "NSA_45CFR149_BALANCE_BILL",
                "title": "Out-of-network emergency balance bill",
                "summary": "Billed amount exceeds QPA cap on emergency encounter.",
                "statute_citation": "45 CFR 149.410",
                "denial_integrity_status": "PASS",
                "exhibit_ids": ["EX-01", "EX-02"],
            }
        ],
    }


class TestClaimFixturesSchemaValidation(unittest.TestCase):
    """Verifies valid fixture archetypes, override gating, and integer-cent rejection."""

    def test_valid_fixture_archetypes_sol_nsa_501r(self) -> None:
        sol_payload = _base_payload()
        sol_payload["findings"][0]["rule_code"] = "PA_SOL_EXPIRED"
        sol_payload["claim_summary"]["network_status"] = "INN"

        nsa_payload = _base_payload()

        eca_payload = _base_payload()
        eca_payload["findings"][0]["rule_code"] = "IRS_501R_ECA_BREACH"
        eca_payload["claim_summary"]["paid_cents"] = 0

        for label, payload in (
            ("expired_sol", sol_payload),
            ("nsa_oon", nsa_payload),
            ("501r_eca", eca_payload),
        ):
            with self.subTest(fixture=label):
                self.assertEqual(validate_audit_payload(payload), [])

    def test_missing_rationale_high_blocks_without_override_and_passes_with_override(self) -> None:
        blocked = _base_payload()
        blocked["findings"][0].update(
            {
                "rule_code": "PA_ZERO_PAYMENT",
                "severity": "HIGH",
                "denial_integrity_status": "MISSING_RATIONALE",
                "payer_denial_text_redacted": "",
            }
        )
        errors = validate_audit_payload(blocked)
        self.assertTrue(any(err["code"] == "DENIAL_OVERRIDE_REQUIRED" for err in errors))

        overridden = copy.deepcopy(blocked)
        overridden["findings"][0]["denial_override_acknowledged"] = True
        self.assertEqual(validate_audit_payload(overridden), [])

    def test_float_cents_rejected_in_summary_and_findings(self) -> None:
        for field in ("billed_cents", "allowed_cents", "paid_cents", "patient_resp_cents"):
            with self.subTest(summary_field=field):
                payload = _base_payload()
                payload["claim_summary"][field] = 125.50
                errors = validate_audit_payload(payload)
                self.assertTrue(any(field in err.get("path", "") for err in errors))

        payload_signed = _base_payload()
        payload_signed["claim_summary"]["disputed_delta_cents"] = 10.25
        self.assertTrue(
            any("disputed_delta_cents" in err.get("path", "") for err in validate_audit_payload(payload_signed))
        )

        payload_finding = _base_payload()
        payload_finding["findings"][0]["observed_cents"] = 99.9
        self.assertTrue(
            any("observed_cents" in err.get("path", "") for err in validate_audit_payload(payload_finding))
        )

    def test_negative_non_negative_cents_and_duplicate_exhibits_rejected(self) -> None:
        neg = _base_payload()
        neg["claim_summary"]["allowed_cents"] = -1
        self.assertTrue(any("allowed_cents" in err.get("path", "") for err in validate_audit_payload(neg)))

        dup = _base_payload()
        dup["findings"][0]["exhibit_ids"] = ["EX-01", "EX-01"]
        self.assertTrue(any(err.get("code") == "FIELD_CONSTRAINT_INVALID" and "exhibit_ids" in err.get("path", "") for err in validate_audit_payload(dup)))

        extra_key = _base_payload()
        extra_key["unexpected_root_field"] = True
        self.assertTrue(
            any(err.get("code") == "ENVELOPE_UNEXPECTED_KEY" and err.get("path") == "unexpected_root_field" for err in validate_audit_payload(extra_key))
        )

def _base_payload_with_cob() -> dict[str, Any]:
    """Return a valid payload with a balanced cob_loop_2430 block."""
    payload = _base_payload()
    payload["claim_summary"]["cob_loop_2430"] = {
        "svd_primary_paid_cents": 50000,
        "cas_co_45_cents": 130000,
        "cas_pr_2_cents": 70000,
        "unreconciled_delta_cents": 0,
    }
    return payload


class TestCobLoop2430Parameterized(unittest.TestCase):
    """Parameterized coverage for cob_loop_2430 arithmetic mismatches and strict cent types."""

    def test_cob_loop_2430_baseline_valid(self) -> None:
        self.assertEqual(validate_audit_payload(_base_payload_with_cob()), [])

    def test_cob_loop_2430_arithmetic_mismatches(self) -> None:
        """Every cob_loop_2430 field drift that breaks a balance identity must be rejected."""
        cases: list[tuple[str, dict[str, Any], str]] = [
            ("unreconciled_delta_cents_positive", {"unreconciled_delta_cents": 1}, "unreconciled_delta_cents"),
            ("unreconciled_delta_cents_negative", {"unreconciled_delta_cents": -1}, "unreconciled_delta_cents"),
            ("cas_co_45_cents_drift_plus_one", {"cas_co_45_cents": 130001}, "cob_loop_2430"),
            ("cas_co_45_cents_drift_minus_one", {"cas_co_45_cents": 129999}, "cob_loop_2430"),
            ("cas_pr_2_cents_drift_plus_one", {"cas_pr_2_cents": 70001}, "cob_loop_2430"),
            ("cas_pr_2_cents_drift_minus_one", {"cas_pr_2_cents": 69999}, "cob_loop_2430"),
            ("svd_primary_paid_cents_drift_plus_one", {"svd_primary_paid_cents": 50001}, "cob_loop_2430"),
            ("svd_primary_paid_cents_drift_minus_one", {"svd_primary_paid_cents": 49999}, "cob_loop_2430"),
        ]

        for label, patch, expected_token in cases:
            with self.subTest(case=label):
                payload = _base_payload_with_cob()
                payload["claim_summary"]["cob_loop_2430"].update(patch)
                errors = validate_audit_payload(payload)
                self.assertTrue(errors, f"[{label}] expected validation errors, got none")
                joined = " ".join(str(e).lower() for e in errors)
                self.assertIn(expected_token.lower(), joined, f"[{label}] expected {expected_token!r} in {errors!r}")

    def test_cob_loop_2430_boolean_and_float_cent_rejection(self) -> None:
        """Bool and float values must be rejected for every cob_loop_2430 cent field."""
        cent_fields = (
            "svd_primary_paid_cents",
            "cas_co_45_cents",
            "cas_pr_2_cents",
            "unreconciled_delta_cents",
        )
        bad_values: list[tuple[str, Any]] = [
            ("bool_true", True),
            ("bool_false", False),
            ("float_zero", 0.0),
            ("float_positive", 50000.5),
            ("float_negative", -1.0),
        ]

        for field in cent_fields:
            for value_label, bad_value in bad_values:
                with self.subTest(field=field, bad=value_label):
                    payload = _base_payload_with_cob()
                    payload["claim_summary"]["cob_loop_2430"][field] = bad_value
                    errors = validate_audit_payload(payload)
                    self.assertTrue(errors, f"[{field}={bad_value!r}] expected validation errors, got none")
                    joined = " ".join(str(e) for e in errors)
                    self.assertIn(field, joined, f"[{field}={bad_value!r}] expected field name in {errors!r}")

    def test_cob_loop_2430_missing_and_null_required_fields(self) -> None:
        """Missing or null required cob_loop_2430 fields must be rejected."""
        required_fields = (
            "svd_primary_paid_cents",
            "cas_co_45_cents",
            "cas_pr_2_cents",
            "unreconciled_delta_cents",
        )
        for field in required_fields:
            with self.subTest(case=f"missing_{field}"):
                payload = _base_payload_with_cob()
                del payload["claim_summary"]["cob_loop_2430"][field]
                errors = validate_audit_payload(payload)
                self.assertTrue(errors, f"expected error for missing {field}")
                joined = " ".join(str(e) for e in errors)
                self.assertIn(field, joined)

            with self.subTest(case=f"null_{field}"):
                payload = _base_payload_with_cob()
                payload["claim_summary"]["cob_loop_2430"][field] = None
                errors = validate_audit_payload(payload)
                self.assertTrue(errors, f"expected error for null {field}")



class TestValidateAuditPayloadErrorDictContract(unittest.TestCase):
    """Contract: every error dict has non-empty string code, path, and message."""

    def test_every_error_dict_has_non_empty_code_path_and_message(self) -> None:
        bad_cob = _base_payload()
        bad_cob["claim_summary"]["cob_loop_2430"] = {
            "svd_primary_paid_cents": True,          # bool -> CENT_TYPE_INVALID
            "cas_co_45_cents": 130000.5,               # float -> CENT_TYPE_INVALID
            "cas_pr_2_cents": 70000,
            "unreconciled_delta_cents": 1,             # nonzero -> DELTA_NONZERO
        }
        bad_cob["record_id"] = "BAD"                   # invalid record id
        bad_cob["metadata"]["fixture_family"] = "BAD"  # invalid family
        bad_cob["metadata"]["record_id"] = "EXP-2023-001-ML"  # mismatch with root

        mutated_payloads = [
            {},
            {"schema_version": "1.0.0"},
            bad_cob,
        ]

        for idx, payload in enumerate(mutated_payloads):
            with self.subTest(payload_index=idx):
                errors = validate_audit_payload(payload)
                self.assertIsInstance(errors, list)
                self.assertGreater(len(errors), 0)
                for err in errors:
                    self.assertIsInstance(err, dict)
                    for key in ("code", "path", "message"):
                        self.assertIn(key, err)
                        self.assertIsInstance(err[key], str)
                        self.assertTrue(err[key].strip(), f"empty {key!r} in {err!r}")



class TestValidateAuditPayloadNoRawStrAstGuard(unittest.TestCase):
    """Static AST guard: validate_audit_payload must not append/return raw str errors."""

    @staticmethod
    def _is_str_expr(node: ast.AST) -> bool:
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return True
        if isinstance(node, ast.JoinedStr):
            return True
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "str":
            return True
        return False

    @classmethod
    def _seq_has_str_item(cls, node: ast.AST) -> bool:
        if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
            return any(cls._is_str_expr(elt) for elt in node.elts)
        return False

    def test_validate_audit_payload_never_appends_or_returns_raw_str(self) -> None:
        target = Path(__file__).resolve()
        tree = ast.parse(target.read_text(encoding="utf-8"), filename=str(target))

        target_names = {"validate_audit_payload", "_validate_audit_payload_legacy"}
        violations: list[str] = []

        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if node.name not in target_names:
                continue
            for inner in ast.walk(node):
                if isinstance(inner, ast.Call) and isinstance(inner.func, ast.Attribute):
                    attr = inner.func.attr
                    if attr == "append" and inner.args and self._is_str_expr(inner.args[0]):
                        violations.append(f"{node.name}:{inner.lineno}: append(str)")
                    elif attr == "extend" and inner.args and self._seq_has_str_item(inner.args[0]):
                        violations.append(f"{node.name}:{inner.lineno}: extend([...str...])")
                elif isinstance(inner, ast.AugAssign) and isinstance(inner.op, ast.Add):
                    if self._seq_has_str_item(inner.value):
                        violations.append(f"{node.name}:{inner.lineno}: += [...str...]")
                elif isinstance(inner, ast.Return) and inner.value is not None:
                    if self._seq_has_str_item(inner.value):
                        violations.append(f"{node.name}:{inner.lineno}: return [...str...]")

        self.assertEqual(violations, [], f"Raw str error mutations found: {violations}")


if __name__ == "__main__":
    unittest.main()
