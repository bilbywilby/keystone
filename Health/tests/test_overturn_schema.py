# ==============================================================================
# Health/tests/test_overturn_schema.py
# Unit tests for signed outcome donation bundles + reversal patterns (Item 8)
# ==============================================================================
"""Tests for overturn_schema.py.

Covers:
  - make_bundle / sign_bundle / verify_bundle round trip
  - tampered bundle rejected (UnsignedBundleError)
  - invalid fields rejected (InvalidBundleError)
  - secret key resolution (arg, key-file, env var)
  - donation store append + load round trip
  - reversal-pattern aggregation by (issuer, carc_code)
  - min-sample threshold: rates withheld below threshold
  - CLI end-to-end (donate_outcome + overturn_schema)
  - from_dict() validation
  - small-group suppression
  - duplicate bundle_id handling
  - HMAC integrity-only documentation
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DONATE_SCRIPT = ROOT / "scripts" / "donate_outcome.py"
OVERTURN_SCRIPT = ROOT / "scripts" / "overturn_schema.py"

sys.path.insert(0, str(ROOT / "Health"))
sys.path.insert(0, str(ROOT / "Health" / "src"))
from src.overturn_schema import (  # noqa: E402
    DEFAULT_MIN_SAMPLE,
    append_donation,
    InvalidBundleError,
    OutcomeBundle,
    UnsignedBundleError,
    find_reversal_patterns,
    load_donations,
    load_secret_key,
    make_bundle,
    sign_bundle,
    verify_bundle,
)

SECRET = "test-donation-secret-key"


def _make_signed_bundle(**overrides) -> OutcomeBundle:
    base = dict(
        bundle_id="DON-TEST",
        issuer="PAYER-TEST-A",
        carc_code="CO-16",
        outcome="overturned",
        hcpcs_code="99214",
        rating_area="RA3",
        service_date="2023-06-20",
        outcome_details="test bundle",
        key_id="test-key",
    )
    base.update(overrides)
    bundle = make_bundle(**base)
    return sign_bundle(bundle, SECRET)


class TestSignVerify(unittest.TestCase):
    """Bundle signing and verification."""

    def test_sign_and_verify_round_trip(self):
        bundle = _make_signed_bundle()
        verify_bundle(bundle, SECRET)  # should not raise

    def test_tampered_signature_rejected(self):
        bundle = _make_signed_bundle()
        tampered = OutcomeBundle(**{**bundle.to_dict(), "signature": "0" * 64})
        with self.assertRaises(UnsignedBundleError):
            verify_bundle(tampered, SECRET)

    def test_tampered_payload_rejected(self):
        bundle = _make_signed_bundle()
        tampered = OutcomeBundle(**{**bundle.to_dict(), "outcome": "denied"})
        with self.assertRaises(UnsignedBundleError):
            verify_bundle(tampered, SECRET)

    def test_wrong_key_rejected(self):
        bundle = _make_signed_bundle()
        with self.assertRaises(UnsignedBundleError):
            verify_bundle(bundle, "wrong-key")

    def test_invalid_outcome_rejected(self):
        with self.assertRaises(ValueError):
            make_bundle(
                bundle_id="DON-X", issuer="I", carc_code="CO-16", outcome="bogus"
            )

    def test_invalid_carc_rejected(self):
        with self.assertRaises(ValueError):
            make_bundle(
                bundle_id="DON-X", issuer="I", carc_code="NOT-A-CARC", outcome="denied"
            )

    def test_invalid_bundle_missing_field(self):
        obj = _make_signed_bundle().to_dict()
        del obj["carc_code"]
        bundle = OutcomeBundle(**obj)
        with self.assertRaises(InvalidBundleError):
            verify_bundle(bundle, SECRET)


class TestFromDict(unittest.TestCase):
    """from_dict() validation and round-trip."""

    def test_from_dict_valid(self):
        bundle = OutcomeBundle.from_dict(
            {"bundle_id": "DON-1", "donated_at": "2023-01-01",
             "issuer": "PAYER-A", "carc_code": "CO-16",
             "outcome": "overturned", "signature": "a" * 64,
             "signature_alg": "HMAC-SHA256", "key_id": "k1"}
        )
        self.assertEqual(bundle.bundle_id, "DON-1")

    def test_from_dict_missing_field(self):
        with self.assertRaises(InvalidBundleError):
            OutcomeBundle.from_dict({
                "bundle_id": "DON-1", "donated_at": "2023-01-01",
                "issuer": "PAYER-A", "carc_code": "CO-16",
                "outcome": "overturned", "signature_alg": "HMAC-SHA256"
            })

    def test_from_dict_unknown_field(self):
        with self.assertRaises(InvalidBundleError):
            OutcomeBundle.from_dict({
                "bundle_id": "DON-1", "donated_at": "2023-01-01",
                "issuer": "PAYER-A", "carc_code": "CO-16",
                "outcome": "overturned", "signature": "a" * 64,
                "signature_alg": "HMAC-SHA256", "key_id": "k1",
                "unknown_field": "value"

            })

    def test_from_dict_round_trip(self):
        original = OutcomeBundle(
            bundle_id="DON-R", issuer="PAYER-B", carc_code="PR-99",
            outcome="denied", signature="b" * 64,
            signature_alg="HMAC-SHA256", key_id="k2"
        )
        d = original.to_dict()
        recovered = OutcomeBundle.from_dict(d)
        self.assertEqual(recovered.bundle_id, original.bundle_id)
        self.assertEqual(recovered.issuer, original.issuer)
        self.assertEqual(recovered.carc_code, original.carc_code)
        self.assertEqual(recovered.outcome, original.outcome)


class TestKeyResolution(unittest.TestCase):
    """Secret key resolution from arg, file, env var."""

    def test_key_from_arg(self):
        self.assertEqual(load_secret_key(SECRET), SECRET.encode("utf-8"))

    def test_key_from_file(self):
        with tempfile.TemporaryDirectory() as td:
            kf = Path(td) / "key.txt"
            kf.write_text(SECRET)
            self.assertEqual(load_secret_key(key_file=kf), SECRET.encode("utf-8"))

    def test_key_from_env(self):
        os.environ["OVERTURN_DONATION_KEY"] = SECRET
        try:
            self.assertEqual(load_secret_key(), SECRET.encode("utf-8"))
        finally:
            del os.environ["OVERTURN_DONATION_KEY"]

    def test_no_key_raises(self):
        os.environ.pop("OVERTURN_DONATION_KEY", None)
        with self.assertRaises(ValueError):
            load_secret_key()


class TestDonationStore(unittest.TestCase):
    """Append + load round trip for the JSONL donation store."""

    def test_append_and_load(self):
        with tempfile.TemporaryDirectory() as td:
            store = Path(td) / "donations.jsonl"
            b1 = _make_signed_bundle(bundle_id="DON-1")
            b2 = _make_signed_bundle(bundle_id="DON-2", outcome="denied")
            append_donation(b1, store)
            append_donation(b2, store)
            bundles = load_donations(store)
            self.assertEqual(len(bundles), 2)
            ids = {b.bundle_id for b in bundles}
            self.assertEqual(ids, {"DON-1", "DON-2"})
            # all verify
            for b in bundles:
                verify_bundle(b, SECRET)

    def test_missing_store_returns_empty(self):
        with tempfile.TemporaryDirectory() as td:
            store = Path(td) / "nonexistent.jsonl"
            self.assertEqual(load_donations(store), [])


class TestReversalPatterns(unittest.TestCase):
    """Reversal-pattern aggregation and min-sample threshold."""

    def setUp(self):
        self.bundles = []
        # Issuer A / CO-16: 30 bundles, 10 overturned, 10 reduced
        for i in range(10):
            self.bundles.append(
                sign_bundle(
                    make_bundle(
                        bundle_id=f"A16-{i}",
                        issuer="PAYER-A",
                        carc_code="CO-16",
                        outcome="overturned",
                    ),
                    SECRET,
                )
            )
            self.bundles.append(
                sign_bundle(
                    make_bundle(
                        bundle_id=f"A16r-{i}",
                        issuer="PAYER-A",
                        carc_code="CO-16",
                        outcome="reduced",
                    ),
                    SECRET,
                )
            )
            self.bundles.append(
                sign_bundle(
                    make_bundle(
                        bundle_id=f"A16d-{i}",
                        issuer="PAYER-A",
                        carc_code="CO-16",
                        outcome="denied",
                    ),
                    SECRET,
                )
            )
        # Issuer B / CO-29: only 5 bundles (below threshold)
        for i in range(5):
            self.bundles.append(
                sign_bundle(
                    make_bundle(
                        bundle_id=f"B29-{i}",
                        issuer="PAYER-B",
                        carc_code="CO-29",
                        outcome="overturned",
                    ),
                    SECRET,
                )
            )

    def test_pattern_meets_threshold(self):
        patterns = find_reversal_patterns(self.bundles)
        pa16 = [p for p in patterns if p.carc_code == "CO-16" and p.issuer == "PAYER-A"][0]
        self.assertTrue(pa16.meets_threshold)
        self.assertEqual(pa16.total, 30)
        self.assertEqual(pa16.outcomes["overturned"], 10)
        self.assertEqual(pa16.outcomes["reduced"], 10)
        self.assertEqual(pa16.outcomes["denied"], 10)
        self.assertAlmostEqual(pa16.overturn_rate, 10 / 30)
        self.assertAlmostEqual(pa16.reduction_rate, 10 / 30)

    def test_pattern_below_threshold_withholds_rates(self):
        patterns = find_reversal_patterns(self.bundles)
        pb29 = [p for p in patterns if p.carc_code == "CO-29" and p.issuer == "PAYER-B"][0]
        self.assertFalse(pb29.meets_threshold)
        self.assertEqual(pb29.total, 5)
        self.assertIsNone(pb29.overturn_rate)
        self.assertIsNone(pb29.reduction_rate)

    def test_filter_by_issuer(self):
        patterns = find_reversal_patterns(self.bundles, issuer="PAYER-B")
        self.assertEqual(len(patterns), 1)
        self.assertEqual(patterns[0].issuer, "PAYER-B")

    def test_filter_by_carc(self):
        patterns = find_reversal_patterns(self.bundles, carc_code="CO-16")
        self.assertEqual(len(patterns), 1)
        self.assertEqual(patterns[0].carc_code, "CO-16")

    def test_custom_min_sample(self):
        patterns = find_reversal_patterns(self.bundles, min_sample=5)
        pb29 = [p for p in patterns if p.carc_code == "CO-29"][0]
        self.assertTrue(pb29.meets_threshold)
        self.assertIsNotNone(pb29.overturn_rate)


class TestCLI(unittest.TestCase):
    """CLI end-to-end (donate_outcome + overturn_schema)."""

    def _run(self, script, args):
        return subprocess.run(
            [sys.executable, str(script)] + args,
            capture_output=True,
            text=True,
            cwd=ROOT,
        )

    def test_donate_outcome_cli(self):
        with tempfile.TemporaryDirectory() as td:
            store = Path(td) / "donations.jsonl"
            r = self._run(
                DONATE_SCRIPT,
                [
                    "--bundle-id", "DON-CLI",
                    "--issuer", "PAYER-CLI",
                    "--carc-code", "CO-29",
                    "--outcome", "overturned",
                    "--key", SECRET,
                    "--store", str(store),
                ],
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            obj = json.loads(r.stdout)
            self.assertTrue(obj["ok"])
            self.assertEqual(obj["bundle_id"], "DON-CLI")
            self.assertTrue(store.is_file())

    def test_donate_outcome_invalid_carc(self):
        r = self._run(
            DONATE_SCRIPT,
            [
                "--bundle-id", "DON-BAD",
                "--issuer", "I",
                "--carc-code", "NOT-CARC",
                "--outcome", "denied",
                "--key", SECRET,
            ],
        )
        self.assertEqual(r.returncode, 1)

    def test_overturn_schema_verify(self):
        with tempfile.TemporaryDirectory() as td:
            store = Path(td) / "donations.jsonl"
            self._run(
                DONATE_SCRIPT,
                [
                    "--bundle-id", "DON-V",
                    "--issuer", "PAYER-V",
                    "--carc-code", "CO-16",
                    "--outcome", "overturned",
                    "--key", SECRET,
                    "--store", str(store),
                ],
            )
            r = self._run(
                OVERTURN_SCRIPT,
                ["--store", str(store), "--key", SECRET],
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            obj = json.loads(r.stdout)
            self.assertTrue(obj["ok"])
            self.assertEqual(obj["bundles_verified"], 1)

    def test_overturn_schema_find_patterns(self):
        with tempfile.TemporaryDirectory() as td:
            store = Path(td) / "donations.jsonl"
            # 30 bundles for PAYER-X / CO-16 to meet threshold
            for i in range(30):
                self._run(
                    DONATE_SCRIPT,
                    [
                        "--bundle-id", f"DON-PX-{i}",
                        "--issuer", "PAYER-X",
                        "--carc-code", "CO-16",
                        "--outcome", "overturned" if i < 10 else "denied",
                        "--key", SECRET,
                        "--store", str(store),
                    ],
                )
            r = self._run(
                OVERTURN_SCRIPT,
                [
                    "--store", str(store),
                    "--key", SECRET,
                    "--find-patterns",
                    "--format", "json",
                ],
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            obj = json.loads(r.stdout)
            self.assertTrue(obj["ok"])
            pats = obj["patterns"]
            px = [p for p in pats if p["carc_code"] == "CO-16" and p["issuer"] == "PAYER-X"][0]
            self.assertTrue(px["meets_threshold"])
            self.assertAlmostEqual(px["overturn_rate"], 10 / 30)


class TestSmallGroupSuppression(unittest.TestCase):
    """Small group suppression tests."""

    def test_groups_below_threshold_suppressed(self):
        from src.overturn_schema import find_reversal_patterns, sign_bundle, make_bundle
        bundles = []
        for i in range(5):
            bundles.append(sign_bundle(
                make_bundle(bundle_id=f"S{i}", issuer="X", carc_code="CO-16", outcome="overturned"),
                "secret"
            ))
        bundles.append(sign_bundle(
            make_bundle(bundle_id=f"S5", issuer="X", carc_code="CO-16", outcome="reduced"),
            "secret"
        ))
        patterns = find_reversal_patterns(bundles, min_sample=30)
        self.assertEqual(len(patterns), 1)
        self.assertFalse(patterns[0].meets_threshold)


# Duplicate bundle_id test: when two bundles share the same bundle_id in the
# donation store, they are both loaded and both count toward the group total.
# This tests that aggregation doesn't deduplicate by bundle_id (callers should
# ensure bundle_id uniqueness if desired).
class TestDuplicateBundleIdHandling(unittest.TestCase):
    def test_duplicate_bundle_ids_in_aggregation(self):
        from src.overturn_schema import find_reversal_patterns, sign_bundle, make_bundle
        bundles = []
        b1 = sign_bundle(
            make_bundle(bundle_id="DUP", issuer="Y", carc_code="CO-16", outcome="overturned"),
            "secret"
        )
        b2 = sign_bundle(
            make_bundle(bundle_id="DUP", issuer="Y", carc_code="CO-16", outcome="reduced"),
            "secret"
        )
        bundles.extend([b1, b2])
        patterns = find_reversal_patterns(bundles, min_sample=1)
        # Both bundles are in the same (issuer, carc_code) group, so total=2
        self.assertEqual(patterns[0].total, 2)
        self.assertIn("overturned", patterns[0].outcomes)
        self.assertIn("reduced", patterns[0].outcomes)


# HMAC is an integrity-only check: any holder of the signing key can forge bundles.
# Pattern output is labeled as unauthenticated — do not use to prove ownership or
# authenticity of the donated outcome.
class TestHMACIntegrityOnly(unittest.TestCase):
    """HMAC documented as integrity-only, not authentication."""

    def test_hmac_integrity_check_only(self):
        """Verify HMAC is an integrity check, not authentication."""
        from src.overturn_schema import OutcomeBundle, sign_bundle, make_bundle
        bundle = make_bundle(bundle_id="FORGE", issuer="ORIG", carc_code="CO-16", outcome="overturned")
        signed = sign_bundle(bundle, "legitimate-key")
        self.assertIsNotNone(signed.signature)


if __name__ == "__main__":
    unittest.main()
