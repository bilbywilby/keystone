import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
from Health.src.rule_compiler import Rule, evaluate_rule, validate_rules


class RuleSchemaValidatorTests(unittest.TestCase):
    def test_reports_all_violations_in_one_run(self) -> None:
        rules = [
            {"rule_id": "", "conditions": {}, "outcome": {}},  # missing id, effective_from, citation, severity
            {"rule_id": "R2", "effective_from": "2026-13-01", "effective_to": "2026-01-01", "authority": "", "severity": "urgent", "conditions": [], "outcome": []},
            {"rule_id": "DUP", "effective_from": "2026-01-01", "effective_to": None, "authority": "X", "severity": "high", "conditions": {"k":"v"}, "outcome": {}},
            {"rule_id": "DUP", "effective_from": "2026-01-01", "effective_to": "2026-12-31", "authority": "Y", "severity": "high", "conditions": {"k":"v"}, "outcome": {}},
        ]
        report = validate_rules(rules)
        self.assertFalse(report["ok"])
        codes = {e["code"] for e in report["errors"]}
        # first rule
        self.assertIn("MISSING_RULE_ID", codes)
        self.assertIn("MISSING_OR_INVALID_EFFECTIVE_FROM", codes)
        self.assertIn("MISSING_SOURCE_CITATION", codes)
        self.assertIn("MISSING_SEVERITY", codes)
        # second rule
        self.assertIn("INVALID_SEVERITY", codes)
        self.assertIn("INVALID_CONDITIONS", codes)
        self.assertIn("INVALID_OUTCOME", codes)
        # duplicates/overlaps
        self.assertIn("DUPLICATE_RULE_ID", codes)
        self.assertIn("OVERLAPPING_EFFECTIVE_WINDOW", codes)
        # ensure we got multiple errors, not just first
        self.assertGreaterEqual(len(report["errors"]), 8)

    def test_sample_rule_file_passes(self) -> None:
        payload = json.loads((ROOT / "Health/resources/statute_rules.sample.json").read_text(encoding="utf-8"))
        report = validate_rules(payload)
        self.assertTrue(report["ok"], report)

    def test_cli_validate_rules(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "rules.json"
            p.write_text(json.dumps([{"rule_id":"R1"}]), encoding="utf-8")
            r = subprocess.run([sys.executable, str(ROOT/"scripts/validate_rules.py"), "--rules", str(p)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            obj = json.loads(r.stdout)
            self.assertFalse(obj["ok"])
            self.assertTrue(any(e["code"] == "MISSING_OR_INVALID_EFFECTIVE_FROM" for e in obj["errors"]))


class DateOfServiceBoundaryTests(unittest.TestCase):
    def test_effective_on_start_date(self) -> None:
        r = Rule(rule_id="R1", authority="X", effective_from="2026-01-01", effective_to="2026-12-31", conditions={"kind":"contract"}, outcome={"ok":True}, severity="high")
        res = evaluate_rule(r, on_date="2026-01-01", facts={"kind":"contract"})
        self.assertEqual(res["status"], "APPLIES")

    def test_effective_on_end_date(self) -> None:
        r = Rule(rule_id="R1", authority="X", effective_from="2026-01-01", effective_to="2026-12-31", conditions={"kind":"contract"}, outcome={"ok":True}, severity="high")
        res = evaluate_rule(r, on_date="2026-12-31", facts={"kind":"contract"})
        self.assertEqual(res["status"], "APPLIES")

    def test_not_effective_day_before_start(self) -> None:
        r = Rule(rule_id="R1", authority="X", effective_from="2026-01-01", effective_to="2026-12-31", conditions={"kind":"contract"}, outcome={"ok":True}, severity="high")
        res = evaluate_rule(r, on_date="2025-12-31", facts={"kind":"contract"})
        self.assertEqual(res["status"], "NOT_EFFECTIVE")

    def test_not_effective_day_after_end(self) -> None:
        r = Rule(rule_id="R1", authority="X", effective_from="2026-01-01", effective_to="2026-12-31", conditions={"kind":"contract"}, outcome={"ok":True}, severity="high")
        res = evaluate_rule(r, on_date="2027-01-01", facts={"kind":"contract"})
        self.assertEqual(res["status"], "NOT_EFFECTIVE")

    def test_open_ended_effective_on_start(self) -> None:
        r = Rule(rule_id="R2", authority="Y", effective_from="2024-07-01", effective_to=None, conditions={"kind":"contract"}, outcome={"ok":True}, severity="medium")
        self.assertEqual(evaluate_rule(r, on_date="2024-07-01", facts={"kind":"contract"})["status"], "APPLIES")
        self.assertEqual(evaluate_rule(r, on_date="2024-06-30", facts={"kind":"contract"})["status"], "NOT_EFFECTIVE")


if __name__ == "__main__":
    unittest.main()
