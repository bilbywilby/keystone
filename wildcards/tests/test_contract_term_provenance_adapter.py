import unittest

from wildcards.contract_term_provenance import normalize_provenance
from wildcards.wc_api import _build_unverified_contract_term_entry

VALID_SHA = "a" * 64


class ContractTermProvenanceAdapterTests(unittest.TestCase):
    def test_normalize_provenance_exported(self) -> None:
        import wildcards.contract_term_provenance as m
        self.assertIn("normalize_provenance", getattr(m, "__all__", ()))

    def test_omitted_provenance_preserves_legacy_entry_shape(self) -> None:
        entry = _build_unverified_contract_term_entry({"term_key": "out_of_network_cap"})
        self.assertEqual(entry["code"], "UNVERIFIED_CONTRACT_TERM")
        self.assertEqual(entry["term_key"], "out_of_network_cap")
        self.assertEqual(entry["status"], "unverified")
        self.assertNotIn("provenance", entry)

    def test_empty_provenance_dict_is_omitted(self) -> None:
        self.assertIsNone(normalize_provenance({}, term_key="deductible"))
        self.assertIsNone(normalize_provenance(None, term_key="deductible"))

    def test_digest_is_deterministic_and_input_key_order_invariant(self) -> None:
        first = normalize_provenance(
            {
                "source_artifact_sha256": VALID_SHA.upper(),
                "extraction_mode": "html_table_parser",
                "locator": "table:1#row:2",
            },
            term_key="coinsurance_cap",
        )
        second = normalize_provenance(
            {
                "locator": "table:1#row:2",
                "extraction_mode": "html_table_parser",
                "source_artifact_sha256": f"  {VALID_SHA}  ",
            },
            term_key="coinsurance_cap",
        )
        self.assertEqual(first, second)
        self.assertEqual(first["artifact_sha256"], VALID_SHA)
        self.assertEqual(first["source_locator"], "table:1#row:2")
        self.assertEqual(len(first["attestation_sha256"]), 64)

    def test_term_key_scopes_attestation_digest(self) -> None:
        prov = {"source_artifact_sha256": VALID_SHA, "extraction_mode": "pdf_text_layer"}
        left = normalize_provenance(prov, term_key="term_a")
        right = normalize_provenance(prov, term_key="term_b")
        self.assertNotEqual(left["attestation_sha256"], right["attestation_sha256"])

    def test_rejects_malformed_source_artifact_sha256(self) -> None:
        for bad_sha in ("abc", "g" * 64, "a" * 63, "a" * 65):
            with self.subTest(bad_sha=bad_sha):
                with self.assertRaises(ValueError):
                    normalize_provenance({"source_artifact_sha256": bad_sha}, term_key="out_of_network_cap")

    def test_rejects_unsupported_extraction_mode(self) -> None:
        with self.assertRaises(ValueError):
            normalize_provenance({"extraction_mode": "llm_guess"}, term_key="out_of_network_cap")

    def test_wc_api_entry_attaches_normalized_provenance(self) -> None:
        entry = _build_unverified_contract_term_entry(
            {
                "term_key": "prior_auth_window",
                "provenance": {
                    "source_artifact_sha256": VALID_SHA,
                    "extraction_mode": "ocr_offline",
                    "locator": "page:4#section:2",
                },
            }
        )
        self.assertEqual(entry["code"], "UNVERIFIED_CONTRACT_TERM")
        self.assertEqual(entry["provenance"]["extraction_mode"], "ocr_offline")
        self.assertEqual(entry["provenance"]["source_locator"], "page:4#section:2")
        self.assertEqual(entry["provenance"]["artifact_sha256"], VALID_SHA)
        self.assertEqual(len(entry["provenance"]["attestation_sha256"]), 64)


if __name__ == "__main__":
    unittest.main()
