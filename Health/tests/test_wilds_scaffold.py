"""Smoke tests for wilds scaffold modules (stdlib-only)."""

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "Health" / "src"


def load(name: str):
    import sys
    spec = importlib.util.spec_from_file_location(name, SRC / f"{name}.py")
    if spec is None or spec.loader is None:
        raise RuntimeError(name)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


class TestWildsScaffold(unittest.TestCase):
    def test_redaction_strips_phi_keys(self):
        m = load("intake_redact")
        clean, dropped = m.redact_payload({"member_id": "X", "claim_code": "NSA", "allowed_cents": 100})
        self.assertEqual(clean, {"allowed_cents": 100, "claim_code": "NSA"})
        self.assertEqual(dropped, ["member_id"])

    def test_denial_sim_deterministic(self):
        m = load("denial_sim")
        a = m.generate_variants("keystone-beta", 6)
        b = m.generate_variants("keystone-beta", 6)
        self.assertEqual(a, b)
        self.assertEqual(len(a), 6)

    def test_appeal_gate_fail_closed(self):
        m = load("appeal_packet_gate")
        res = m.build_packet_status(m.PacketSpec("CO-16", ("eob", "auth"), ("eob",)))
        self.assertFalse(res["ready"])
        self.assertEqual(res["missing_evidence"], ["auth"])

    def test_pack_oracle_blocks_expired(self):
        m = load("pack_oracle")
        self.assertFalse(m.evaluate_pack("2026Q4", True, 5, 1)["allowed"])

    def test_provenance_and_pack_hash_and_script(self):
        prov = load("provenance").attach_provenance("F1", "45 CFR 149", "excerpt")
        self.assertEqual(len(prov["excerpt_sha256"]), 64)
        h = __import__("hashlib").sha256(b"ok").hexdigest()
        self.assertTrue(load("rule_pack_import").verify_pack_bytes(b"ok", h))
        self.assertGreater(len(load("call_script").script_for("CO-16")), 0)

    def test_case_vault_hash_chain(self):
        m = load("case_vault")
        import tempfile
        from pathlib import Path as P
        with tempfile.TemporaryDirectory() as td:
            ledger = P(td) / "case.jsonl"
            h1 = m.append_event(ledger, {"action": "called_payer"})
            h2 = m.append_event(ledger, {"action": "sent_appeal"}, prev_hash=h1)
            self.assertTrue(m.verify_ledger(ledger))
            self.assertNotEqual(h1, h2)


if __name__ == "__main__":
    unittest.main()
