from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from wildcards.x12_835_837_diff import (
    FLAG_EXTRA_LINE,
    FLAG_MISSING_LINE,
    FLAG_MISSING_MODIFIER_OVERRIDE,
    FLAG_SILENT_DOWNCODING,
    FLAG_UNBUNDLED_NCCI_PTP,
    diff_x12_835_837,
)


class TestX12Diff(unittest.TestCase):
    def test_clean_match(self) -> None:
        sub = "ST*837P*0001~\nCLM*CLM-1~\nSVC*1*99213*25*15000*9000*7200~\nSE*3*0001~"
        rem = "ST*835*0001~\nCLM*CLM-1~\nSVC*1*99213*25*15000*9000*7200*~\nSE*3*0001~"
        res = diff_x12_835_837(submitted_x12=sub, remittance_x12=rem)
        self.assertTrue(res["ok"])
        self.assertEqual(res["flag_count"], 0)
        self.assertEqual(res["claim_id"], "CLM-1")

    def test_triggers_all_flags_and_ledger_append(self) -> None:
        sub = (
            "ST*837P*0001~\n"
            "CLM*CLM-2~\n"
            "SVC*1*99214*25,59*20000*12000*9600~\n"
            "SVC*2*99213**10000*6000*4800~\n"
            "SE*4*0001~"
        )
        rem = (
            "ST*835*0001~\n"
            "CLM*CLM-2~\n"
            "SVC*1*99214**20000*8000*0*DEN~\n"
            "SVC*3*80053**5000*3000*2400*~\n"
            "SE*4*0001~"
        )
        with tempfile.TemporaryDirectory() as td:
            ledger = Path(td) / "flags.jsonl"
            res = diff_x12_835_837(
                submitted_x12=sub, remittance_x12=rem, ledger_path=ledger
            )
            codes = [f["code"] for f in res["flags"]]
            self.assertFalse(res["ok"])
            self.assertIn(FLAG_SILENT_DOWNCODING, codes)
            self.assertIn(FLAG_UNBUNDLED_NCCI_PTP, codes)
            self.assertIn(FLAG_MISSING_MODIFIER_OVERRIDE, codes)
            self.assertIn(FLAG_MISSING_LINE, codes)
            self.assertIn(FLAG_EXTRA_LINE, codes)

            lines = ledger.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), len(res["flags"]))
            rec = json.loads(lines[0])
            self.assertEqual(rec["kind"], "x12_835_837_flag")

    def test_dr_and_bundle_suppress_flags(self) -> None:
        sub = "ST*837P*0001~\nCLM*CLM-3~\nSVC*1*99214**20000*12000*9600~\nSE*3*0001~"
        rem = "ST*835*0001~\nCLM*CLM-3~\nSVC*1*99214**20000*8000*0*DR,DEN,BUNDLE~\nSE*3*0001~"
        res = diff_x12_835_837(submitted_x12=sub, remittance_x12=rem)
        self.assertTrue(res["ok"])

    def test_missing_transaction_fails_closed(self) -> None:
        with self.assertRaises(ValueError):
            diff_x12_835_837(submitted_x12="ISA*00~", remittance_x12="ST*835*0001~\nSE*1*0001~")
