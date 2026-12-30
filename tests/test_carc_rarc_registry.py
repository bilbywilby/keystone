import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from carc_rarc_registry import CodeRegistry
from carc_dispute_templates import select_dispute_templates

FIXTURE = ROOT / "tests" / "fixtures" / "carc_rarc_registry_2026.sample.json"


class CarcRarcRegistryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = CodeRegistry.from_json(FIXTURE)

    def test_active_carc_and_nsa_rarc_template_selection(self):
        self.assertTrue(self.reg.is_active("CARC", "45", date(2026, 12, 1)))
        pair = self.reg.validate_pair("CO", "45", date(2026, 12, 1))
        self.assertTrue(pair["ok"])
        rarc = self.reg.validate_rarc("N830", date(2026, 12, 1))
        self.assertTrue(rarc["ok"])
        self.assertTrue(rarc["nsa_idr_eligible"])
        templates = select_dispute_templates([("CO", "45")], ["N830"])
        ids = {t.template_id for t in templates}
        self.assertIn("pa_contractual_writeoff_audit", ids)
        self.assertIn("nsa_idr_notice", ids)

    def test_deactivated_code_rejected_on_or_after_cutoff(self):
        self.assertIsNone(self.reg.is_active("CARC", "999", date(2026, 11, 1)))
        res = self.reg.validate_pair("CO", "999", date(2026, 11, 1))
        self.assertFalse(res["ok"])
        self.assertEqual(res["reason"], "inactive_or_unknown_carc")

    def test_group_mismatch_rejected(self):
        res = self.reg.validate_pair("PR", "45", date(2026, 12, 1))
        self.assertFalse(res["ok"])
        self.assertEqual(res["reason"], "group_mismatch")

    def test_invalid_group_rejected(self):
        res = self.reg.validate_pair("XX", "45", date(2026, 12, 1))
        self.assertFalse(res["ok"])
        self.assertEqual(res["reason"], "invalid_group")


if __name__ == "__main__":
    unittest.main()
