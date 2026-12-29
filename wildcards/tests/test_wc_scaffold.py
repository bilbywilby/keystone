from __future__ import annotations

import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from wildcards.pipeline import export_replay_bundle
from wildcards.wc01_fee_diff import FeeRow, diff_fee_pack
from wildcards.wc02_reconcile_graph import reconcile_claim_eob
from wildcards.wc03_statutory_clock import evaluate_clocks
from wildcards.wc04_ocr_quarantine import quarantine_ocr_span
from wildcards.wc05_redaction_diffs import scrub_records
from wildcards.wc06_oon_sb1071 import simulate_oon_exposure
from wildcards.wc07_fap_preflight import evaluate_fap_eligibility
from wildcards.wc08_vault_sync import build_hash_chain, verify_hash_chain
from wildcards.wc09_gatekeeper import lint_report_text
from wildcards.wc10_replay_harness import run_golden_replay


class WildcardScaffoldTests(unittest.TestCase):
    def test_golden_replay_all_pass(self) -> None:
        results = run_golden_replay()
        self.assertTrue(all(results.values()), results)

    def test_hash_chain_detects_tamper(self) -> None:
        entries = [{"claim": "C1"}, {"claim": "C2"}]
        chain = build_hash_chain(entries)
        self.assertTrue(verify_hash_chain(chain, entries))
        self.assertFalse(verify_hash_chain(chain, [{"claim": "C1"}, {"claim": "TAMPERED"}]))

    def test_oon_negative_rejected(self) -> None:
        with self.assertRaises(ValueError):
            simulate_oon_exposure(-1, 100, 0)

    def test_manifest_export(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            manifest = export_replay_bundle(Path(td))
            self.assertTrue(manifest.exists())
            text = manifest.read_text(encoding="utf-8")
            self.assertIn("replay_report.json", text)
            # manifest format: "<sha256>  <relpath>"
            line = [l for l in text.splitlines() if l.strip()][0]
            digest, rel = line.split("  ", 1)
            self.assertEqual(len(digest), 64)
            self.assertEqual(rel, "replay_report.json")

    def test_parity_golden_vector_matches_real_modules(self) -> None:
        """Drift guard: wc10/pipeline golden vector must match real wc01-wc09 modules."""
        fee = diff_fee_pack([FeeRow("99213", 9200)], [FeeRow("99213", 9500, "PTP_WARN")])
        rec = reconcile_claim_eob([{"cpt": "99213", "billed_cents": 18000, "allowed_cents": 9500}])
        clocks = evaluate_clocks(date(2026, 1, 10), date(2026, 6, 1))
        ocr = quarantine_ocr_span("Total $180.00", dpi=300)
        red = scrub_records([{"member_id": "M1"} for _ in range(5)], salt=b"0123456789abcdef")
        oon = simulate_oon_exposure(50000, 20000, 15000, sb1071_cap_cents=10000)
        fap = evaluate_fap_eligibility(2500000, 4000000, eca_complete=False)
        chain = build_hash_chain([{"claim": "C1"}])
        gate = lint_report_text("Disputing coding variance under PA rules.", cohort_size=5)
        expected = {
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
        self.assertEqual(run_golden_replay(), expected)
        with tempfile.TemporaryDirectory() as td:
            manifest = export_replay_bundle(Path(td))
            report = (Path(td) / "replay_report.json").read_text(encoding="utf-8")
            self.assertIn('"wc01_ok":true', report.replace(" ", ""))
            self.assertTrue(manifest.exists())

    def test_real_world_edge_vectors(self) -> None:
        # wc01: unchanged code should not appear as changed; removed/added reported
        diff = diff_fee_pack([FeeRow("99213", 9200), FeeRow("99214", 10000)], [FeeRow("99213", 9200), FeeRow("97110", 5000)])
        self.assertEqual(diff["changed"], [])
        self.assertEqual(diff["added"][0]["code"], "97110")
        self.assertEqual(diff["removed"][0]["code"], "99214")

        # wc02: duplicate CPT billed mismatch + unverified vob term
        rec = reconcile_claim_eob([
            {"cpt": "99213", "billed_cents": 18000, "allowed_cents": 9500, "vob_status": "UNVERIFIED_CONTRACT_TERM"},
            {"cpt": "99213", "billed_cents": 19000, "allowed_cents": 9500},
        ])
        reasons = {c["reason"] for c in rec["conflicts"]}
        self.assertIn("duplicate_cpt_billed_mismatch", reasons)
        self.assertIn("unverified_vob_term", reasons)

        # wc03: tolling extends due dates; negative toll rejected
        base = evaluate_clocks(date(2026, 1, 10), date(2026, 6, 1), toll_days=0)
        tolled = evaluate_clocks(date(2026, 1, 10), date(2026, 6, 1), toll_days=10)
        self.assertGreater(tolled["appeal_days_remaining"], base["appeal_days_remaining"])
        self.assertFalse(tolled["pa_sol_expired"])
        with self.assertRaises(ValueError):
            evaluate_clocks(date(2026, 1, 10), date(2026, 6, 1), toll_days=-1)

        # wc04: bidi control is quarantined and stripped; low DPI flagged
        out = quarantine_ocr_span("Total\u202e 18.00", dpi=150, rotation_deg=90)
        self.assertTrue(out["quarantined"])
        self.assertIn("bidi_control_detected", out["reasons"])
        self.assertIn("low_dpi", out["reasons"])
        self.assertIn("skewed_rotation", out["reasons"])
        self.assertNotIn("\u202e", out["sanitized_text"])

        # wc05: k-anonymity boundary and short salt rejection
        small = scrub_records([{"member_id": "M1", "name": "A"} for _ in range(4)], salt=b"0123456789abcdef")
        self.assertFalse(small["k_anonymous_ok"])
        self.assertTrue(all(v.startswith("HMAC_") for v in [r["member_id"] for r in small["records"]]))
        with self.assertRaises(ValueError):
            scrub_records([{"member_id": "M1"}], salt=b"short")

        # wc06: Act 252 disclosure zeroes balance bill; cap limits protected liability
        disclosed = simulate_oon_exposure(50000, 20000, 15000, has_act252_disclosure=True)
        self.assertEqual(disclosed["nsa_balance_bill_cents"], 0)
        capped = simulate_oon_exposure(50000, 20000, 15000, sb1071_cap_cents=5000)
        self.assertEqual(capped["protected_liability_cents"], 5000)
        self.assertEqual(capped["disputable_delta_cents"], 10000)

        # wc07: ineligible income means no hold recommendation
        ineligible = evaluate_fap_eligibility(5000000, 4000000, eca_complete=False)
        self.assertFalse(ineligible["fap_eligible"])
        self.assertFalse(ineligible["billing_hold_recommended"])

        # wc09: forbidden phrase or small cohort fails gate
        bad = lint_report_text("This is a fraudulent scheme.", cohort_size=10)
        self.assertFalse(bad["passed"])
        small_cohort = lint_report_text("Neutral wording.", cohort_size=2, min_k=5)
        self.assertTrue(small_cohort["disclosure_violation"])

    def test_manifest_permissions_and_order(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            # two files to confirm sorted order
            (root / "b.json").write_bytes(b"b\n")
            (root / "a.json").write_bytes(b"a\n")
            from wildcards.common import write_manifest
            manifest = write_manifest(root, ["b.json", "a.json"])
            lines = manifest.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            self.assertTrue(lines[0].endswith("  a.json"))
            self.assertTrue(lines[1].endswith("  b.json"))
            mode = manifest.stat().st_mode & 0o777
            self.assertEqual(mode, 0o600)

    def test_manifest_refuses_symlink(self) -> None:
        from wildcards.common import write_manifest
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            target = root / "real.json"
            target.write_bytes(b"{}\n")
            link = root / "link.json"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks not supported")
            with self.assertRaises(ValueError):
                write_manifest(root, ["link.json"])



class PANSARegressionFixturesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.fixture_path = Path(__file__).resolve().parent / "fixtures" / "pa_nsa_vectors.json"
        self.vectors = json.loads(self.fixture_path.read_text(encoding="utf-8"))

    def test_pa_nsa_fixture_vectors(self) -> None:
        fee = self.vectors["fee_diff"]
        diff = diff_fee_pack([FeeRow(**r) for r in fee["previous"]], [FeeRow(**r) for r in fee["current"]])
        self.assertTrue(any(c["code"] == "99214" and c["delta_cents"] == 270 for c in diff["changed"]))
        self.assertTrue(any(c["code"] == "36415" and c["ptp_changed"] for c in diff["changed"]))

        clock = self.vectors["statutory_clock"]
        ev = evaluate_clocks(date.fromisoformat(clock["service_date"]), date.fromisoformat(clock["as_of"]), toll_days=clock["toll_days"], appeal_window_days=clock["appeal_window_days"], pa_sol_years=clock["pa_sol_years"])
        self.assertFalse(ev["pa_sol_expired"])
        self.assertGreater(ev["appeal_days_remaining"], 0)

        ocr = self.vectors["ocr_quarantine"]
        bidi = quarantine_ocr_span(ocr["bidi_sample"], dpi=300, rotation_deg=0)
        low = quarantine_ocr_span(ocr["homoglyph_sample"], dpi=ocr["low_dpi"], rotation_deg=ocr["rotation_deg"])
        self.assertTrue(bidi["quarantined"])
        self.assertIn("bidi_control_detected", bidi["reasons"])
        self.assertTrue(low["quarantined"])
        self.assertIn("low_dpi", low["reasons"])
        self.assertIn("skewed_rotation", low["reasons"])

        cohort = self.vectors["cohort_scrub"]
        scrub = scrub_records(cohort["records"], salt=cohort["salt"].encode("utf-8"), min_cohort_k=cohort["min_k"])
        self.assertTrue(scrub["k_anonymous_ok"])
        self.assertEqual(scrub["cohort_size"], 5)
        self.assertTrue(all(v["member_id"].startswith("HMAC_") for v in scrub["records"]))

        oon = self.vectors["oon_sb1071"]
        sim = simulate_oon_exposure(oon["billed_cents"], oon["qpa_cents"], oon["plan_paid_cents"], sb1071_cap_cents=oon["sb1071_cap_cents"])
        self.assertEqual(sim["nsa_balance_bill_cents"], 229400)
        self.assertEqual(sim["protected_liability_cents"], 100000)
        self.assertEqual(sim["disputable_delta_cents"], 129400)

    def test_replay_pipeline_parity_and_tamper(self) -> None:
        harness = run_golden_replay()
        with tempfile.TemporaryDirectory() as td:
            manifest = export_replay_bundle(Path(td))
            report = json.loads((Path(td) / "replay_report.json").read_text(encoding="utf-8"))
            self.assertTrue(manifest.exists())
        self.assertEqual(harness, report)
        self.assertTrue(all(harness.values()))

        chain = build_hash_chain([{"claim": "C1"}, {"claim": "C2"}, {"claim": "C3"}])
        self.assertTrue(verify_hash_chain(chain, [{"claim": "C1"}, {"claim": "C2"}, {"claim": "C3"}]))
        tampered = [dict(x) for x in chain]
        tampered[1] = dict(tampered[1])
        tampered[1]["hash"] = "0" * 64
        self.assertFalse(verify_hash_chain(tampered, [{"claim": "C1"}, {"claim": "C2"}, {"claim": "C3"}]))

    def test_manifest_export_permissions_and_symlink_refusal(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            manifest = export_replay_bundle(root)
            mode = manifest.stat().st_mode & 0o777
            self.assertEqual(mode, 0o600)
            lines = manifest.read_text(encoding="utf-8").splitlines()
            rels = [line.split("  ", 1)[1] for line in lines]
            self.assertEqual(rels, sorted(rels))
            for line in lines:
                digest, rel = line.split("  ", 1)
                target = root / rel
                self.assertFalse(target.is_symlink())
                import hashlib
                actual = hashlib.sha256(target.read_bytes()).hexdigest()
                self.assertEqual(digest, actual)


if __name__ == "__main__":
    unittest.main()

