import copy
import unittest

from wildcards.cross_doc_vault import build_cross_doc_disclosure_bundle, leaf_digest_hex, validate_cross_doc_leaf, verify_cross_doc_linkage
from wildcards.selective_disclosure import validate_selective_disclosure_bundle


def _make_leaves():
    eob = {
        "schema": "kh.vault.cross_doc_leaf.v1", "doc_type": "EOB", "case_id_hmac": "case_hmac_01",
        "leaf_id": "EOB:99214:1", "service_date": "2026-03-10", "code_system": "CPT", "code": "99214",
        "modifier_tuple": [], "provenance": "SOURCE_ATTESTED", "source_doc_sha256": "a" * 64,
        "billed_cents": 30000, "allowed_cents": 15500, "plan_paid_cents": 12400,
        "deductible_cents": 0, "coinsurance_cents": 3100, "copay_cents": 0,
        "remark_codes": ["CO-45"], "network_status": "IN_NETWORK",
    }
    bill = {
        "schema": "kh.vault.cross_doc_leaf.v1", "doc_type": "BILL", "case_id_hmac": "case_hmac_01",
        "leaf_id": "BILL:99214:1", "service_date": "2026-03-10", "code_system": "CPT", "code": "99214",
        "modifier_tuple": [], "provenance": "SOURCE_ATTESTED", "source_doc_sha256": "b" * 64,
        "units": "1", "charge_cents": 30000, "chargemaster_ref": "CDM-99214", "facility_pos": "22",
    }
    eoc = {
        "schema": "kh.vault.cross_doc_leaf.v1", "doc_type": "EOC", "case_id_hmac": "case_hmac_01",
        "leaf_id": "EOC:99214:1", "service_date": "2026-03-10", "code_system": "PLAN_RULE", "code": "99214",
        "modifier_tuple": [], "provenance": "PACK_VERIFIED", "source_doc_sha256": "c" * 64,
        "rule_id": "BENEFIT_COINSURANCE", "coinsurance_bps": 2000, "copay_cents": 0, "cap_cents": None,
        "effective_window": {"start": "2026-01-01", "end": "2026-12-31"}, "pack_or_statute_ref": "PA_2026_EOC",
    }
    link = {
        "schema": "kh.vault.cross_doc_leaf.v1", "doc_type": "DISCREPANCY_LINK", "case_id_hmac": "case_hmac_01",
        "leaf_id": "LINK:99214:2026-03-10", "service_date": "2026-03-10", "code_system": "CPT", "code": "99214",
        "modifier_tuple": [], "provenance": "SOURCE_ATTESTED", "source_doc_sha256": "d" * 64,
        "discrepancy": {
            "reason_code": "BILLED_EXCEEDS_ALLOWED",
            "eob_leaf_hash": leaf_digest_hex(eob),
            "bill_leaf_hash": leaf_digest_hex(bill),
            "eoc_leaf_hash": leaf_digest_hex(eoc),
            "delta_cents": 14500,
            "statutory_refs": ["45_CFR_149"],
        },
    }
    return [eob, bill, eoc, link]


class TestCrossDocDisclosureVerification(unittest.TestCase):
    def test_valid_four_leaf_discrepancy_bundle_passes(self) -> None:
        leaves = _make_leaves()
        bundle = build_cross_doc_disclosure_bundle(vault_id="v1", leaves=leaves, disclose_indexes=[0,1,2,3])
        verified = validate_selective_disclosure_bundle(bundle)
        self.assertEqual(verified.tree_size, 4)
        linkage = verify_cross_doc_linkage(bundle)
        self.assertTrue(linkage["ok"])
        self.assertEqual(linkage["checked_links"], 1)

    def test_mutated_bill_charge_breaks_merkle_root(self) -> None:
        leaves = _make_leaves()
        bundle = build_cross_doc_disclosure_bundle(vault_id="v1", leaves=leaves, disclose_indexes=[0,1,2,3])
        # mutate disclosed leaf after building
        for d in bundle["disclosures"]:
            if d["leaf"].get("doc_type") == "BILL":
                d["leaf"]["charge_cents"] = 99900
        with self.assertRaises(Exception):
            validate_selective_disclosure_bundle(bundle)

    def test_forged_link_eob_hash_fails_binding(self) -> None:
        leaves = _make_leaves()
        forged_eob = copy.deepcopy(leaves[0])
        forged_eob["allowed_cents"] = 20000
        leaves[3]["discrepancy"]["eob_leaf_hash"] = leaf_digest_hex(forged_eob)
        # rebuild so merkle is internally consistent but linkage is wrong
        bundle = build_cross_doc_disclosure_bundle(vault_id="v1", leaves=leaves, disclose_indexes=[0,1,2,3])
        validate_selective_disclosure_bundle(bundle)
        linkage = verify_cross_doc_linkage(bundle)
        self.assertFalse(linkage["ok"])
        self.assertIn("missing_eob_leaf_for_link", linkage["errors"])

    def test_mismatched_service_date_across_linked_leaves(self) -> None:
        leaves = _make_leaves()
        leaves[1]["service_date"] = "2026-03-11"  # BILL differs
        # recompute link hashes after bill change
        leaves[3]["discrepancy"]["bill_leaf_hash"] = leaf_digest_hex(leaves[1])
        leaves[3]["discrepancy"]["delta_cents"] = leaves[1]["charge_cents"] - leaves[0]["allowed_cents"]
        bundle = build_cross_doc_disclosure_bundle(vault_id="v1", leaves=leaves, disclose_indexes=[0,1,2,3])
        validate_selective_disclosure_bundle(bundle)
        linkage = verify_cross_doc_linkage(bundle)
        self.assertFalse(linkage["ok"])
        self.assertTrue(any("service_date" in e for e in linkage["errors"]))

    def test_arithmetic_delta_mismatch_fails_closed(self) -> None:
        leaves = _make_leaves()
        leaves[3]["discrepancy"]["delta_cents"] = 10000
        bundle = build_cross_doc_disclosure_bundle(vault_id="v1", leaves=leaves, disclose_indexes=[0,1,2,3])
        validate_selective_disclosure_bundle(bundle)
        linkage = verify_cross_doc_linkage(bundle)
        self.assertFalse(linkage["ok"])
        self.assertIn("delta_cents_mismatch", linkage["errors"])

    def test_float_and_negative_cents_rejected(self) -> None:
        bad = _make_leaves()[0]
        bad["allowed_cents"] = 155.0
        with self.assertRaises(Exception):
            validate_cross_doc_leaf(bad)
        bad2 = _make_leaves()[3]
        bad2["discrepancy"]["delta_cents"] = -50
        with self.assertRaises(Exception):
            validate_cross_doc_leaf(bad2)


if __name__ == "__main__":
    unittest.main()
