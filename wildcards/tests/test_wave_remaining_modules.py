import tempfile
import unittest
from pathlib import Path

from wildcards import disclosure_control, evidence_vault, lease_coordinator, statute_precedence


class TestRemainingModules(unittest.TestCase):
    def test_statute_precedence_resolver(self):
        rules = statute_precedence.default_pa_federal_rules()
        r = statute_precedence.resolve_rules(rules, topic="balance_billing", on_date="2026-01-01")
        self.assertEqual(r["winner"], "NSA_OON_EMERGENCY")
        self.assertTrue(r["review_required"])
        self.assertTrue(r["trace"])

    def test_lease_coordinator_fencing(self):
        with tempfile.TemporaryDirectory() as td:
            lc = lease_coordinator.LeaseCoordinator(Path(td) / "leases.json")
            a = lc.claim("job1", "worker-a", ttl_seconds=100, now=1000.0)
            self.assertTrue(a["ok"])
            b = lc.claim("job1", "worker-b", ttl_seconds=100, now=1001.0)
            self.assertFalse(b["ok"])
            self.assertEqual(b["reason"], "LEASED_BY_OTHER")
            stale = lc.ack("job1", "worker-a", fencing_token=a["lease"]["fencing_token"], now=1200.0)
            self.assertFalse(stale["ok"])
            self.assertEqual(stale["reason"], "LEASE_EXPIRED")
            # reclaim and re-claim (already marked expired by ack)
            reclaimed = lc.reclaim_expired(now=1201.0)
            self.assertEqual(reclaimed, [])
            c = lc.claim("job1", "worker-b", ttl_seconds=100, now=1202.0)
            self.assertTrue(c["ok"])
            ok = lc.ack("job1", "worker-b", fencing_token=c["lease"]["fencing_token"], now=1203.0)
            self.assertTrue(ok["ok"])

    def test_evidence_vault_selective_disclosure(self):
        recs = [{"claim_id": "C1", "patient_name": "Jane Doe", "ssn": "123-45-6789"}]
        bundle = evidence_vault.build_disclosure_bundle(recs, salt=b"s", recipient="regulator", include_raw=False)
        self.assertEqual(bundle["count"], 1)
        item = bundle["items"][0]
        self.assertTrue(item["redacted"])
        self.assertNotIn("Jane", str(item["record"]))
        self.assertNotIn("123-45-6789", str(item["record"]))
        self.assertTrue(item["source_sha256"])

    def test_disclosure_control(self):
        out = disclosure_control.suppress_small_cells([{"ra": "RA1", "count": 3}, {"ra": "RA2", "count": 20}], k=11)
        self.assertEqual(out["suppressed_rows"], 1)
        self.assertEqual(out["rows"][0]["count"], "<k")
        lint = disclosure_control.lint_legal_language("This provider committed fraud and lied.")
        self.assertFalse(lint["ok"])
        self.assertGreaterEqual(len(lint["findings"]), 1)
        ok = disclosure_control.lint_legal_language("Billing shows an inconsistency requiring review.")
        self.assertTrue(ok["ok"])


if __name__ == "__main__":
    unittest.main()
