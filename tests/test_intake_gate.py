import json, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class IntakeGateTests(unittest.TestCase):
    def test_jsonl_quarantine_invalid_line(self):
        out = Path(self._tmp("intake_jsonl"))
        p = subprocess.run([sys.executable, str(ROOT/"scripts/intake_gate.py"), "ingest", str(ROOT/"examples/adversarial/claims_malformed.jsonl"), "--out", str(out)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        m = json.loads((out/"manifest.json").read_text())
        self.assertFalse(m["ok"])
        self.assertGreaterEqual(m["quarantine_count"], 1)
        self.assertTrue((out/"clean.jsonl").exists())

    def test_replay(self):
        out = Path(self._tmp("intake_jsonl"))
        subprocess.run([sys.executable, str(ROOT/"scripts/intake_gate.py"), "ingest", str(ROOT/"examples/adversarial/claims_malformed.jsonl"), "--out", str(out)], capture_output=True, text=True)
        rep = Path(self._tmp("intake_replay"))
        p = subprocess.run([sys.executable, str(ROOT/"scripts/intake_gate.py"), "replay", str(out/"quarantine.jsonl"), "--out", str(rep)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        r = json.loads((rep/"replay_report.json").read_text())
        self.assertTrue(r["ok"])

    def test_nfkc_and_homoglyph_quarantine(self):
        # NFKC fullwidth chars normalize; mixed-script homoglyph is quarantined.
        inp = Path(self._tmp("nfkc"))/"in.txt"
        inp.parent.mkdir(parents=True, exist_ok=True)
        inp.write_text("CO-45\nCyrillic \u0430 mixed\n", encoding="utf-8")  # Cyrillic 'a'
        out = Path(self._tmp("nfkc_out"))
        p = subprocess.run([sys.executable, str(ROOT/"scripts/intake_gate.py"), "ingest", str(inp), "--out", str(out)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        m = json.loads((out/"manifest.json").read_text())
        self.assertFalse(m["ok"])
        q = (out/"quarantine.jsonl").read_text()
        self.assertIn("suspicious:homoglyph", q)

    def _tmp(self, name):
        import os
        d = Path(os.environ.get("TMPDIR","/tmp"))/"kh_intake_tests"
        d.mkdir(parents=True, exist_ok=True)
        return str(d/name)

if __name__ == "__main__":
    unittest.main()
