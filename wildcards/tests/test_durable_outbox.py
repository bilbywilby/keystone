import json
import tempfile
import unittest
from pathlib import Path

from wildcards.durable_outbox import DurableJsonlOutbox, OutboxConflictError, OutboxLimitError


class DurableJsonlOutboxTests(unittest.TestCase):
    def test_idempotent_enqueue_and_conflict_quarantine(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            box = DurableJsonlOutbox(Path(tmp))
            r1 = box.enqueue("claim-1", {"amount_cents": 12500})
            r2 = box.enqueue("claim-1", {"amount_cents": 12500})
            self.assertEqual(r1["seq"], r2["seq"])

            with self.assertRaises(OutboxConflictError):
                box.enqueue("claim-1", {"amount_cents": 99900})

            quarantine_lines = box.quarantine_path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(quarantine_lines), 1)
            self.assertEqual(json.loads(quarantine_lines[0])["reason"], "IDEMPOTENCY_CONFLICT")

    def test_deterministic_replay_and_retry_to_dead(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            box = DurableJsonlOutbox(Path(tmp), max_attempts=2)
            box.enqueue("k-2", {"n": 2})
            box.enqueue("k-1", {"n": 1})

            seen: list[str] = []

            def flaky_handler(rec: dict) -> bool:
                seen.append(rec["idempotency_key"])
                return rec["idempotency_key"] == "k-1"

            s1 = box.replay_pending(flaky_handler)
            self.assertEqual(seen, ["k-1", "k-2"])
            self.assertEqual((s1.processed, s1.acked, s1.failed), (2, 1, 1))

            seen.clear()
            s2 = box.replay_pending(flaky_handler)
            self.assertEqual(seen, ["k-2"])
            self.assertEqual((s2.skipped_acked, s2.failed), (1, 1))

            # Second failure transitions k-2 to DEAD; third replay skips both.
            seen.clear()
            s3 = box.replay_pending(flaky_handler)
            self.assertEqual(seen, [])
            self.assertEqual(s3.processed, 0)

    def test_compaction_preserves_pending_and_quarantines_corrupt_tail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            box = DurableJsonlOutbox(Path(tmp))
            box.enqueue("k-1", {"v": 1})
            box.enqueue("k-2", {"v": 2})
            box.ack("k-1")

            # Simulate truncated/corrupt tail left by a crash.
            with box.ledger_path.open("ab") as fh:
                fh.write(b'{"seq":99,"idempotency_key":"broken"')

            stats = box.compact(drop_acked=True)
            self.assertEqual(stats["kept"], 1)
            self.assertEqual(stats["quarantined"], 1)
            self.assertEqual(list(box.pending_keys()), ["k-2"])

    def test_max_line_bytes_enforced(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            box = DurableJsonlOutbox(Path(tmp), max_line_bytes=120)
            with self.assertRaises(OutboxLimitError):
                box.enqueue("oversized", {"blob": "x" * 500})


if __name__ == "__main__":
    unittest.main()
