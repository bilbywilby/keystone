import unittest

from wildcards.contract_term_flags import collect_bridge_contract_term_flags, make_term_flag
from wildcards.contract_term_provenance import ProvenanceAttestation, attach_provenance, provenance_digest


class TestContractTermProvenance(unittest.TestCase):
    def test_unset_provenance_keeps_legacy_shape(self):
        entry = make_term_flag("citations", "Missing citations", citation="45 C.F.R. Part 149", reason_key="wc.missing_citations")
        self.assertNotIn("provenance", entry)
        self.assertEqual(attach_provenance(entry, None), entry)
        self.assertEqual(provenance_digest(entry), provenance_digest(dict(entry)))

    def test_normalizes_and_validates(self):
        att = ProvenanceAttestation(artifact_sha256="A" * 64, extraction_mode="ocr_offline", source_locator="  page  2  ")
        d = att.to_dict()
        self.assertEqual(d["artifact_sha256"], "a" * 64)
        self.assertEqual(d["source_locator"], "page 2")
        with self.assertRaises(ValueError):
            ProvenanceAttestation(artifact_sha256="xyz").to_dict()
        with self.assertRaises(ValueError):
            ProvenanceAttestation(extraction_mode="bad").to_dict()

    def test_digest_deterministic_for_key_order(self):
        a = {"code": "UNVERIFIED_CONTRACT_TERM", "field": "citations", "provenance": {"extraction_mode": "manual_entry", "artifact_sha256": "b" * 64}}
        b = {"provenance": {"artifact_sha256": "b" * 64, "extraction_mode": "manual_entry"}, "field": "citations", "code": "UNVERIFIED_CONTRACT_TERM"}
        self.assertEqual(provenance_digest(a), provenance_digest(b))

    def test_bridge_flags_can_carry_provenance(self):
        flags = collect_bridge_contract_term_flags("dispute_packet_build", {"provenance": {"artifact_sha256": "c" * 64, "extraction_mode": "pdf_text"}})
        self.assertTrue(flags)
        self.assertTrue(all("provenance" in f for f in flags))
        self.assertEqual(flags[0]["provenance"]["artifact_sha256"], "c" * 64)

    def test_aliases_and_locator_guard(self):
        flags = collect_bridge_contract_term_flags("bridge_sol_clock", {"provenance": {"source_artifact_sha256": "D" * 64, "extraction_mode": "api_snapshot", "locator": "page:3#clause:12a"}})
        self.assertEqual(flags[0]["provenance"]["artifact_sha256"], "d" * 64)
        self.assertEqual(flags[0]["provenance"]["source_locator"], "page:3#clause:12a")
        with self.assertRaises(ValueError):
            collect_bridge_contract_term_flags("bridge_sol_clock", {"provenance": {"source_locator": "/tmp/secret.txt"}})
        with self.assertRaises(ValueError):
            collect_bridge_contract_term_flags("bridge_sol_clock", {"provenance": {"artifact_sha256": "e" * 64, "unknown": "x"}})


if __name__ == "__main__":
    unittest.main()
