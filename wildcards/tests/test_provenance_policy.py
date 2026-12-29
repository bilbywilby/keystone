import json
import tempfile
import unittest
from pathlib import Path

from wildcards.provenance_gate import load_provenance_policy, verified_mode_violations


class TestProvenancePolicy(unittest.TestCase):
    def test_policy_rejects_unapproved_prefix(self):
        policy = {"schema_version": "1.0", "allowed_provenance_prefixes": ["VERIFIED_PACK:"], "required_provenance_fields": ["provenance"]}
        report = {"checks": {"x": {"provenance": "RANDOM_SOURCE"}}}
        v = verified_mode_violations(report, policy=policy)
        self.assertTrue(any(x["reason"] == "PROVENANCE_NOT_ALLOWED" for x in v))

    def test_policy_accepts_allowed_prefix(self):
        policy = {"schema_version": "1.0", "allowed_provenance_prefixes": ["VERIFIED_PACK:"]}
        report = {"checks": {"x": {"provenance": "VERIFIED_PACK:2026-01"}}}
        self.assertEqual(verified_mode_violations(report, policy=policy), [])


if __name__ == "__main__":
    unittest.main()
