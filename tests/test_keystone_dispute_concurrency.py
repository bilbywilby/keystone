import json
import multiprocessing as mp
import os
import unittest
from pathlib import Path
import tempfile

from keystone_dispute.ledger import GENESIS, append_chained_event_locked, read_jsonl, verify_chain


def _worker_append(ledger_str: str, worker_id: int, count_per_worker: int):
    ledger_path = Path(ledger_str)
    ids = []
    for seq in range(count_per_worker):
        event_id = f"evt_w{worker_id}_{seq}"
        append_chained_event_locked(
            ledger_path,
            {
                "event_id": event_id,
                "event_type": "LINE_FLAGGED",
                "line_id": f"ln_{worker_id}_{seq}",
                "billed_cents": 15000 + seq,
                "anchor_cents": 10000,
                "delta_pct": "0.5000",
                "flagged": True,
            },
            verify_existing=True,
        )
        ids.append(event_id)
    return ids


class KeystoneDisputeConcurrencyTests(unittest.TestCase):
    def test_concurrent_append_locked_preserves_chain(self):
        ctx = mp.get_context("fork") if hasattr(os, "fork") else mp.get_context("spawn")
        with tempfile.TemporaryDirectory() as td:
            ledger_path = Path(td) / "dispute_ledger.jsonl"
            workers = 4
            per_worker = 5
            with ctx.Pool(processes=workers) as pool:
                results = [pool.apply_async(_worker_append, (str(ledger_path), wid, per_worker)) for wid in range(workers)]
                ids = []
                for r in results:
                    ids.extend(r.get(timeout=30))
            events = read_jsonl(ledger_path)
            ok, errs = verify_chain(events)
            self.assertTrue(ok, errs)
            self.assertEqual(len(events), workers * per_worker)
            self.assertEqual({e["event_id"] for e in events}, set(ids))
            prev = GENESIS
            for e in events:
                self.assertEqual(e["prev_event_hash"], prev)
                prev = e["event_hash"]


if __name__ == "__main__":
    unittest.main()
