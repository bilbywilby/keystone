import json
import tempfile
import unittest
from pathlib import Path

from wildcards.hash_chain import verify_chain_file
from wildcards.wc_api import dispatch
from wildcards.x12_claim_diff import diff_x12_pair, parse_835, parse_837p


SUBMITTED_837P = """ISA*00*          *00*          *ZZ*SENDER         *ZZ*RECEIVER       *260101*1200*^*00501*000000001*0*P*:~
GS*HC*SENDER*RECEIVER*20260101*1200*1*X*005010X222A1~
ST*837*0001*005010X222A1~
BHT*0019*00*CLAIM1*20260101*1200*CH~
CLM*CLAIM1*500***11:B:1*Y*A*Y*Y~
LX*1~
SV1*HC:99213:25*150*UN*1***1~
LX*2~
SV1*HC:97110*200*UN*2***1~
SE*8*0001~
GE*1*1~
IEA*1*000000001~"""

REMITTANCE_835 = """ISA*00*          *00*          *ZZ*PAYER          *ZZ*PROVIDER       *260115*1200*^*00501*000000002*0*P*:~
GS*HP*PAYER*PROVIDER*20260115*1200*2*X*005010X221A1~
ST*835*0002~
BPR*I*50*C*ACH************20260115~
CLP*CLAIM1*1*500*50*0*12*PAYER1~
LX*1~
SVC*HC:99213*150*50~
CAS*CO*45*100~
AMT*B6*50~
LX*2~
SVC*HC:97110*200*0~
CAS*CO*97*200~
SE*11*0002~
GE*1*2~
IEA*1*000000002~"""


class X12ClaimDiffTests(unittest.TestCase):
    def test_parses_raw_x12_segments(self):
        s = parse_837p(SUBMITTED_837P)
        r = parse_835(REMITTANCE_835)
        self.assertEqual(s["claim_id"], "CLAIM1")
        self.assertEqual(len(s["lines"]), 2)
        self.assertEqual(s["lines"][0]["cpt"], "99213")
        self.assertIn("25", s["lines"][0]["modifiers"])
        self.assertEqual(r["claim_id"], "CLAIM1")
        self.assertEqual(len(r["lines"]), 2)
        self.assertEqual(r["lines"][0]["paid_cents"], 5000)
        self.assertEqual(r["lines"][0]["allowed_cents"], 5000)

    def test_flags_downcoding_bundle_and_missing_modifier(self):
        out = diff_x12_pair(SUBMITTED_837P, REMITTANCE_835, case_id="CASE-1")
        flags = out["flags"]
        kinds = {f["flag"] for f in flags}
        # line 1: modifier 25 dropped (837 has 25, 835 doesn't) and severe under-allow
        self.assertIn("MISSING_MODIFIER_OVERRIDE", kinds)
        self.assertIn("SILENT_DOWNCODING_OR_UNDERALLOW", kinds)
        # line 2: CO-97 bundle denial, paid 0
        self.assertIn("UNBUNDLED_NCCI_PTP_DENIAL", kinds)
        # every flag has citations
        for f in flags:
            self.assertTrue(f.get("citations"))
            self.assertTrue(f.get("detail"))
        # high/medium flags mean ok is False
        self.assertFalse(out["ok"])

    def test_appends_flags_to_hash_chained_ledger(self):
        with tempfile.TemporaryDirectory() as td:
            ledger = Path(td) / "x12_flags.jsonl"
            out = diff_x12_pair(SUBMITTED_837P, REMITTANCE_835, ledger_path=ledger, case_id="CASE-LEDGER")
            self.assertGreater(out["ledger_appended"], 0)
            self.assertTrue(ledger.exists())
            ok, code, reason = verify_chain_file(ledger)
            self.assertTrue(ok, (code, reason))
            rows = [json.loads(l) for l in ledger.read_text().splitlines() if l.strip()]
            self.assertEqual(len(rows), out["ledger_appended"])
            self.assertTrue(all(r["event"] == "x12_diff_flag" for r in rows))
            self.assertTrue(all(r["case_id"] == "CASE-LEDGER" for r in rows))
            # chain fields present
            self.assertTrue(all("entry_hash" in r and "prev_hash" in r for r in rows))

    def test_accepts_normalized_json_input(self):
        submitted = json.dumps({"claim_id":"C1","lines":[{"line_id":"1","cpt":"99213","modifiers":["25"],"charge_cents":15000}]})
        remittance = json.dumps({"claim_id":"C1","lines":[{"line_id":"1","cpt":"99213","modifiers":[],"charge_cents":15000,"paid_cents":5000,"allowed_cents":5000,"adjustments":[{"group":"CO","reason":"45","amount_cents":10000}]}]})
        out = diff_x12_pair(submitted, remittance)
        kinds = {f["flag"] for f in out["flags"]}
        self.assertIn("MISSING_MODIFIER_OVERRIDE", kinds)
        self.assertIn("SILENT_DOWNCODING_OR_UNDERALLOW", kinds)

    def test_wc_api_dispatch(self):
        p = {"submitted_837p": SUBMITTED_837P, "remittance_835": REMITTANCE_835, "case_id": "CASE-API"}
        out = dispatch("x12_claim_diff", p)["result"]
        self.assertIn("flags", out)
        self.assertGreater(out["flag_count"], 0)
        self.assertFalse(out["ok"])


if __name__ == "__main__":
    unittest.main()
