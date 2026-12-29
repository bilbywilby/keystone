import json
import os
import stat
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from keystone_dispute.ledger import (
    GENESIS,
    atomic_write_bytes,
    blend_anchors,
    chain_events,
    compute_staleness_decay,
    compute_variance,
    verify_chain,
    verify_manifest_sha256,
)


class KeystoneDisputeLedgerTests(unittest.TestCase):
    def test_atomic_write_sets_0600_and_refuses_symlink(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            target = td / "ledger.jsonl"
            atomic_write_bytes(target, b'{"ok":true}\n', mode=0o600)
            mode = stat.S_IMODE(target.stat().st_mode)
            self.assertEqual(mode, 0o600)

            real = td / "real.jsonl"
            real.write_bytes(b"original\n")
            link = td / "link.jsonl"
            os.symlink(real, link)
            with self.assertRaises(ValueError):
                atomic_write_bytes(link, b"tampered\n")
            self.assertEqual(real.read_bytes(), b"original\n")

    def test_chain_tamper_detected(self):
        events = chain_events([{"event_type": "LINE_FLAGGED", "billed_cents": 245000, "anchor_cents": 98000, "delta_pct": "1.5000"}], prev_hash=GENESIS)
        ok, errs = verify_chain(events)
        self.assertTrue(ok)
        tampered = [dict(events[0])]
        tampered[0]["billed_cents"] = 1
        ok2, errs2 = verify_chain(tampered)
        self.assertFalse(ok2)
        self.assertTrue(errs2)

    def test_variance_and_staleness(self):
        var = compute_variance(245000, 98000, threshold_pct=Decimal("0.10"))
        self.assertTrue(var["flagged"])
        self.assertEqual(var["delta_pct"], "1.5000")
        self.assertEqual(compute_staleness_decay(0), Decimal("1"))
        self.assertEqual(compute_staleness_decay(2000), Decimal("0.25"))
        with self.assertRaises(ValueError):
            compute_staleness_decay(-1)

    def test_blend_anchors(self):
        out = blend_anchors([
            {"source": "CASH_MRF", "cents": 10000, "stale_days": 30},
            {"source": "OLD_MEDIAN", "cents": 20000, "stale_days": 730},
        ])
        self.assertEqual(out["anchor_stale_days"], 30)
        self.assertEqual(out["confidence"], "HIGH")
        self.assertTrue(out["anchor_source"].startswith("BLEND_2:"))

    def test_verify_manifest_sha256(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            p = td / "packet.json"
            p.write_bytes(b'{"ok":true}')
            manifest = td / "MANIFEST.sha256"
            import hashlib
            digest = hashlib.sha256(p.read_bytes()).hexdigest()
            manifest.write_text(f"{digest}  packet.json\n", encoding="utf-8")
            ok, errs = verify_manifest_sha256(manifest, td)
            self.assertTrue(ok)
            p.write_bytes(b'{"ok":false}')
            ok2, errs2 = verify_manifest_sha256(manifest, td)
            self.assertFalse(ok2)


if __name__ == "__main__":
    unittest.main()
