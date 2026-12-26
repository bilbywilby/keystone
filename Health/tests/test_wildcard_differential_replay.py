import unittest

from differential_replay import ReplayValidationError, replay_diff


def _row(
    claim_id: str,
    allowed: int = 10000,
    deductible: int = 2000,
    coinsurance: int = 1600,
    patient_resp: int = 3600,
    rules: list[str] | None = None,
    gpci: str = "1.000",
) -> dict:
    return {
        "claim_id": claim_id,
        "allowed_cents": allowed,
        "deductible_cents": deductible,
        "coinsurance_cents": coinsurance,
        "patient_resp_cents": patient_resp,
        "rules": rules if rules is not None else ["PA_SB_1071"],
        "gpci_multiplier": gpci,
    }


class DifferentialReplayMatrixTests(unittest.TestCase):
    def test_dr_01_exact_parity(self) -> None:
        base = [_row("c-1"), _row("c-2")]
        cand = [_row("c-1"), _row("c-2")]
        report = replay_diff(base, cand)
        self.assertEqual(report.status, "MATCH")
        self.assertEqual(report.matched, ("c-1", "c-2"))
        self.assertEqual(report.drifted, ())

    def test_dr_02_cent_and_rule_drift_detection(self) -> None:
        base = [_row("c-1", coinsurance=1600, gpci="1.000")]
        cand = [_row("c-1", coinsurance=1601, gpci="1.015", rules=["PA_SB_1071", "NSA_45CFR149"])]
        report = replay_diff(base, cand)
        self.assertEqual(report.status, "DRIFT")
        self.assertEqual(len(report.drifted), 1)
        delta = report.drifted[0]
        self.assertEqual(delta.claim_id, "c-1")
        self.assertEqual(delta.deltas_cents["coinsurance_cents"], 1)
        self.assertEqual(delta.rules_diff["added"], ["NSA_45CFR149"])
        self.assertEqual(delta.rules_diff["gpci_multiplier"], ["1.000", "1.015"])

    def test_dr_03_order_invariance_digest(self) -> None:
        r1 = _row("c-1")
        r2 = _row("c-2", coinsurance=2500)
        report_a = replay_diff([r1, r2], [r1, r2])
        report_b = replay_diff([r2, r1], [r2, r1])
        self.assertEqual(report_a.report_sha256, report_b.report_sha256)
        self.assertEqual(report_a.matched, ("c-1", "c-2"))

    def test_dr_04_malformed_fixture_rejected_fail_closed(self) -> None:
        bad_bool = [_row("c-1", coinsurance=True)]  # type: ignore[arg-type]
        with self.assertRaises(ReplayValidationError):
            replay_diff(bad_bool, bad_bool)

        missing_id = [{"allowed_cents": 1000}]
        with self.assertRaises(ReplayValidationError):
            replay_diff(missing_id, missing_id)

    def test_dr_05_pii_guard_rejects_raw_fields(self) -> None:
        row_with_pii = _row("c-1") | {"ssn": "123-45-6789"}
        with self.assertRaises(ReplayValidationError):
            replay_diff([row_with_pii], [_row("c-1")])


if __name__ == "__main__":
    unittest.main()
