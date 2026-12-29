from __future__ import annotations

from datetime import date

from .wc01_fee_diff import FeeRow, diff_fee_pack
from .wc02_reconcile_graph import reconcile_claim_eob
from .wc03_statutory_clock import evaluate_clocks
from .wc04_ocr_quarantine import quarantine_ocr_span
from .wc05_redaction_diffs import scrub_records
from .wc06_oon_sb1071 import simulate_oon_exposure
from .wc07_fap_preflight import evaluate_fap_eligibility
from .wc08_vault_sync import build_hash_chain, verify_hash_chain
from .wc09_gatekeeper import lint_report_text


def run_golden_replay(salt: bytes = b"0123456789abcdef") -> dict[str, bool]:
    fee = diff_fee_pack([FeeRow("99213", 9200)], [FeeRow("99213", 9500, "PTP_WARN")])
    rec = reconcile_claim_eob([{"cpt": "99213", "billed_cents": 18000, "allowed_cents": 9500}])
    clocks = evaluate_clocks(date(2026, 1, 10), date(2026, 6, 1))
    ocr = quarantine_ocr_span("Total $180.00", dpi=300)
    red = scrub_records([{"member_id": "M1"} for _ in range(5)], salt=salt)
    oon = simulate_oon_exposure(50000, 20000, 15000, sb1071_cap_cents=10000)
    fap = evaluate_fap_eligibility(2500000, 4000000, eca_complete=False)
    chain = build_hash_chain([{"claim": "C1"}])
    gate = lint_report_text("Disputing coding variance under PA rules.", cohort_size=5)

    return {
        "wc01_ok": len(fee["changed"]) == 1,
        "wc02_ok": rec["conflicts"] == [],
        "wc03_ok": clocks["appeal_days_remaining"] > 0,
        "wc04_ok": ocr["quarantined"] is False,
        "wc05_ok": red["k_anonymous_ok"] is True,
        "wc06_ok": oon["disputable_delta_cents"] == 5000,
        "wc07_ok": fap["billing_hold_recommended"] is True,
        "wc08_ok": verify_hash_chain(chain, [{"claim": "C1"}]),
        "wc09_ok": gate["passed"] is True,
    }
