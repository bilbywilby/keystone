from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

from wildcards.wc_api import dispatch

ROOT = Path(__file__).resolve().parents[2]


class WcApiTests(unittest.TestCase):
    def test_golden_vectors(self) -> None:
        data = json.loads((ROOT / 'wildcards/fixtures/wc_golden_vectors.json').read_text(encoding='utf-8'))
        for vec in data['vectors']:
            out = dispatch(vec['action'], vec['payload'])
            result = out['result']
            for k, v in vec['expect'].items():
                self.assertEqual(result[k], v, (vec['action'], k))

    def test_to_cents_and_replay(self) -> None:
        self.assertEqual(dispatch('to_cents', {'value': '12.34'})['result']['cents'], 1234)
        replay = dispatch('wc10_replay', {'salt': '0123456789abcdef'})['result']
        self.assertTrue(all(replay.values()))

    def test_cli_smoke(self) -> None:
        proc = subprocess.run(
            [sys.executable, '-m', 'wildcards.wc_api', '--action', 'wc07_fap'],
            input='{"household_income_cents":2500000,"fpl_threshold_cents":4000000,"eca_complete":false}',
            text=True, capture_output=True, cwd=str(ROOT), check=True,
        )
        out = json.loads(proc.stdout)
        self.assertTrue(out['result']['fap_eligible'])

    def test_bridges(self) -> None:
        cv = dispatch('bridge_cost_variance', {'billed_cents':10000,'allowed_cents':8000,'paid_cents':2000})['result']
        self.assertTrue(cv['integrity_ok'])
        clock = dispatch('bridge_sol_clock', {'claim': {'claim_id':'C1','appeal_kind':'PA_MA','notice_date':'2026-01-15'}})['result']
        self.assertEqual(clock['anchor'], '2026-01-15')
        tl = dispatch('bridge_timeline', {'claim': {'claim_id':'C1','service_date':'2026-01-01'}, 'as_of':'2026-02-01', 'deadlines': {'sol_due':'2030-01-01'}})['result']
        self.assertEqual(tl['deadline_overall'], 'on_track')
        chain = dispatch('bridge_evidence_chain', {'items':[{'claim_id':'C1','kind':'eob','sha256':'abc'}], 'salt':'test-salt'})['result']
        ok = dispatch('bridge_evidence_chain', {'mode':'verify','receipt':chain, 'salt':'test-salt'})['result']
        self.assertTrue(ok['ok'])


if __name__ == '__main__':
    unittest.main()
