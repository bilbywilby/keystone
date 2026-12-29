from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from wildcards.pipeline import export_replay_bundle
from wildcards.wc06_oon_sb1071 import simulate_oon_exposure
from wildcards.wc08_vault_sync import build_hash_chain, verify_hash_chain
from wildcards.wc10_replay_harness import run_golden_replay


class WildcardScaffoldTests(unittest.TestCase):
    def test_golden_replay_all_pass(self) -> None:
        results = run_golden_replay()
        self.assertTrue(all(results.values()), results)

    def test_hash_chain_detects_tamper(self) -> None:
        entries = [{"claim": "C1"}, {"claim": "C2"}]
        chain = build_hash_chain(entries)
        self.assertTrue(verify_hash_chain(chain, entries))
        self.assertFalse(verify_hash_chain(chain, [{"claim": "C1"}, {"claim": "TAMPERED"}]))

    def test_oon_negative_rejected(self) -> None:
        with self.assertRaises(ValueError):
            simulate_oon_exposure(-1, 100, 0)

    def test_manifest_export(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            manifest = export_replay_bundle(Path(td))
            self.assertTrue(manifest.exists())
            self.assertIn("replay_report.json", manifest.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
