import unittest
from keystone_dispute.vendor_state import VendorTransitionError, current_vendor_state, validate_vendor_transition


class VendorFsmTests(unittest.TestCase):
    def test_valid_lifecycle(self):
        events = []
        t1 = validate_vendor_transition(events, "DISPUTE_SENT", line_id="L1")
        self.assertEqual((t1.from_state, t1.to_state), ("UNSENT", "DISPUTE_SENT"))
        events.append({"event_type": "DISPUTE_SENT", "line_id": "L1"})
        t2 = validate_vendor_transition(events, "VENDOR_REPLY", line_id="L1", disposition="COUNTER", counter_offer_cents=120000)
        self.assertEqual(t2.to_state, "COUNTER_OFFERED")
        events.append({"event_type": "VENDOR_REPLY", "line_id": "L1", "disposition": "COUNTER"})
        t3 = validate_vendor_transition(events, "SETTLEMENT_CLOSED", line_id="L1", settled_cents=107800, proof_sha256="a" * 64)
        self.assertEqual(t3.to_state, "SETTLEMENT_CLOSED")
        events.append({"event_type": "SETTLEMENT_CLOSED", "line_id": "L1"})
        self.assertEqual(current_vendor_state(events, "L1"), "SETTLEMENT_CLOSED")
        with self.assertRaises(VendorTransitionError):
            validate_vendor_transition(events, "DISPUTE_SENT", line_id="L1")

    def test_rejects_bad_transitions(self):
        with self.assertRaises(VendorTransitionError):
            validate_vendor_transition([], "SETTLEMENT_CLOSED", line_id="L1", settled_cents=1, proof_sha256="a" * 64)
        with self.assertRaises(VendorTransitionError):
            validate_vendor_transition([{"event_type": "DISPUTE_SENT", "line_id": "L1"}], "VENDOR_REPLY", line_id="L1", disposition="COUNTER")


if __name__ == "__main__":
    unittest.main()
