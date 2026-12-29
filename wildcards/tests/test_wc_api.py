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

    def test_dispute_packet_build_preflight_blocks(self) -> None:
        out = dispatch('dispute_packet_build', {
            'request': {'claim_id_hash':'h1','template_id':'A-1','finding_ids':['f1'],'evidence_ids':['e1'],'notes':'clean'},
            'preflight': True,
            'draft_text': 'This is a fraudulent scheme.',
            'cohort_size': 10,
        })['result']
        self.assertFalse(out['ok'])
        self.assertTrue(out['blocked'])
        self.assertIn('gatekeeper_block', out['preflight']['next_actions'])

    def test_dispute_packet_build_renders(self) -> None:
        out = dispatch('dispute_packet_build', {
            'request': {'claim_id_hash':'h1','template_id':'A-1','finding_ids':['f1'],'evidence_ids':['e1'],'notes':'clean'},
            'preflight': True,
            'draft_text': 'Neutral factual dispute.',
            'cohort_size': 10,
            'citations':[{'rule_id':'PA_SOL_4Y','statute':'PA','plain_summary':'x','source_ref':'y'}]
        })['result']
        self.assertTrue(out['ok'])
        self.assertIn('Dispute Packet (A-1)', out['body'])


if __name__ == '__main__':
    unittest.main()
