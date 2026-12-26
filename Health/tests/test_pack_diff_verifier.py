"""Tests for scripts/verify_pack_diff.py (stdlib-only)."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "verify_pack_diff.py"


def _write_manifest(pack: Path) -> None:
    lines = []
    for p in sorted(pack.rglob("*")):
        if p.is_file() and p.name != "MANIFEST.sha256":
            import hashlib
            h = hashlib.sha256(p.read_bytes()).hexdigest()
            rel = p.relative_to(pack).as_posix()
            lines.append(f"{h}  {rel}")
    (pack / "MANIFEST.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")


class TestPackDiffVerifier(unittest.TestCase):
    def _run(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=str(ROOT), capture_output=True, text=True)

    def test_determinism_and_changed_record(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            old = Path(td) / "old"; new = Path(td) / "new"
            old.mkdir(); new.mkdir()
            (old / "rates.json").write_text(json.dumps([
                {"code": "A", "rvu": "1.00"},
                {"code": "B", "rvu": "2.00"},
            ]) + "\n", encoding="utf-8")
            (new / "rates.json").write_text(json.dumps([
                {"code": "B", "rvu": "2.50"},
                {"code": "A", "rvu": "1.00"},
            ]) + "\n", encoding="utf-8")
            _write_manifest(old); _write_manifest(new)
            p = self._run("--old", str(old), "--new", str(new), "--file", "rates.json", "--key", "code", "--numeric", "rvu")
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            report = json.loads(p.stdout)
            self.assertTrue(report["ok"])
            self.assertEqual(report["diff"]["counts"]["changed"], 1)
            self.assertEqual(report["diff"]["counts"]["unchanged"], 1)
            self.assertEqual(report["diff"]["changed"][0]["key"], ["B"])

    def test_manifest_tamper_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            old = Path(td) / "old"; new = Path(td) / "new"
            old.mkdir(); new.mkdir()
            (old / "rates.json").write_text('[{"code":"A","rvu":"1.00"}]\n', encoding="utf-8")
            (new / "rates.json").write_text('[{"code":"A","rvu":"1.00"}]\n', encoding="utf-8")
            _write_manifest(old); _write_manifest(new)
            # tamper old
            (old / "rates.json").write_text('[{"code":"A","rvu":"9.99"}]\n', encoding="utf-8")
            p = self._run("--old", str(old), "--new", str(new), "--file", "rates.json", "--key", "code", "--numeric", "rvu")
            self.assertNotEqual(p.returncode, 0)
            self.assertIn("Digest mismatch", p.stdout)

    def test_rejects_float_numeric(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            old = Path(td) / "old"; new = Path(td) / "new"
            old.mkdir(); new.mkdir()
            (old / "rates.json").write_text('[{"code":"A","rvu":"1.00"}]\n', encoding="utf-8")
            (new / "rates.json").write_text('[{"code":"A","rvu":1.25}]\n', encoding="utf-8")
            _write_manifest(old); _write_manifest(new)
            p = self._run("--old", str(old), "--new", str(new), "--file", "rates.json", "--key", "code", "--numeric", "rvu")
            self.assertNotEqual(p.returncode, 0)
            self.assertIn("Invalid numeric type", p.stdout)

    def test_pct_drift_threshold(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            old = Path(td) / "old"; new = Path(td) / "new"
            old.mkdir(); new.mkdir()
            (old / "rates.json").write_text('[{"code":"A","rvu":"1.00"}]\n', encoding="utf-8")
            (new / "rates.json").write_text('[{"code":"A","rvu":"2.00"}]\n', encoding="utf-8")
            _write_manifest(old); _write_manifest(new)
            p = self._run("--old", str(old), "--new", str(new), "--file", "rates.json", "--key", "code", "--numeric", "rvu", "--max-pct-drift", "10")
            self.assertNotEqual(p.returncode, 0)
            report = json.loads(p.stdout)
            self.assertFalse(report["ok"])
            self.assertTrue(report["issues"])


if __name__ == "__main__":
    unittest.main()
