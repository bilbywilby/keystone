"""Golden claim regression matrix checks (stdlib-only)."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MATRIX = ROOT / "Health" / "resources" / "golden_claim_matrix.json"


class TestGoldenClaimMatrix(unittest.TestCase):
    def test_matrix_schema_and_references(self) -> None:
        data = json.loads(MATRIX.read_text(encoding="utf-8"))
        self.assertEqual(data["resource"], "golden_claim_regression_matrix")
        self.assertTrue(data["version"])
        cases = data["cases"]
        self.assertIsInstance(cases, list)
        self.assertGreaterEqual(len(cases), 8)
        seen = set()
        for case in cases:
            cid = case["case_id"]
            self.assertNotIn(cid, seen)
            seen.add(cid)
            self.assertTrue(case["primary_code"])
            self.assertTrue(case["scenario"])
            fixture = ROOT / case["fixture"]
            self.assertTrue(fixture.exists(), f"missing fixture: {fixture}")
            # smoke-load fixture JSON
            payload = json.loads(fixture.read_text(encoding="utf-8"))
            self.assertTrue(isinstance(payload, list) and payload)
            rec = payload[0]
            self.assertIsInstance(rec, dict)
            # matrix-level cents expectations when present
            exp = case.get("expected", {})
            if "disputed_delta_cents" in exp:
                actual = rec.get("claim_summary", {}).get("disputed_delta_cents")
                self.assertEqual(actual, exp["disputed_delta_cents"], cid)
            # no float money anywhere
            def walk(x):
                if isinstance(x, float):
                    raise AssertionError(f"float found in {cid}")
                if isinstance(x, dict):
                    for v in x.values(): walk(v)
                if isinstance(x, list):
                    for v in x: walk(v)
            walk(payload)

    def test_clean_and_cob_cases_have_no_findings(self) -> None:
        data = json.loads(MATRIX.read_text(encoding="utf-8"))
        by_id = {c["case_id"]: c for c in data["cases"]}
        for cid in ("GF-CLEAN-01", "GF-COB-SEC-01"):
            case = by_id[cid]
            rec = json.loads((ROOT / case["fixture"]).read_text(encoding="utf-8"))[0]
            self.assertEqual(rec["findings"], [])
            self.assertEqual(rec["claim_summary"]["disputed_delta_cents"], 0)


if __name__ == "__main__":
    unittest.main()
