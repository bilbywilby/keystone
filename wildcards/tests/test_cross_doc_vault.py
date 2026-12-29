import unittest

from wildcards.cross_doc_vault import build_cross_doc_disclosure_bundle, leaf_digest_hex, verify_cross_doc_linkage
from wildcards.selective_disclosure import validate_selective_disclosure_bundle


def _base():
    eob = {
        "schema": "kh.vault.cross_doc_leaf.v1", "doc_type": "EOB", "case_id_hmac": "a" * 64,
        "leaf_id": "EOB:1", "service_date": "2026-03-10", "code_system": "CPT", "code": "99214",
        "modifier_tuple": [], "provenance": "SOURCE_ATTESTED", "source_doc_sha256": "b" * 64,
        "billed_cents": 20000, "allowed_cents": 15000, "plan_paid_cents": 12000,
        "deductible_cents": 0, "coinsurance_cents": 3000, "copay_cents": 0,
        "remark_codes": [], "network_status": "IN_NETWORK",
    }
    bill = {
        "schema": "kh.vault.cross_doc_leaf.v1", "doc_type": "BILL", "case_id_hmac": "a" * 64,
        "leaf_id": "BILL:1", "service_date": "2026-03-10", "code_system": "CPT", "code": "99214",
        "modifier_tuple": [], "provenance": "SOURCE_ATTESTED", "source_doc_sha256": "c" * 64,
        "units": "1", "charge_cents": 30000, "chargemaster_ref": None, "facility_pos": "22",
    }
    eoc = {
        "schema": "kh.vault.cross_doc_leaf.v1", "doc_type": "EOC", "case_id_hmac": "a" * 64,
        "leaf_id": "EOC:1", "service_date": "2026-03-10", "code_system": "CPT", "code": "99214",
        "modifier_tuple": [], "provenance": "SOURCE_ATTESTED", "source_doc_sha256": "d" * 64,
        "rule_id": "BENEFIT_COPAY", "coinsurance_bps": 2000, "copay_cents": 0, "cap_cents": None,
        "effective_window": {"start": "2026-01-01", "end": "2026-12-31"}, "pack_or_statute_ref": "EOC-1",
    }
    link = {
        "schema": "kh.vault.cross_doc_leaf.v1", "doc_type": "DISCREPANCY_LINK", "case_id_hmac": "a" * 64,
        "leaf_id": "LINK:1", "service_date": "2026-03-10", "code_system": "CPT", "code": "99214",
        "modifier_tuple": [], "provenance": "SOURCE_ATTESTED", "source_doc_sha256": "e" * 64,
        "discrepancy": {
            "reason_code": "BILLED_EXCEEDS_ALLOWED_OR_CAP",
            "eob_leaf_hash": leaf_digest_hex(eob),
            "bill_leaf_hash": leaf_digest_hex(bill),
            "eoc_leaf_hash": leaf_digest_hex(eoc),
            "delta_cents": 15000,
            "statutory_refs": ["45_CFR_149"],
        },
    }
    return [eob, bill, eoc, link]


class TestCrossDocVault(unittest.TestCase):
    def test_valid_bundle_and_linkage(self):
        leaves = _base()
        bundle = build_cross_doc_disclosure_bundle(vault_id="vault1", leaves=leaves, disclose_indexes=[0,1,2,3])
        verified = validate_selective_disclosure_bundle(bundle)
        self.assertEqual(verified.tree_size, 4)
        linkage = verify_cross_doc_linkage(bundle)
        self.assertTrue(linkage["ok"])
        self.assertEqual(linkage["checked_links"], 1)

    def test_mutated_delta_fails(self):
        leaves = _base()
        leaves[3]["discrepancy"]["delta_cents"] = 1
        bundle = build_cross_doc_disclosure_bundle(vault_id="vault1", leaves=leaves, disclose_indexes=[0,1,2,3])
        validate_selective_disclosure_bundle(bundle)  # merkle still valid for mutated leaf
        linkage = verify_cross_doc_linkage(bundle)
        self.assertFalse(linkage["ok"])
        self.assertIn("delta_cents_mismatch", linkage["errors"])


if __name__ == "__main__":
    unittest.main()
