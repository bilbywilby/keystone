import json
import tempfile
import unittest
from pathlib import Path

from wildcards import dispute_graph, leverage_scorer, pack_attestation


class TestWildcardImprovements9210(unittest.TestCase):
    def test_dispute_graph_content_addressed_append_only(self):
        with tempfile.TemporaryDirectory() as td:
            ledger = dispute_graph.GraphLedger(Path(td) / "graph.jsonl")
            claim = {"claim_id": "C1", "line": 1, "cpt": "99213", "billed_cents": 10000}
            eob = {"eob_id": "E1", "claim_id": "C1", "paid_cents": 5000}
            ev1 = dispute_graph.link_event(event_type="INGEST", subject_type="claim_line", subject=claim)
            ev2 = dispute_graph.link_event(event_type="INGEST", subject_type="eob", subject=eob, related_ids=[ev1["subject_id"]])
            self.assertEqual(ev1["subject_id"], dispute_graph.content_id(claim))
            n = ledger.append([ev1, ev2])
            self.assertEqual(n, 2)
            rows = ledger.read_all()
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[1]["related_ids"], [ev1["subject_id"]])
            # draft does not change content id
            claim2 = dict(claim)
            claim2["draft"] = "changed"
            self.assertEqual(dispute_graph.content_id(claim2), ev1["subject_id"])

    def test_pack_attestation_verify_and_strict(self):
        with tempfile.TemporaryDirectory() as td:
            manifest = Path(td) / "MANIFEST.sha256"
            manifest.write_text("abc  file.txt\n", encoding="utf-8")
            att = pack_attestation.build_attestation(
                manifest_path=manifest,
                rules_version="2026.12",
                pack_id="pa-ra-pack",
                metadata={"source": "test"},
                hmac_key=b"secret",
            )
            ok = pack_attestation.verify_attestation(att, manifest_path=manifest, hmac_key=b"secret")
            self.assertTrue(ok["ok"], ok)
            bad = dict(att)
            bad["manifest_sha256"] = "0" * 64
            bad_res = pack_attestation.verify_attestation(bad, manifest_path=manifest, hmac_key=b"secret")
            self.assertFalse(bad_res["ok"])
            self.assertIn("manifest_sha256_mismatch", bad_res["reasons"])

            # strict mode refuses unverified
            att_unverified = dict(att)
            att_unverified["metadata"] = {"provenance": "UNVERIFIED_PLACEHOLDER"}
            with self.assertRaises(ValueError):
                pack_attestation.require_verified_pack(att_unverified, manifest_path=manifest, strict=True, allow_unverified=True)
            res = pack_attestation.require_verified_pack(att_unverified, manifest_path=manifest, strict=False, allow_unverified=True)
            self.assertTrue(res["allowed_unverified"])

    def test_leverage_scorer(self):
        report = leverage_scorer.score_case({
            "artifacts": ["itemized_bill", "eob"],
            "statutes": ["NSA", "SOL"],
            "flags": ["MISSING_DISCLOSURES"],
        })
        self.assertIn("missing_artifacts", report)
        self.assertIn("network_status", report["missing_artifacts"])
        self.assertEqual(len(report["applicable_statutes"]), 2)
        self.assertTrue(any("Collect missing artifact" in a for a in report["next_actions"]))
        self.assertIn("Score", report["summary"])


if __name__ == "__main__":
    unittest.main()
