import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
from Health.src.rule_compiler import Rule, evaluate_rule


class RuleCompilerTests(unittest.TestCase):
    def test_effective_window(self) -> None:
        r = Rule(rule_id="R1", authority="42 Pa.C.S. § 5525(a)", effective_from="2024-01-01", effective_to="2026-12-31", conditions={"kind":"contract"}, outcome={"sol_years":4})
        self.assertEqual(evaluate_rule(r, on_date="2025-01-01", facts={"kind":"contract"})["status"], "APPLIES")
        self.assertEqual(evaluate_rule(r, on_date="2027-01-01", facts={"kind":"contract"})["status"], "NOT_EFFECTIVE")

    def test_cli(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            rules = td / "rules.json"
            facts = td / "facts.json"
            rules.write_text(json.dumps([{"rule_id":"R1","authority":"42 Pa.C.S. § 5525(a)","effective_from":"2024-01-01","effective_to":None,"conditions":{"kind":"contract"},"outcome":{"sol_years":4}}]), encoding="utf-8")
            facts.write_text(json.dumps({"kind":"contract"}), encoding="utf-8")
            r = subprocess.run([sys.executable, str(ROOT/"scripts/statute_rule_eval.py"), "--rules", str(rules), "--facts", str(facts), "--date", "2026-01-01"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            obj = json.loads(r.stdout)
            self.assertEqual(obj["results"][0]["status"], "APPLIES")


if __name__ == "__main__":
    unittest.main()
