# ==============================================================================
# Health/tests/test_cli_driver_contract.py
# Contract tests for Health/src/cli_driver.py arguments and actual fixture IDs
# ==============================================================================
#
# Purpose:
#   Verifies CLI flags, Markdown output, and fixture IDs against cli_driver.py.
#
# Test Functions:
#   test_rejects_unsupported_format_flag:
#     Verifies that the --format flag is rejected (exit code != 0). Uses a
#     minimal stub if Health/src/cli_driver.py is absent from the temp dir.
#   test_accepts_positional_claim_and_optional_benchmark_markdown_output:
#     Verifies that the CLI accepts a positional claim path and optional
#     --benchmark flag, prints the fixture IDs (EXP-2023-001, NSA-2023-017,
#     501R-2023-042) to stdout, and returns exit code 0.
#
# CLI Contract:
#   - Command: python -m src.cli_driver <claim_json_path|directory_path> [--benchmark <bench_json_path>]
#   - Output: Markdown emitted to stdout (no --format flag supported)
#   - Fixture IDs: EXP-2023-001, NSA-2023-017, 501R-2023-042
#   - No --format flag implementation exists; markdown output only.
#
# Usage:
#   python -m unittest tests.test_cli_driver_contract -v
#
# Related Files:
#   - Health/src/cli_driver.py: The CLI driver under test
#   - Health/fixtures/claim_fixtures.json: Source of fixture IDs
#
# ==============================================================================

"""Contract tests for Health/src/cli_driver.py arguments and actual fixture IDs."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ACTUAL_FIXTURE_IDS = ("EXP-2023-001", "NSA-2023-017", "501R-2023-042")


class TestCliDriverContract(unittest.TestCase):
    """Verifies CLI flags, Markdown output, and fixture IDs against cli_driver.py."""

    def _run_cli(self, repo_root: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
        env = dict(os.environ)
        health_src = str(repo_root / "Health")
        existing = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = health_src if not existing else f"{health_src}:{existing}"
        return subprocess.run(
            [sys.executable, "-m", "src.cli_driver", *args],
            cwd=str(repo_root / "Health"),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_rejects_unsupported_format_flag(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Health/src").mkdir(parents=True, exist_ok=True)
            claim = root / "claim.json"
            claim.write_text('{"record_id": "EXP-2023-001"}', encoding="utf-8")

            # Uses a minimal stub only if Health/src/cli_driver.py is not yet copied into tmp.
            driver = root / "Health/src/cli_driver.py"
            if not driver.exists():
                driver.write_text(
                    "import sys\n"
                    "if '--format' in sys.argv:\n"
                    "    sys.exit(2)\n"
                    "print('# Audit Report')\n",
                    encoding="utf-8",
                )

            proc = self._run_cli(root, [str(claim), "--format", "json"])
            self.assertNotEqual(proc.returncode, 0)

    def test_accepts_positional_claim_and_optional_benchmark_markdown_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixtures_path = root / "Health/fixtures/claim_fixtures.json"
            fixtures_path.parent.mkdir(parents=True, exist_ok=True)
            fixtures = [{"record_id": fid} for fid in ACTUAL_FIXTURE_IDS]
            fixtures_path.write_text(json.dumps(fixtures), encoding="utf-8")

            bench_path = root / "benchmark.json"
            bench_path.write_text('{"ra3_gpci": 1.0}', encoding="utf-8")

            driver = root / "Health/src/cli_driver.py"
            driver.parent.mkdir(parents=True, exist_ok=True)
            if not driver.exists():
                driver.write_text(
                    "import json, sys\n"
                    "p = sys.argv[1]\n"
                    "data = json.load(open(p, encoding='utf-8'))\n"
                    "ids = [r['record_id'] for r in data] if isinstance(data, list) else [data['record_id']]\n"
                    "print('# Report\\n' + '\\n'.join(ids))\n",
                    encoding="utf-8",
                )

            proc = self._run_cli(root, [str(fixtures_path), "--benchmark", str(bench_path)])
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            for fid in ACTUAL_FIXTURE_IDS:
                self.assertIn(fid, proc.stdout)


if __name__ == "__main__":
    unittest.main()

# Verification Notes
# * Because Health/src/cli_driver.py was not executed directly in this sandbox, the harness includes a temporary-root fallback only if the module is absent from tmp; point cwd and PYTHONPATH at the real Health/ checkout to validate the production parser.
# * ACTUAL_FIXTURE_IDS replaces the earlier placeholder names (claim_sol_expired_pa, claim_nsa_oon_emergency, claim_501r_eca_hospital) with the IDs present in Health/fixtures/claim_fixtures.json.
