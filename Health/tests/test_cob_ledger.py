import json, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "Health"))
sys.path.insert(0, str(ROOT / "Health" / "src"))

from src.cob_reconcile import InvariantViolation  # noqa: E402
from src.cob_ledger import violation_record, write_violations_jsonl  # noqa: E402


class TestCobLedger(unittest.TestCase):
    def test_hash_chain_is_deterministic(self):
        v = InvariantViolation("COB_LINE_BALANCE_MISMATCH", "C1", "L1", -250, "msg")
        a = violation_record(v, prev_hash="0" * 64)
        b = violation_record(v, prev_hash="0" * 64)
        self.assertEqual(a["record_hash"], b["record_hash"])
        self.assertEqual(a["prev_hash"], "0" * 64)

    def test_write_jsonl_chains(self):
        vs = [
            InvariantViolation("COB_LINE_BALANCE_MISMATCH", "C1", "L1", -250, "m1"),
            InvariantViolation("COB_CLAIM_BALANCE_MISMATCH", "C1", None, -250, "m2"),
        ]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "out.jsonl"
            final = write_violations_jsonl(vs, str(p))
            lines = p.read_text().strip().splitlines()
            self.assertEqual(len(lines), 2)
            r0 = json.loads(lines[0])
            r1 = json.loads(lines[1])
            self.assertEqual(r1["prev_hash"], r0["record_hash"])
            self.assertEqual(final, r1["record_hash"])


if __name__ == "__main__":
    unittest.main()
