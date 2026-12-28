import datetime as dt
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check_compliance_matrix.py"


class ComplianceMatrixGateTests(unittest.TestCase):
    def _make_repo(self) -> Path:
        td = Path(tempfile.mkdtemp(prefix="cm_test_", dir=str(Path(__file__).resolve().parents[1] / ".tmp") if False else None))
        (td / "docs").mkdir()
        (td / "config").mkdir()
        (td / "docs" / "ev.txt").write_text("ok\n", encoding="utf-8")
        schema = {"required": ["schema_version", "jurisdiction", "effective_year", "controls"]}
        (td / "docs" / "compliance_matrix.schema.json").write_text(json.dumps(schema), encoding="utf-8")
        matrix = {
            "schema_version": "1.0",
            "jurisdiction": "US-PA",
            "effective_year": 2026,
            "controls": [
                {
                    "id": "PA-SOL-5525A",
                    "authority": "42 Pa.C.S. § 5525(a)",
                    "severity": "high",
                    "status": "pass",
                    "evidence_paths": ["docs/ev.txt"],
                    "test_ids": ["t1"],
                    "review_by": "2027-06-30",
                }
            ],
        }
        (td / "docs" / "compliance_matrix.json").write_text(json.dumps(matrix), encoding="utf-8")
        return td

    def test_valid_and_drift_detection(self) -> None:
        repo = self._make_repo()
        # write baseline first (fail-closed requires baseline)
        # create minimal REFERENCES.csv for drift pin
        refs = repo / 'Health' / 'resources'
        refs.mkdir(parents=True)
        (refs / 'REFERENCES.csv').write_text('ref_id,title,canonical_url_or_doc,version_date_or_access_date,owner,notes\nREF-1,T,,,o,n\n', encoding='utf-8')
        (refs / 'carc_reference_map.json').write_text('{"resource":"carc_reference_map","version":"1.0.0","mappings":[]}', encoding='utf-8')
        r0 = subprocess.run([sys.executable, str(SCRIPT), "--repo-root", str(repo), "--write-baseline"], capture_output=True, text=True)
        self.assertEqual(r0.returncode, 0, r0.stdout + r0.stderr)
        obj0 = json.loads(r0.stdout)
        self.assertTrue(obj0["ok"])

        r2 = subprocess.run([sys.executable, str(SCRIPT), "--repo-root", str(repo)], capture_output=True, text=True)
        self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
        self.assertTrue(json.loads(r2.stdout)["ok"])

        mutated = json.loads((repo / "docs/compliance_matrix.json").read_text())
        mutated["controls"][0]["status"] = "open"
        (repo / "docs/compliance_matrix.json").write_text(json.dumps(mutated), encoding="utf-8")
        r3 = subprocess.run([sys.executable, str(SCRIPT), "--repo-root", str(repo)], capture_output=True, text=True)
        self.assertNotEqual(r3.returncode, 0)
        out = json.loads(r3.stdout)
        self.assertFalse(out["ok"])
        self.assertTrue(any("drift" in e or "blocking" in e for e in out["errors"]))

    def test_repo_matrix_passes(self) -> None:
        r = subprocess.run([sys.executable, str(SCRIPT), "--repo-root", str(ROOT)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        obj = json.loads(r.stdout)
        self.assertTrue(obj["ok"], obj)


if __name__ == "__main__":
    unittest.main()
