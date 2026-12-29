from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from wildcards import wc_api
from wildcards.wc_api import dispatch

ROOT = Path(__file__).resolve().parents[2]


class WcApiTests(unittest.TestCase):
    def test_unknown_action_suggests_close_match(self):
        with self.assertRaises(ValueError) as ctx:
            dispatch("contradiction_detect", {})
        self.assertIn("Did you mean", str(ctx.exception))
        self.assertIn("contradiction_detector", str(ctx.exception))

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
        self.assertTrue(any(f.get('code') == 'UNVERIFIED_CONTRACT_TERM' for f in cv.get('contract_term_flags', [])))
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

    def test_preflight_policy_then_packet_build(self) -> None:
        policy = dispatch('preflight_policy', {
            'payload': {'packet_request': {'claim_id_hash':'h1','template_id':'A-1','finding_ids':['f1'],'evidence_ids':['e1'],'notes':'clean'}, 'draft_text':'Neutral factual dispute.', 'cohort_size':10},
            'policy': {'gatekeeper_block':'block'}
        })['result']
        self.assertTrue(policy['ok'])
        built = dispatch('dispute_packet_build', {
            'request': {'claim_id_hash':'h1','template_id':'A-1','finding_ids':['f1'],'evidence_ids':['e1'],'notes':'clean'},
            'preflight': True,
            'draft_text': 'Neutral factual dispute.',
            'cohort_size': 10,
        })['result']
        self.assertTrue(built['ok'])

    def test_contract_snapshot_defaults_and_drift(self) -> None:
        d = dispatch('wildcard_contract_snapshot', {'repo_root': '.'})['result']
        self.assertEqual(d['schema_version'], '1.1')
        self.assertTrue(d['replay_ok'])
        self.assertIn('wildcard_contract_snapshot', d['actions'])
        self.assertIn('fixture_rule_drift_matrix', d['actions'])
        self.assertTrue(d['snapshot_sha256'])
        # backward compat with explicit args
        d2 = dispatch('wildcard_contract_snapshot', {'repo_root': '.', 'actions': ['wc10_replay'], 'fixture_paths': ['wildcards/fixtures/wc_golden_vectors.json']})['result']
        self.assertEqual(d2['schema_version'], '1.1')
        self.assertEqual(d2['actions'], ['wc10_replay'])
        # deterministic key ordering for snapshot hash
        copy = dict(d2)
        digest = copy.pop('snapshot_sha256')
        self.assertEqual(digest, hashlib.sha256(json.dumps(copy, sort_keys=True, separators=(',',':')).encode('utf-8')).hexdigest())

    def test_cli_error_shape(self) -> None:
        proc = subprocess.run(
            [sys.executable, '-m', 'wildcards.wc_api', '--action', 'nope_action'],
            input='{}',
            text=True, capture_output=True, cwd=str(ROOT),
        )
        self.assertEqual(proc.returncode, 2)
        out = json.loads(proc.stdout)
        self.assertFalse(out['ok'])
        self.assertEqual(out['error']['type'], 'ValueError')
        self.assertIn('unknown action: nope_action', out['error']['message'])
        self.assertEqual(out['action'], 'nope_action')

    def test_cli_input_dash_and_output_dash(self) -> None:
        proc = subprocess.run(
            [sys.executable, '-m', 'wildcards.wc_api', '--action', 'to_cents', '--input', '-', '--output', '-'],
            input='{"value":"12.34"}',
            text=True, capture_output=True, cwd=str(ROOT),
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        self.assertEqual(out['result']['cents'], 1234)

    def test_cli_missing_input_file_structured_error(self) -> None:
        missing = ROOT / 'wildcards/tests/fixtures/does_not_exist_input.json'
        proc = subprocess.run(
            [sys.executable, '-m', 'wildcards.wc_api', '--action', 'to_cents', '--input', str(missing)],
            input='',
            text=True, capture_output=True, cwd=str(ROOT),
        )
        self.assertEqual(proc.returncode, 2)
        out = json.loads(proc.stdout)
        self.assertFalse(out['ok'])
        self.assertEqual(out['action'], 'to_cents')
        self.assertEqual(out['error']['type'], 'FileNotFoundError')

    def test_cli_list_actions(self) -> None:
        proc = subprocess.run(
            [sys.executable, '-m', 'wildcards.wc_api', '--list-actions'],
            input='',
            text=True, capture_output=True, cwd=str(ROOT),
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        self.assertTrue(out['ok'])
        self.assertIn('to_cents', out['actions'])
        self.assertIn('wildcard_contract_snapshot', out['actions'])
        self.assertEqual(out['action_count'], len(set(out['actions'])))

    def test_cli_missing_action_structured_error(self) -> None:
        proc = subprocess.run(
            [sys.executable, '-m', 'wildcards.wc_api'],
            input='{}',
            text=True, capture_output=True, cwd=str(ROOT),
        )
        self.assertEqual(proc.returncode, 2)
        out = json.loads(proc.stdout)
        self.assertFalse(out['ok'])
        self.assertEqual(out['error']['type'], 'ValueError')

    def test_supported_actions_match_dispatch(self) -> None:
        src = (ROOT / 'wildcards/wc_api.py').read_text(encoding='utf-8')
        import re
        dispatch_actions = set(re.findall(r"if action == ['\"]([^'\"]+)['\"]:", src))
        self.assertEqual(dispatch_actions, set(wc_api.SUPPORTED_ACTIONS))
        self.assertEqual(len(wc_api.SUPPORTED_ACTIONS), len(set(wc_api.SUPPORTED_ACTIONS)))

    def test_list_actions_describe_backward_compatible(self) -> None:
        base = subprocess.run([sys.executable, '-m', 'wildcards.wc_api', '--list-actions'], text=True, capture_output=True, cwd=str(ROOT))
        self.assertEqual(base.returncode, 0, base.stderr)
        d = json.loads(base.stdout)
        self.assertEqual(sorted(d.keys()), ['action_count', 'actions', 'ok'])

        desc = subprocess.run([sys.executable, '-m', 'wildcards.wc_api', '--list-actions', '--describe', '--lang', 'en'], text=True, capture_output=True, cwd=str(ROOT))
        self.assertEqual(desc.returncode, 0, desc.stderr)
        d2 = json.loads(desc.stdout)
        self.assertEqual(d2['ok'], True)
        self.assertEqual(d2['action_count'], len(d2['actions']))
        self.assertEqual(d2['schema_version'], '1.1')
        self.assertEqual(d2['lang'], 'en')
        self.assertEqual(set(d2['descriptions'].keys()), set(d2['actions']))
        sample = d2['descriptions']['to_cents']
        for k in ['label','summary','talkback','category','statute_refs','requires_cents','unverified_term_policy']:
            self.assertIn(k, sample)

    def test_list_actions_describe_es_and_invalid_lang(self) -> None:
        es = subprocess.run([sys.executable, '-m', 'wildcards.wc_api', '--list-actions', '--describe', '--lang', 'es'], text=True, capture_output=True, cwd=str(ROOT))
        self.assertEqual(es.returncode, 0, es.stderr)
        d = json.loads(es.stdout)
        self.assertEqual(d['lang'], 'es')
        self.assertIn('to_cents', d['descriptions'])

        bad = subprocess.run([sys.executable, '-m', 'wildcards.wc_api', '--list-actions', '--describe', '--lang', 'fr'], text=True, capture_output=True, cwd=str(ROOT))
        self.assertEqual(bad.returncode, 2)
        err = json.loads(bad.stdout)
        self.assertFalse(err['ok'])
        self.assertEqual(err['error']['type'], 'ValueError')
        self.assertIn('supported', err['error']['message'])
        self.assertEqual(err.get('supported_langs'), ['en', 'es'])

    def test_action_registry_parity(self) -> None:
        from wildcards.action_registry import ACTION_METADATA, SUPPORTED_LANGS
        self.assertEqual(set(ACTION_METADATA.keys()), set(wc_api.SUPPORTED_ACTIONS))
        for action, langs in ACTION_METADATA.items():
            self.assertEqual(set(langs.keys()), set(SUPPORTED_LANGS), action)
            for lang, meta in langs.items():
                for k in ['label','summary','talkback','category','statute_refs','requires_cents','unverified_term_policy']:
                    self.assertIn(k, meta, (action, lang))
                self.assertIsInstance(meta['statute_refs'], list)
                self.assertIsInstance(meta['requires_cents'], bool)
                self.assertTrue(meta['label'])
                self.assertTrue(meta['summary'])

    def test_cli_malformed_json_error_shape(self) -> None:
        proc = subprocess.run(
            [sys.executable, '-m', 'wildcards.wc_api', '--action', 'to_cents'],
            input='{not json',
            text=True, capture_output=True, cwd=str(ROOT),
        )
        self.assertEqual(proc.returncode, 2)
        out = json.loads(proc.stdout)
        self.assertFalse(out['ok'])
        self.assertEqual(out['action'], 'to_cents')
        self.assertEqual(out['error']['type'], 'JSONDecodeError')
        self.assertIn('message', out['error'])

    def test_snapshot_missing_fixture_clear_error(self) -> None:
        with self.assertRaises(FileNotFoundError):
            dispatch('wildcard_contract_snapshot', {'repo_root': '.', 'fixture_paths': ['wildcards/fixtures/does_not_exist.json']})

    def test_dispatch_rejects_non_object_payload(self) -> None:
        with self.assertRaises(ValueError):
            dispatch('to_cents', ['not', 'a', 'dict'])  # type: ignore[arg-type]

    def test_cli_non_dict_stdin_payloads_return_exit_2(self) -> None:
        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        existing_pp = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = (
            str(ROOT) if not existing_pp else f"{ROOT}{os.pathsep}{existing_pp}"
        )

        cases = (
            ("list", '["not", "an", "object"]'),
            ("int", "42"),
            ("string", '"hello"'),
            ("null", "null"),
            ("bool_true", "true"),
            ("bool_false", "false"),
            ("trailing_garbage", '{"ok": true} trailing_garbage'),
        )

        for label, raw_payload in cases:
            with self.subTest(payload_type=label):
                proc = subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "wildcards.wc_api",
                        "--action",
                        "to_cents",
                        "--input",
                        "-",
                    ],
                    input=raw_payload,
                    text=True,
                    capture_output=True,
                    cwd=str(ROOT),
                    env=env,
                    check=False,
                )

                self.assertEqual(proc.returncode, 2, msg=proc.stderr)
                data = json.loads(proc.stdout)
                self.assertIsInstance(data, dict)
                self.assertIs(data.get("ok"), False)
                self.assertEqual(data.get("action"), "to_cents")

                err = data.get("error")
                self.assertIsInstance(err, dict)
                self.assertIsInstance(err.get("type"), str)
                self.assertTrue(err["type"])
                self.assertIsInstance(err.get("message"), str)
                self.assertTrue(err["message"])


if __name__ == '__main__':
    unittest.main()
