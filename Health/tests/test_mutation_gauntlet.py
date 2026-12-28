# ==============================================================================
# Health/tests/test_mutation_gauntlet.py
# Unit tests for the Mutation Gauntlet (Health/src/mutation_gauntlet.py) — Item 4
# ==============================================================================
"""Tests for the mutation gauntlet: verdict stability under deterministic claim
mutations, with a reasons registry for explained changes.

Covers:
  - deterministic mutation application (deep copy, no input mutation)
  - date_shift, modifier_change, unit_change, cob_reorder, amount_scale
  - claim fingerprint changes when touched fields change
  - baseline vs mutated verdict comparison
  - reasons registry: explained changes pass CI, unexplained changes fail
  - gauntlet report (ci_pass flag, counts)
  - CLI end-to-end (json output, exit codes)
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "mutation_gauntlet.py"

sys.path.insert(0, str(ROOT / "Health"))
sys.path.insert(0, str(ROOT / "Health" / "src"))
from src.audit_engine import AuditEngine, INITIAL_RULE_BENCHMARK  # noqa: E402
from src.mutation_gauntlet import (  # noqa: E402
    GauntletReport,
    Mutation,
    apply_mutation,
    claim_fingerprint,
    compute_verdict,
    gauntlet_from_files,
    load_reasons,
    run_gauntlet,
)
from src.schema import ClaimRecord  # noqa: E402

CLAIM_FILE = ROOT / "Health" / "fixtures" / "claim_fixtures_multiline.json"
MUTATIONS_FILE = ROOT / "Health" / "resources" / "mutation_gauntlet_mutations.json"
REASONS_FILE = ROOT / "Health" / "resources" / "mutation_gauntlet_reasons.json"


def _load_claims():
    data = json.loads(CLAIM_FILE.read_text(encoding="utf-8"))
    return data if isinstance(data, list) else [data]


class TestDeterministicMutation(unittest.TestCase):
    """Mutations are deterministic and never mutate the input claim."""

    def test_apply_mutation_returns_copy_input_untouched(self):
        claims = _load_claims()
        claim = claims[0]
        before = json.dumps(claim, sort_keys=True)
        mutated = apply_mutation(
            claim,
            Mutation("x", "date_shift", "service_date", 5, claim["record_id"]),
        )
        self.assertIsNot(mutated, claim)
        self.assertEqual(json.dumps(claim, sort_keys=True), before, "input claim mutated")

    def test_date_shift_changes_service_date(self):
        claims = _load_claims()
        claim = claims[0]
        orig = claim.get("service_date") or claim.get("claim_summary", {}).get("dos_start")
        self.assertIsNotNone(orig)
        mutated = apply_mutation(
            claim,
            Mutation("x", "date_shift", "service_date", 30, claim["record_id"]),
        )
        new_sd = mutated.get("service_date") or mutated.get("claim_summary", {}).get("dos_start")
        self.assertNotEqual(new_sd, orig)

    def test_modifier_change_applies_to_target_line(self):
        claims = _load_claims()
        claim = claims[0]
        items_before = [i.get("modifiers") for i in _line_items(claim)]
        mutated = apply_mutation(
            claim,
            Mutation("x", "modifier_change", "line:1", "99", claim["record_id"]),
        )
        items_after = [i.get("modifiers") for i in _line_items(mutated)]
        self.assertEqual(items_after[0], "99")
        self.assertEqual(items_before[0], "26")

    def test_unit_change_applies_to_target_line(self):
        claims = _load_claims()
        claim = claims[0]
        mutated = apply_mutation(
            claim,
            Mutation("x", "unit_change", "line:2", 7, claim["record_id"]),
        )
        items = _line_items(mutated)
        self.assertEqual(items[1]["units"], 7)

    def test_cob_reorder_swaps_values(self):
        claims = _load_claims()
        cob_claim = [c for c in claims if "cob_loop_2430" in c.get("claim_summary", {})][0]
        cob = cob_claim["claim_summary"]["cob_loop_2430"]
        orig_svd = cob["svd_primary_paid_cents"]
        orig_pr2 = cob["cas_pr_2_cents"]
        mutated = apply_mutation(
            cob_claim, Mutation("x", "cob_reorder", "cob_loop_2430", None, cob_claim["record_id"])
        )
        new_cob = mutated["claim_summary"]["cob_loop_2430"]
        self.assertEqual(new_cob["svd_primary_paid_cents"], orig_pr2)
        self.assertEqual(new_cob["cas_pr_2_cents"], orig_svd)

    def test_amount_scale_only_touches_present_fields(self):
        # Multiline fixtures have no top-level billed_amount; amount_scale
        # must not invent it.
        claims = _load_claims()
        claim = claims[0]
        self.assertNotIn("billed_amount", claim)
        mutated = apply_mutation(
            claim, Mutation("x", "amount_scale", "all_amounts", 2.0, claim["record_id"])
        )
        self.assertNotIn("billed_amount", mutated)


def _line_items(claim):
    cs = claim.get("claim_summary")
    if isinstance(cs, dict) and isinstance(cs.get("line_items"), list):
        return cs["line_items"]
    findings = claim.get("findings")
    if isinstance(findings, list):
        for f in findings:
            if isinstance(f, dict) and isinstance(f.get("line_items"), list):
                return f["line_items"]
    return []


class TestFingerprint(unittest.TestCase):
    """The claim fingerprint reflects touched fields."""

    def test_fingerprint_changes_on_mutation(self):
        claims = _load_claims()
        claim = claims[0]
        base = claim_fingerprint(claim)
        mutated = apply_mutation(
            claim,
            Mutation("x", "modifier_change", "line:1", "99", claim["record_id"]),
        )
        self.assertNotEqual(base, claim_fingerprint(mutated))

    def test_fingerprint_stable_on_noop(self):
        claims = _load_claims()
        claim = claims[0]
        base = claim_fingerprint(claim)
        mutated = apply_mutation(
            claim, Mutation("x", "amount_scale", "all_amounts", 1.0, claim["record_id"])
        )
        self.assertEqual(base, claim_fingerprint(mutated))


class TestVerdictComparison(unittest.TestCase):
    """Baseline vs mutated verdict comparison."""

    def setUp(self):
        self.engine = AuditEngine(INITIAL_RULE_BENCHMARK)
        self.claims = _load_claims()

    def test_compute_verdict_returns_violations(self):
        claim = self.claims[0]
        verdict = compute_verdict(claim, self.engine)
        self.assertEqual(verdict.record_id, claim["record_id"])
        self.assertIsInstance(verdict.violations, list)
        self.assertIsInstance(verdict.claim_fingerprint, str)
        self.assertEqual(len(verdict.claim_fingerprint), 64)

    def test_date_shift_changes_verdict(self):
        claim = self.claims[0]
        base = compute_verdict(claim, self.engine)
        mutated = apply_mutation(
            claim, Mutation("x", "date_shift", "service_date", 30, claim["record_id"])
        )
        mut = compute_verdict(mutated, self.engine)
        self.assertNotEqual(base.as_tuple(), mut.as_tuple())

    def test_same_claim_twice_stable(self):
        claim = self.claims[0]
        v1 = compute_verdict(claim, self.engine)
        v2 = compute_verdict(claim, self.engine)
        self.assertEqual(v1.as_tuple(), v2.as_tuple())


class TestReasonsRegistry(unittest.TestCase):
    """Explained changes pass CI; unexplained changes fail."""

    def test_load_reasons_flat_and_wrapped(self):
        with tempfile.TemporaryDirectory() as tmp:
            flat = Path(tmp) / "flat.json"
            flat.write_text(json.dumps({"m1": "reason one", "m2": "reason two"}))
            self.assertEqual(load_reasons(flat)["m1"], "reason one")

            wrapped = Path(tmp) / "wrapped.json"
            wrapped.write_text(
                json.dumps({"schema_version": "1.0.0", "reasons": {"m1": "reason one"}})
            )
            self.assertEqual(load_reasons(wrapped)["m1"], "reason one")

    def test_missing_file_empty(self):
        self.assertEqual(load_reasons(Path("/nonexistent.json")), {})

    def test_gauntlet_unexplained_change_fails_ci(self):
        claims = _load_claims()
        mutations = [
            Mutation("m1", "date_shift", "service_date", 30, claims[0]["record_id"])
        ]
        report = run_gauntlet(claims, mutations, {}, engine=AuditEngine(INITIAL_RULE_BENCHMARK))
        self.assertTrue(report.results[0].changed)
        self.assertTrue(report.results[0].unexplained_change)
        self.assertFalse(report.ci_pass)

    def test_gauntlet_explained_change_passes_ci(self):
        claims = _load_claims()
        mutations = [
            Mutation("m1", "date_shift", "service_date", 30, claims[0]["record_id"])
        ]
        reasons = {"m1": "Service date shifted; SOL months adjust — expected."}
        report = run_gauntlet(claims, mutations, reasons, engine=AuditEngine(INITIAL_RULE_BENCHMARK))
        self.assertTrue(report.results[0].changed)
        self.assertFalse(report.results[0].unexplained_change)
        self.assertTrue(report.ci_pass)

    def test_gauntlet_report_counts(self):
        claims = _load_claims()
        mutations = [
            Mutation("m1", "date_shift", "service_date", 30, claims[0]["record_id"]),
            Mutation("m2", "amount_scale", "all_amounts", 1.0, claims[0]["record_id"]),
        ]
        report = run_gauntlet(
            claims, mutations, {"m1": "expected"}, engine=AuditEngine(INITIAL_RULE_BENCHMARK)
        )
        self.assertEqual(report.mutations_run, 2)
        self.assertEqual(report.changed_count, 1)
        self.assertEqual(report.explained_count, 1)
        self.assertEqual(report.stable_count, 1)
        self.assertEqual(report.unexplained_count, 0)
        self.assertTrue(report.ci_pass)


class TestGauntletFromFiles(unittest.TestCase):
    """Loading claims/mutations/reasons from files and running end-to-end."""

    def test_gauntlet_from_files_uses_committed_reasons(self):
        report = gauntlet_from_files(
            [CLAIM_FILE], MUTATIONS_FILE, REASONS_FILE,
            engine=AuditEngine(INITIAL_RULE_BENCHMARK),
        )
        self.assertEqual(report.mutations_run, 6)
        self.assertEqual(report.unexplained_count, 0)
        self.assertEqual(report.explained_count, 5)
        self.assertEqual(report.stable_count, 1)
        self.assertTrue(report.ci_pass)

    def test_gauntlet_from_files_no_reasons_fails(self):
        report = gauntlet_from_files(
            [CLAIM_FILE], MUTATIONS_FILE, Path("/dev/null"),
            engine=AuditEngine(INITIAL_RULE_BENCHMARK),
        )
        self.assertFalse(report.ci_pass)
        self.assertGreater(report.unexplained_count, 0)


class TestCLI(unittest.TestCase):
    """CLI end-to-end."""

    def _run(self, extra_args, fmt="json"):
        cmd = [
            sys.executable, str(SCRIPT),
            str(CLAIM_FILE), str(MUTATIONS_FILE), str(REASONS_FILE),
            "--format", fmt,
        ] + extra_args
        return subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)

    def test_cli_json_passes_ci(self):
        p = self._run([])
        self.assertEqual(p.returncode, 0, p.stderr)
        obj = json.loads(p.stdout)
        self.assertEqual(obj["kind"], "mutation_gauntlet_report")
        self.assertTrue(obj["ci_pass"])
        self.assertEqual(obj["mutations_run"], 6)

    def test_cli_markdown_output(self):
        p = self._run([], fmt="markdown")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("# Mutation Gauntlet Report (Item 4)", p.stdout)
        self.assertIn("CI pass", p.stdout)
        self.assertIn("Mutations run:** 6", p.stdout)

    def test_cli_without_reasons_fails(self):
        cmd = [
            sys.executable, str(SCRIPT),
            str(CLAIM_FILE), str(MUTATIONS_FILE), str(Path("/dev/null")),
        ]
        p = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
        self.assertNotEqual(p.returncode, 0)

    def test_cli_missing_claim_file(self):
        cmd = [sys.executable, str(SCRIPT), str(ROOT / "does_not_exist.json"), str(MUTATIONS_FILE)]
        p = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(p.returncode, 2)


if __name__ == "__main__":
    unittest.main()
