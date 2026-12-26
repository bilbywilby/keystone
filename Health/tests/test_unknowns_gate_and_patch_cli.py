import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GATE = ROOT / "scripts" / "gate_unknowns_export.py"
APPLY = ROOT / "scripts" / "apply_unknowns_patches.py"
SRC = ROOT / "Health" / "src"


def load_mod(name):
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, SRC / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


class TestUnknownsGateAndPatchCLI(unittest.TestCase):
    def setUp(self):
        self.ul = load_mod("unknowns_ledger")
        self.up = load_mod("unknowns_ledger_patch")

    def _blocker(self, **kw):
        defaults = dict(
            run_id="run-1", claim_token="tok_4a91c8e20b771f33", rating_area="RA3",
            artifact_type="EOC", term_domain="COINSURANCE", statute_context=["PA_SB_1071"],
            blocking_severity="HARD_BLOCK", resolution_status="OPEN", fallback_policy_used="NONE_NO_ZERO_DEFAULT",
            manifest_sha256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            recorded_at_utc="2026-12-26T07:01:00Z", impacted_line_indices=[0], estimated_exposure_cents=None,
            vob_prompt_key="outpatient_facility_coinsurance_cap",
        )
        defaults.update(kw)
        return self.ul.make_blocker(**defaults)

    def _patch(self, blocker, **kw):
        defaults = dict(
            target_blocker_id=blocker["blocker_id"], target_manifest_sha256=blocker["manifest_sha256"],
            claim_token=blocker["claim_token"], to_status="VERIFIED_BY_VOB",
            vob_prompt_key=blocker["vob_prompt_key"],
            vob_ref_sha256="6b86b273ff34fce19d6b804eff5a3f5747ada4eaa22f1d49c01e52ddb7875b4b",
            evidence_sha256="d4735e3a265e16eee03f59718b9b5d03019c07d8b6c51f90da3a666eec13ab35",
            verified_at_utc="2026-12-26T06:40:00Z", as_of_date_utc="2026-12-26",
            confirmed_values={"coinsurance_bps": 2000}, applied_by_token="actor_91f0c2a44e8b",
        )
        defaults.update(kw)
        return self.up.make_patch(**defaults)

    def _write_jsonl(self, path: Path, rows):
        path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows), encoding="utf-8")

    def test_gate_blocks_unresolved_hard_block(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            ledger = td / "ledger.jsonl"
            self._write_jsonl(ledger, [self._blocker()])
            r = subprocess.run([sys.executable, str(GATE), "--ledger", str(ledger), "--json"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            data = json.loads(r.stdout)
            self.assertFalse(data["ok"])
            self.assertEqual(data["unresolved_hard_block_count"], 1)

    def test_gate_allows_after_patch(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            b = self._blocker()
            p = self._patch(b)
            ledger = td / "ledger.jsonl"; patches = td / "patches.jsonl"
            self._write_jsonl(ledger, [b]); self._write_jsonl(patches, [p])
            r = subprocess.run([sys.executable, str(GATE), "--ledger", str(ledger), "--patches", str(patches), "--json"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            data = json.loads(r.stdout)
            self.assertTrue(data["ok"])
            self.assertEqual(data["patch_records"], 1)

    def test_gate_rejects_bad_evidence_allowlist(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            b = self._blocker(); p = self._patch(b)
            ledger = td / "ledger.jsonl"; patches = td / "patches.jsonl"
            self._write_jsonl(ledger, [b]); self._write_jsonl(patches, [p])
            r = subprocess.run([sys.executable, str(GATE), "--ledger", str(ledger), "--patches", str(patches),
                                "--allow-evidence-sha256", "0"*64, "--json"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertIn("evidence_sha256", r.stderr)

    def test_apply_patches_cli_writes_materialized(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            b = self._blocker(); p = self._patch(b)
            ledger = td / "ledger.jsonl"; patches = td / "patches.jsonl"; out = td / "out.jsonl"
            self._write_jsonl(ledger, [b]); self._write_jsonl(patches, [p])
            r = subprocess.run([sys.executable, str(APPLY), "--ledger", str(ledger), "--patches", str(patches), "--out", str(out), "--fail-on-hard-block"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            rows = [json.loads(l) for l in out.read_text().splitlines() if l.strip()]
            self.assertEqual(rows[0]["resolution_status"], "VERIFIED_BY_VOB")

    def test_apply_patches_cli_fails_on_unresolved_hard_block(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            b = self._blocker()
            ledger = td / "ledger.jsonl"; patches = td / "patches.jsonl"; out = td / "out.jsonl"
            self._write_jsonl(ledger, [b]); self._write_jsonl(patches, [])
            r = subprocess.run([sys.executable, str(APPLY), "--ledger", str(ledger), "--patches", str(patches), "--out", str(out), "--fail-on-hard-block"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertIn("GATE_BLOCKED", r.stderr)

    def test_apply_patches_cas_mismatch_fails(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            b = self._blocker()
            p = self._patch(b)
            p["target_manifest_sha256"] = "f" * 64
            # recompute id won't match but load validates; easier: make patch from different blocker manifest via manual build is hard.
            # Use a valid patch but mismatched ledger manifest
            b2 = dict(b); b2["manifest_sha256"] = "1" * 64
            # b2 invalid id now; so construct a real blocker with different manifest
            b2 = self._blocker(manifest_sha256="1" * 64)
            ledger = td / "ledger.jsonl"; patches = td / "patches.jsonl"; out = td / "out.jsonl"
            self._write_jsonl(ledger, [b2]); self._write_jsonl(patches, [p])
            r = subprocess.run([sys.executable, str(APPLY), "--ledger", str(ledger), "--patches", str(patches), "--out", str(out)], capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)
            self.assertTrue("manifest_sha256" in r.stderr or "mismatch" in r.stderr.lower() or "CAS" in r.stderr or "missing target" in r.stderr)


if __name__ == "__main__":
    unittest.main()
