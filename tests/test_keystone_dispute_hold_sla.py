import unittest
from datetime import date
from keystone_dispute.__main__ import _compute_hold_until, _parse_iso_date, _parse_sla_days

class HoldSlaTests(unittest.TestCase):
    def test_sla_derives_hold_until(self):
        hold, sla = _compute_hold_until(reply_date=_parse_iso_date('2026-12-01','reply_date'), sla_days=15, hold_until_raw=None)
        self.assertEqual((hold, sla), ('2026-12-16', 15))
    def test_conflicting_rejected(self):
        with self.assertRaises(ValueError):
            _compute_hold_until(reply_date=date(2026,12,1), sla_days=10, hold_until_raw='2026-12-20')
    def test_invalid_rejected(self):
        with self.assertRaises(ValueError):
            _parse_iso_date('12/15/2026','hold_until')
        with self.assertRaises(ValueError):
            _parse_sla_days(-1)

if __name__ == '__main__':
    unittest.main()
