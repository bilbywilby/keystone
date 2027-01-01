import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CTL = ROOT / "tools" / "kh_tools" / "kh_ctl.py"


def run(*args):
    return subprocess.run([sys.executable, str(CTL), *args], cwd=str(ROOT), capture_output=True, text=True)


class KhCtlTests(unittest.TestCase):
    def test_statute_json(self):
        r = run("statute", "--carc", "CO-45")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        obj = json.loads(r.stdout)
        self.assertTrue(obj["ok"])
        self.assertEqual(obj["result"]["deadline_key"], "contract_rate_review")

    def test_price_band_json(self):
        r = run("price-band", "--values", "100,200,300", "--has-locality", "--has-contract-term", "--has-source-ref")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        obj = json.loads(r.stdout)
        self.assertEqual(obj["result"]["provenance"], "VERIFIED")
        self.assertEqual(obj["result"]["band"]["status"], "OK")

    def test_outbox_status_json(self):
        with tempfile.TemporaryDirectory() as td:
            r = run("outbox-status", "--outbox-dir", td)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        obj = json.loads(r.stdout)
        self.assertEqual(obj["result"]["pending_count"], 0)

    def test_pii_redact_requires_salt_env(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "in.json"
            p.write_text('{"note":"hi"}', encoding="utf-8")
            env = os.environ.copy()
            env.pop("KH_PII_SALT", None)
            r = subprocess.run([sys.executable, str(CTL), "pii-redact", "--input", str(p)], cwd=str(ROOT), capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 1)
        obj = json.loads(r.stdout)
        self.assertFalse(obj["ok"])

    def test_promote_check_fails_closed_on_unredacted_pii(self):
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.txt"
            bad.write_text("ssn 123-45-6789", encoding="utf-8")
            r = run("promote-check", "--root", ".", "--manifest", "MANIFEST.sha256", "--scan-path", str(bad))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        obj = json.loads(r.stdout)
        self.assertFalse(obj["ok"])
        self.assertEqual(obj["result"]["pii_scan"]["findings"][0]["pattern"], "ssn")

    def test_promote_check_passes_clean_scan(self):
        with tempfile.TemporaryDirectory() as td:
            ok = Path(td) / "ok.txt"
            ok.write_text("no sensitive data here", encoding="utf-8")
            r = run("promote-check", "--root", ".", "--manifest", "MANIFEST.sha256", "--scan-path", str(ok))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        obj = json.loads(r.stdout)
        self.assertTrue(obj["ok"])
        self.assertTrue(obj["result"]["manifest"]["ok"])


if __name__ == "__main__":
    unittest.main()
