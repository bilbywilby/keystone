import hashlib
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _write_ledger(path: Path, entries: list[dict]) -> None:
    prev = "0" * 64
    lines = []
    for entry in entries:
        base = dict(entry)
        base["prev_hash"] = prev
        payload = json.dumps(base, sort_keys=True, separators=(",", ":")).encode("utf-8")
        base["entry_hash"] = hashlib.sha256(prev.encode("utf-8") + b"\n" + payload).hexdigest()
        lines.append(json.dumps(base, sort_keys=True, separators=(",", ":")))
        prev = base["entry_hash"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.chmod(path, 0o600)


class WcLedgerVerifyTests(unittest.TestCase):
    def test_verify_ok_and_tamper_detected(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "ledger.jsonl"
            _write_ledger(p, [{"action": "wc_replay_check", "status": "ok", "commit_sha": "abc"}])
            proc = subprocess.run([sys.executable, str(ROOT / "scripts/verify_wc_ledger.py"), str(p)], text=True, capture_output=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            d = json.loads(p.read_text().strip())
            d["status"] = "tampered"
            p.write_text(json.dumps(d, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")
            os.chmod(p, 0o600)
            bad = subprocess.run([sys.executable, str(ROOT / "scripts/verify_wc_ledger.py"), str(p)], text=True, capture_output=True)
            self.assertEqual(bad.returncode, 2)
            self.assertIn("FAIL", bad.stdout)


if __name__ == "__main__":
    unittest.main()
