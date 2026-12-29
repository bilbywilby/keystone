import json
import unittest
from datetime import date
from pathlib import Path

from wildcards import (
    alert_aggregator,
    atomic_io,
    bundle_attest,
    bundle_chain,
    claim_audit,
    claim_index,
    disclosure_check,
    dispute_compiler,
    drift_sentinel,
    durable_outbox,
    eob_ledger,
    evidence_chain,
    hash_chain,
    intake_bounds,
    jsonl_ledger,
    nsa_guard,
    outlier_consensus,
    outbox,
    outpatient_cap,
    pa_rating,
    pii_guard,
    pricing_explain,
    rationale_guard,
    repro_check,
    rule_pack_history,
    sol_clock_trap,
    statute_graph,
    triage_view,
)

class TestWildcards(unittest.TestCase):
    def test_01_statute_graph(self):
        info = statute_graph.explain_denial("CO-96", None)
        self.assertEqual(info["deadline_key"], "coverage_appeal_or_external_review")

    def test_02_adversarial_fixture_loads(self):
        data = json.loads((Path("wildcards/fixtures/adversarial_eob.json")).read_text(encoding="utf-8"))
        self.assertEqual(len(data["cases"]), 3)

    def test_03_bundle_diff(self):
        d = bundle_attest.diff_manifests({"a": "1", "b": "2"}, {"b": "3", "c": "4"})
        self.assertEqual(d, {"added": ["c"], "removed": ["a"], "changed": ["b"]})

    def test_04_pii_redaction(self):
        clean, q = pii_guard.redact_record({"note": "SSN 123-45-6789"}, b"test-salt")
        self.assertTrue(q)
        self.assertNotIn("123-45-6789", clean["note"])

    def test_05_dispute_compiler_bilingual(self):
        en = dispute_compiler.compile_packet("CLM-1", ["45 C.F.R. § 149.510"], lang="en")
        es = dispute_compiler.compile_packet("CLM-1", ["45 C.F.R. § 149.510"], lang="es")
        self.assertIn("UNVERIFIED_CONTRACT_TERM", en["body"])
        self.assertIn("Disputa Formal", es["body"])

    def test_06_pricing_outlier_proof(self):
        band = pricing_explain.variance_band(["150.00", "152.00", "155.00", "158.00", "160.00"])
        self.assertEqual(band["status"], "OK")
        self.assertEqual(band["count"], 5)

    def test_07_offline_outbox_conflict(self):
        ob = outbox.OfflineOutbox()
        self.assertTrue(ob.append("k1", {"v": 1}))
        self.assertFalse(ob.append("k1", {"v": 2}))
        self.assertEqual(len(ob.conflicts), 1)

    def test_08_drift_sentinel(self):
        r = drift_sentinel.evaluate_rule_pack("1.3", "2026-01-01", "2026-06-30", date(2026, 12, 28))
        self.assertEqual(r["status"], "expired")

    def test_09_triage_card(self):
        actions = [{"title": "EOB review", "due_date": "2026-12-01", "citation": "EOB/denial letter"}]
        card = triage_view.next_deadline_card(actions, font_scale=2.0)
        self.assertEqual(card["font_scale"], 2.0)
        self.assertIn("EOB review", card["headline"])

    def test_10_stdlib_purity(self):
        self.assertEqual(repro_check.check_purity(Path("wildcards")), [])

    def test_11_sol_clock_trap_pa_notice(self):
        r = sol_clock_trap.clock_anchor({"claim_id": "C1", "appeal_kind": "PA_MA", "notice_date": "2026-01-15"})
        self.assertEqual(r["clock"], "notice")
        self.assertEqual(r["anchor"], "2026-01-15")
        self.assertFalse(r["drift"])
        self.assertIsNone(r["reason"])

    def test_12_sol_clock_trap_medicare_presumed_receipt(self):
        r = sol_clock_trap.clock_anchor({"claim_id": "C2", "appeal_kind": "MEDICARE", "notice_date": "2026-01-15"})
        self.assertEqual(r["clock"], "receipt")
        self.assertEqual(r["anchor"], "2026-01-20")

    def test_13_sol_clock_trap_drift_flag(self):
        r = sol_clock_trap.clock_anchor({"claim_id": "C3", "appeal_kind": "MEDICARE", "notice_date": "2026-01-15", "receipt_date": "2026-01-25"})
        self.assertTrue(r["drift"])
        self.assertIn("10", r["reason"])

    def test_14_rule_pack_history_covers(self):
        packs = [
            {"schema_version": "1.0", "effective_date": "2026-01-01", "sunset_date": "2026-06-30"},
            {"schema_version": "2.0", "effective_date": "2026-07-01", "sunset_date": None},
        ]
        hit = rule_pack_history.covering_pack(date(2026, 3, 1), packs)
        self.assertEqual(hit["schema_version"], "1.0")
        hit2 = rule_pack_history.covering_pack(date(2026, 8, 1), packs)
        self.assertEqual(hit2["schema_version"], "2.0")
        self.assertFalse(rule_pack_history.temporal_blind(date(2026, 3, 1), packs))
        self.assertTrue(rule_pack_history.temporal_blind(date(2025, 1, 1), packs))

    def test_15_bundle_chain_roundtrip(self):
        entries = {"a.txt": "a" * 64, "b.txt": "b" * 64}
        receipt = bundle_chain.chain_manifest(entries, b"k")
        self.assertTrue(bundle_chain.verify_chain(receipt, b"k"))
        bad = dict(entries)
        bad["a.txt"] = "c" * 64
        receipt_bad = bundle_chain.chain_manifest(bad, b"k")
        self.assertNotEqual(receipt_bad["head"], receipt["head"])

    def test_16_pii_nested_redact(self):
        rec = {"claim": {"billing": {"note": "SSN 123-45-6789", "billed": "100.00"}}}
        clean, q = pii_guard.redact_record_nested(rec, b"salt")
        self.assertTrue(q)
        self.assertNotIn("123-45-6789", clean["claim"]["billing"]["note"])
        self.assertIn("[REDACTED:ssn:", clean["claim"]["billing"]["note"])

    def test_17_dispute_compiler_expand(self):
        meanings = {"CO-96": "Non-covered charge(s)."}
        out = dispute_compiler.expand_citations(["CO-96", "BOGUS-1"], meanings)
        self.assertEqual(out, ["Non-covered charge(s).", "BOGUS-1"])

    def test_18_pricing_cross_batch_drift(self):
        same = [["150.00", "152.00", "155.00"], ["150.00", "152.00", "155.00"]]
        res = pricing_explain.cross_batch_drift(same)
        self.assertFalse(res["drifted"])
        diff = [["150.00", "152.00", "155.00"], ["150.00", "152.00", "900.00"]]
        res2 = pricing_explain.cross_batch_drift(diff)
        self.assertTrue(res2["drifted"])
        mixed = pricing_explain.cross_batch_drift([[], ["150.00", "152.00", "155.00"]])
        self.assertIsNone(mixed["sets"][0])
        self.assertIsNotNone(mixed["sets"][1])

    def test_19_outbox_dead_letter(self):
        ob = outbox.OfflineOutbox()
        self.assertTrue(ob.append("k1", {"v": 1}))
        self.assertFalse(ob.append("k1", {"v": 2}))
        self.assertFalse(ob.append("k1", {"v": 1}))
        self.assertEqual(len(ob.dead_letters), 2)
        self.assertEqual(ob.dead_letters[0]["reason"], "CONFLICT")
        self.assertEqual(ob.dead_letters[1]["reason"], "DUPLICATE")
        self.assertEqual(ob.dead_letters[0]["idempotency_key"], "k1")

    def test_20_statute_graph_ics_export(self):
        ics = statute_graph.to_ics("coverage_appeal_or_external_review", "2027-01-15")
        self.assertIn("BEGIN:VEVENT", ics)
        self.assertIn("DTSTART:20270115T000000Z", ics)
        self.assertIn("SUMMARY:coverage_appeal_or_external_review", ics)
        self.assertIn("\r\n", ics)
        self.assertNotIn("\\r", ics)

    def test_21_repro_check_dynamic_import(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.py"
            bad.write_text("x = eval('1')\n", encoding="utf-8")
            v = repro_check.dynamic_import_violations(Path(td))
            self.assertEqual(v, [f"{bad.name}: dynamic call eval"])

    def test_22_triage_multi_signal(self):
        signals = [
            {"label": "Bundle ready", "priority": 3, "citation": "manifest ok", "detail": "bundle verified"},
            {"label": "Unknown: missing auth", "priority": 1, "citation": "auth missing", "detail": "N/A"},
        ]
        card = triage_view.priority_card(signals)
        self.assertIn("Bundle ready", card["headline"])
        self.assertEqual(card["signals"][0]["label"], "Bundle ready")

    def test_23_claim_index_duplicates_and_conflicts(self):
        rec1 = {"claim_id": "C1", "v": 1}
        rec2 = {"claim_id": "C1", "v": 1}
        rec3 = {"claim_id": "C1", "v": 2}
        res = claim_index.index_claims([rec1, rec2, rec3])
        self.assertEqual(len(res["by_id"]), 1)
        reasons = [d["reason"] for d in res["duplicates"]]
        self.assertIn("DUPLICATE", reasons)
        self.assertIn("CONFLICT", reasons)
        self.assertFalse(res["ok"])
        with self.assertRaises(ValueError):
            claim_index.index_claims([{"v": 1}])
        with self.assertRaises(ValueError):
            claim_index.index_claims(["nope"])

    def test_24_evidence_chain_roundtrip(self):
        items = [{"claim_id": "C1", "kind": "eob", "sha256": "a" * 64}]
        receipt = evidence_chain.chain_evidence(items, b"k")
        self.assertTrue(evidence_chain.verify_evidence_chain(receipt, b"k"))
        self.assertFalse(evidence_chain.verify_evidence_chain(receipt, b"wrong"))
        with self.assertRaises(ValueError):
            evidence_chain.chain_evidence([{"claim_id": "C1"}], b"k")

    def test_25_alert_aggregator_combine(self):
        divs = [{"claim_id": "C3", "drift": True, "reason": "gap 10"}]
        dls = [{"idempotency_key": "k1", "reason": "CONFLICT"}]
        alerts = alert_aggregator.combine(divs, dls, ["u1"], True)
        self.assertEqual([a["priority"] for a in alerts], [5, 4, 2, 1])
        self.assertEqual(alerts[0]["label"], "Clock drift: C3")

    def test_26_sol_clock_trap_failures(self):
        with self.assertRaises(ValueError):
            sol_clock_trap.clock_anchor({"claim_id": "C1", "appeal_kind": "PA"})
        with self.assertRaises(ValueError):
            sol_clock_trap.clock_anchor({"claim_id": "C1", "appeal_kind": "PA", "notice_date": "not-a-date"})
        self.assertEqual(sol_clock_trap.appeal_family({"appeal_kind": "PA_MA"}), "PA")
        self.assertEqual(sol_clock_trap.appeal_family({"appeal_kind": "MEDICARE"}), "MEDICARE")
        self.assertEqual(sol_clock_trap.appeal_family({}), "PA")

    def test_27_rule_pack_history_validation(self):
        with self.assertRaises(ValueError):
            rule_pack_history.covering_pack("2026-01-01", [])
        with self.assertRaises(ValueError):
            rule_pack_history.covering_pack(date(2026, 1, 1), [{"schema_version": "1"}])
        packs = [
            {"schema_version": "1.0", "effective_date": "2026-01-01", "sunset_date": "2026-06-30"},
            {"schema_version": "2.0", "effective_date": "2026-03-01", "sunset_date": None},
        ]
        with self.assertRaises(ValueError):
            rule_pack_history.covering_pack(date(2026, 4, 1), packs)

    def test_28_bundle_chain_wrong_key_and_empty(self):
        receipt = bundle_chain.chain_manifest({}, b"k")
        self.assertTrue(bundle_chain.verify_chain(receipt, b"k"))
        entries = {"a.txt": "a" * 64}
        r = bundle_chain.chain_manifest(entries, b"k")
        self.assertFalse(bundle_chain.verify_chain(r, b"wrong"))

    def test_29_pii_nested_list(self):
        val = {"items": [{"note": "SSN 123-45-6789"}]}
        clean, q = pii_guard.redact_value(val, b"salt")
        self.assertTrue(q)
        self.assertNotIn("123-45-6789", clean["items"][0]["note"])
        clean2, q2 = pii_guard.redact_value({"a": [1, 2]}, b"salt")
        self.assertFalse(q2)
        self.assertEqual(clean2, {"a": [1, 2]})

    def test_30_pricing_cross_batch_single_and_empty(self):
        res = pricing_explain.cross_batch_drift([["150.00", "152.00"]])
        self.assertFalse(res["drifted"])
        res2 = pricing_explain.cross_batch_drift([[], []])
        self.assertFalse(res2["drifted"])
        self.assertIsNone(res2["sets"][0])

    def test_31_repro_check_dynamic_import_edges(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            self.assertEqual(repro_check.dynamic_import_violations(d), [])
            bad = d / "bad.py"
            bad.write_text("def broken(:\n", encoding="utf-8")
            v = repro_check.dynamic_import_violations(d)
            self.assertEqual(v, [f"{bad.name}: unparseable"])

    def test_32_statute_graph_ics_events_and_invalid(self):
        ics = statute_graph.to_ics_events([("k1", "2027-01-15"), ("k2", "2027-02-01")])
        self.assertEqual(ics.count("BEGIN:VEVENT"), 2)
        with self.assertRaises(ValueError):
            statute_graph.to_ics("k", "not-a-date")

    def test_33_triage_priority_card_empty(self):
        card = triage_view.priority_card([])
        self.assertEqual(card["headline"], "No signals detected.")

    def test_34_rationale_guard_dark_patterns(self):
        vague = rationale_guard.audit_rationale({
            "denial_reason": "OTHER",
            "allowed_amount": "100.00",
            "paid_amount": "0.00",
            "denial_code": "CO-50",
        })
        self.assertFalse(vague["ok"])
        self.assertIn("VAGUE_RATIONALE", vague["flags"])
        self.assertEqual(vague["rationale_status"], "VAGUE_PLACEHOLDER")
        self.assertNotIn("PA_ZERO_PAYMENT", vague["flags"])

        missing = rationale_guard.audit_rationale({"denial_reason": " ", "allowed_amount": 0, "paid_amount": 0})
        self.assertEqual(missing["flags"], ["MISSING_RATIONALE"])
        short = rationale_guard.audit_rationale({"denial_reason": "nope", "allowed_amount": 0, "paid_amount": 0})
        self.assertEqual(short["flags"], ["SHORT_RATIONALE"])

        good = rationale_guard.audit_rationale({
            "denial_reason": "Service not covered under plan exclusions.",
            "allowed_amount": "250.00",
            "paid_amount": "0.00",
            "denial_code": "CO-50",
        })
        self.assertTrue(good["ok"])
        self.assertEqual(good["flags"], [])

        zero = rationale_guard.audit_rationale({
            "denial_reason": "Missing prior authorization documentation",
            "allowed_amount": "250.00",
            "paid_amount": "0.00",
            "denial_code": "   ",
        })
        self.assertIn("PA_ZERO_PAYMENT", zero["flags"])
        self.assertFalse(zero["ok"])

        with self.assertRaises(ValueError):
            rationale_guard.audit_rationale({"allowed_amount": True, "paid_amount": 0})
        with self.assertRaises(ValueError):
            rationale_guard.audit_rationale({"allowed_amount": "-1", "paid_amount": 0})
        with self.assertRaises(ValueError):
            rationale_guard.audit_rationale("not-a-dict")

    def test_35_outlier_consensus_requires_two_votes(self):
        peers = ["100.00", "102.00", "104.00", "106.00", "108.00"]
        normal = outlier_consensus.consensus_vote("105.00", peers)
        self.assertFalse(normal["flagged"])
        self.assertLess(normal["votes"], 2)

        extreme = outlier_consensus.consensus_vote("9999.00", peers)
        self.assertTrue(extreme["flagged"])
        self.assertGreaterEqual(extreme["votes"], 2)

        empty = outlier_consensus.consensus_vote("10", [])
        self.assertFalse(empty["flagged"])
        self.assertEqual(empty["votes"], 0)

        flat = outlier_consensus.consensus_vote("5", ["5", "5", "5"])
        self.assertFalse(flat["flagged"])
        odd = outlier_consensus.consensus_vote("9", ["5", "5", "5"])
        self.assertTrue(odd["flagged"])

        batch = outlier_consensus.batch_consensus(["100.00", "102.00", "104.00", "106.00", "99999.00"])
        self.assertEqual(batch["flagged_indices"], [4])
        with self.assertRaises(ValueError):
            outlier_consensus.consensus_vote("nan", [])

    def test_36_atomic_io_canonical_and_mode(self):
        import os
        import stat
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "nested" / "out.json"
            atomic_io.atomic_write_json(target, {"b": 1, "a": [2, 3]})
            self.assertEqual(target.read_text(encoding="utf-8"), '{"a":[2,3],"b":1}\n')
            self.assertEqual(atomic_io.read_json(target), {"a": [2, 3], "b": 1})
            mode = stat.S_IMODE(target.stat().st_mode)
            self.assertEqual(mode, 0o600)
            self.assertEqual([p.name for p in target.parent.iterdir()], ["out.json"])

            atomic_io.atomic_write_text(target, "replaced\n", mode=0o640)
            self.assertEqual(target.read_text(encoding="utf-8"), "replaced\n")
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o640)

            bad_target = Path(td) / "adir"
            bad_target.mkdir()
            with self.assertRaises(OSError):
                atomic_io.atomic_write_text(bad_target, "x")
            leftovers = [p.name for p in Path(td).iterdir() if p.name.endswith(".tmp")]
            self.assertEqual(leftovers, [])

    def test_37_pii_sensitive_field_pseudonymization(self):
        record = {
            "patient_name": "Jane Q Public",
            "DOB": "1980-01-02",
            "member_id": "MEM-998877",
            "mrn": "MRN-4455",
            "address": "123 Main St, Harrisburg PA",
            "note": "routine follow-up",
        }
        clean, q = pii_guard.redact_record(record, b"salt-a")
        self.assertTrue(q)
        for key in ("patient_name", "DOB", "member_id", "mrn", "address"):
            self.assertTrue(clean[key].startswith("hmac:k1:"), key)
        self.assertNotIn("Jane", json.dumps(clean))
        self.assertEqual(clean["note"], "routine follow-up")
        again, _ = pii_guard.redact_record(record, b"salt-a")
        self.assertEqual(clean, again)
        other, _ = pii_guard.redact_record(record, b"salt-b")
        self.assertNotEqual(clean["patient_name"], other["patient_name"])

        nested, qn = pii_guard.redact_record_nested({"patient": {"member_id": "M-1", "items": [1, 2]}}, b"s")
        self.assertTrue(qn)
        self.assertTrue(nested["patient"]["member_id"].startswith("hmac:k1:"))
        self.assertEqual(nested["patient"]["items"], [1, 2])
        self.assertTrue(pii_guard.is_sensitive_key("Patient Name"))
        self.assertFalse(pii_guard.is_sensitive_key("provider_name"))

    def test_38_drift_sentinel_invalid_ranges(self):
        with self.assertRaises(ValueError):
            drift_sentinel.evaluate_rule_pack("1.0", "2026-06-01", "2026-01-01", date(2026, 7, 1))
        with self.assertRaises(ValueError):
            drift_sentinel.evaluate_rule_pack("1.0", "not-a-date", None, date(2026, 7, 1))

    def test_39_pa_rating_ra1_ra9_registry_fail_closed(self):
        from decimal import Decimal
        registry = pa_rating.RatingAreaRegistry.py2027_default()
        expected = {
            "RA1": Decimal("1.000"),
            "RA2": Decimal("0.960"),
            "RA3": Decimal("0.980"),
            "RA4": Decimal("0.990"),
            "RA5": Decimal("0.970"),
            "RA6": Decimal("0.950"),
            "RA7": Decimal("1.010"),
            "RA8": Decimal("1.020"),
            "RA9": Decimal("0.940"),
        }
        for code, mult in expected.items():
            got = registry.multiplier_for(code)
            self.assertEqual(got, mult)
            self.assertGreater(got, 0)
            self.assertEqual(registry.area_for(code).provenance, "UNVERIFIED_PLACEHOLDER")
        with self.assertRaises(ValueError):
            registry.multiplier_for("RA0")
        with self.assertRaises(ValueError):
            registry.multiplier_for("")
        with self.assertRaises(ValueError):
            registry.multiplier_for(None)
        with self.assertRaises(ValueError):
            pa_rating.RatingAreaRegistry.from_multipliers({"RA1": "1.0"})  # missing RA2-RA9

    def test_40_nsa_guard_balance_billing_flags(self):
        emergency_oon = nsa_guard.evaluate_nsa_claim({
            "rating_area": "RA3",
            "emergency": True,
            "in_network": False,
            "billed_cents": 450000,
            "qualifying_payment_amount_cents": 180000,
            "patient_balance_billing_cents": 270000,
        })
        self.assertIn(nsa_guard.NSA_BALANCE_BILLING_RISK, emergency_oon["flags"])
        self.assertNotIn(nsa_guard.PASS, emergency_oon["flags"])
        self.assertFalse(emergency_oon["ok"])

        in_network = nsa_guard.evaluate_nsa_claim({
            "rating_area": "RA1",
            "emergency": False,
            "in_network": True,
            "billed_cents": 120000,
            "qualifying_payment_amount_cents": 120000,
            "patient_balance_billing_cents": 0,
        })
        self.assertEqual(in_network["flags"], [nsa_guard.PASS])
        self.assertTrue(in_network["ok"])

        with self.assertRaises(ValueError):
            nsa_guard.evaluate_nsa_claim({"billed_cents": "nope"})
        with self.assertRaises(ValueError):
            nsa_guard.evaluate_nsa_claim("not-a-dict")

    def test_41_pii_redact_identifier_hmac_sha256_edge_cases(self):
        salt_a = b"salt-alpha-fixture-01"
        salt_b = b"salt-beta-fixture-02"
        token1 = pii_guard.redact_identifier("MRN-994812", salt_a)
        token2 = pii_guard.redact_identifier("MRN-994812", salt_a)
        other = pii_guard.redact_identifier("MRN-994812", salt_b)
        self.assertEqual(token1, token2)
        self.assertNotEqual(token1, other)
        self.assertNotIn("994812", token1)
        self.assertRegex(token1, r"^[0-9a-f]{64}$")
        self.assertEqual(pii_guard.redact_identifier("", salt_a), "")
        self.assertEqual(pii_guard.redact_identifier("   ", salt_a), "")
        self.assertEqual(pii_guard.redact_identifier(None, salt_a), "")
        scrubbed = pii_guard.redact_fields(["NPI-1234567890", "", "CLAIM-77"], salt_a)
        self.assertEqual(len(scrubbed), 3)
        self.assertEqual(scrubbed[1], "")
        self.assertNotEqual(scrubbed[0], "NPI-1234567890")
        self.assertRegex(scrubbed[0], r"^[0-9a-f]{64}$")
        with self.assertRaises(ValueError):
            pii_guard.redact_identifier("x", b"")
        with self.assertRaises(ValueError):
            pii_guard.redact_identifier("x", None)

    def test_42_eob_integer_cent_math_and_cap(self):
        # integer-cent math, no float drift; 20% of 14999 = 2999.8 -> half-up = 3000
        self.assertEqual(eob_ledger.multiply_cents_half_up(14999, 20), 3000)
        coinsurance = eob_ledger.multiply_cents_half_up(19999 - 5000, 20)
        totals = eob_ledger.compute_eob_totals(
            allowed_cents=19999,
            deductible_cents=5000,
            coinsurance_cents=coinsurance,
            copay_cents=2500,
        )
        self.assertEqual(coinsurance, 3000)
        self.assertEqual(totals.patient_responsibility_cents, 10500)
        self.assertEqual(totals.plan_paid_cents, 11999)
        self.assertEqual(totals.patient_responsibility_cents + totals.plan_paid_cents, 19999 + 2500)
        with self.assertRaises(ValueError):
            eob_ledger.compute_eob_totals(allowed_cents=-1, deductible_cents=0, coinsurance_cents=0, copay_cents=0)
        with self.assertRaises(ValueError):
            eob_ledger.compute_eob_totals(allowed_cents=1000, deductible_cents=2000, coinsurance_cents=0, copay_cents=0)

        # configurable outpatient cap (policy fixture, not asserted as settled statute)
        cases = [
            (100000, 20000, 20, 2000, 16000, 16000, False),
            (100000, 20000, 35, 2000, 16000, 28000, True),
            (50000, 0, 25, 2000, 10000, 12500, True),
            (25000, 25000, 20, 2000, 0, 0, False),
            (100000, 20000, 30, 2500, 20000, 24000, True),
        ]
        for allowed, ded, pct, cap_bps, expected_cap, expected_uncapped, flagged in cases:
            remaining = allowed - ded
            uncapped = eob_ledger.multiply_cents_half_up(remaining, pct)
            self.assertEqual(uncapped, expected_uncapped)
            ev = outpatient_cap.evaluate_outpatient_cap(
                allowed_cents=allowed,
                deductible_applied_cents=ded,
                reported_coinsurance_cents=uncapped,
                policy_coinsurance_cap_bps=cap_bps,
                rule_id="CONFIG_OUTPATIENT_COINSURANCE_CAP",
                provenance="UNVERIFIED_POLICY_FIXTURE",
            )
            self.assertEqual(ev.max_allowed_coinsurance_cents, expected_cap)
            self.assertEqual(ev.flagged, flagged)
            self.assertEqual(ev.overcharge_cents, (uncapped - expected_cap) if flagged else 0)
            self.assertEqual(ev.provenance, "UNVERIFIED_POLICY_FIXTURE")

    def test_43_disclosure_check_and_jsonl_ledger(self):
        complete = disclosure_check.evaluate_disclosures(
            {"NETWORK_STATUS", "QUALIFYING_PAYMENT_AMOUNT", "APPEAL_RIGHTS"},
            provenance="UNVERIFIED_POLICY_FIXTURE",
        )
        self.assertTrue(complete.is_complete)
        self.assertEqual(complete.missing_disclosures, ())

        missing = disclosure_check.evaluate_disclosures({"NETWORK_STATUS"})
        self.assertFalse(missing.is_complete)
        self.assertEqual(list(missing.missing_disclosures), ["APPEAL_RIGHTS", "QUALIFYING_PAYMENT_AMOUNT"])

        with self.assertRaises(ValueError):
            disclosure_check.evaluate_disclosures(["", "NETWORK_STATUS"])

        import tempfile
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "audit_ledger.jsonl"
            entries = [
                {"claim_id": "C1", "outpatient_cap": {"flagged": True, "overcharge_cents": 1200}},
                {"claim_id": "C2", "disclosures": {"is_complete": False, "missing": ["APPEAL_RIGHTS"]}},
            ]
            jsonl_ledger.write_jsonl_ledger(out, entries)
            lines = out.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            self.assertEqual(json.loads(lines[0])["claim_id"], "C1")
            self.assertEqual(json.loads(lines[1])["disclosures"]["missing"], ["APPEAL_RIGHTS"])
            mode = __import__("stat").S_IMODE(out.stat().st_mode)
            self.assertEqual(mode, 0o600)
            # deterministic
            jsonl_ledger.write_jsonl_ledger(out, entries)
            self.assertEqual(out.read_text(encoding="utf-8").splitlines().__len__(), 2)

    def test_44_claim_audit_composes_guards(self):
        report = claim_audit.audit_claim({
            "claim_id": "CLM-100",
            "denial_reason": "OTHER",
            "denial_code": "",
            "allowed_amount": "100.00",
            "paid_amount": "0.00",
            "emergency": True,
            "in_network": False,
            "billed_cents": 450000,
            "qualifying_payment_amount_cents": 180000,
            "patient_balance_billing_cents": 270000,
            "allowed_cents": 100000,
            "deductible_cents": 20000,
            "coinsurance_cents": 28000,
            "copay_cents": 0,
            "policy_coinsurance_cap_bps": 2000,
            "present_disclosures": ["NETWORK_STATUS"],
        })
        self.assertFalse(report["ok"])
        self.assertTrue(report["review_required"])
        self.assertIn("VAGUE_RATIONALE", report["flags"])
        self.assertIn("PA_ZERO_PAYMENT", report["flags"])
        self.assertIn("NSA_45_CFR_149_BALANCE_BILLING_RISK", report["flags"])
        self.assertIn("OUTPATIENT_COINSURANCE_CAP_EXCEEDED", report["flags"])
        self.assertIn("MISSING_DISCLOSURES", report["flags"])
        self.assertIn("FLAGGED", report["summary"])
        self.assertIn("CLM-100", report["summary"])

        clean = claim_audit.audit_claim({
            "claim_id": "CLM-OK",
            "denial_reason": "Prior authorization missing per plan terms",
            "denial_code": "CO-197",
            "allowed_amount": "0",
            "paid_amount": "0",
        })
        self.assertTrue(clean["ok"])
        self.assertEqual(clean["flags"], [])

    def test_45_hash_chain_append_verify_tamper(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "ledger.jsonl"
            e1 = {"claim_id": "C1", "totals": {"plan_paid_cents": 100}}
            e2 = {"claim_id": "C2", "totals": {"plan_paid_cents": 200}}
            e3 = {"claim_id": "C3", "totals": {"plan_paid_cents": 300}}
            hash_chain.append_chained_jsonl(p, [e1, e2])
            hash_chain.append_chained_jsonl(p, [e3])
            lines = p.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 3)
            ok, code, reason = hash_chain.verify_chain_file(p)
            self.assertTrue(ok, reason)
            self.assertEqual(code, "OK")
            mode = __import__("stat").S_IMODE(p.stat().st_mode)
            self.assertEqual(mode, 0o600)

            # mutation
            mutated = list(lines)
            rec = json.loads(mutated[1])
            rec["totals"]["plan_paid_cents"] += 1
            mutated[1] = json.dumps(rec, sort_keys=True, separators=(",", ":"))
            ok, code, reason = hash_chain.verify_chain_lines(mutated)
            self.assertFalse(ok)
            self.assertEqual(code, "CHAIN_MISMATCH")
            self.assertIn("entry_hash mismatch", reason)

            # deletion
            ok, code, reason = hash_chain.verify_chain_lines([lines[0], lines[2]])
            self.assertFalse(ok)
            self.assertEqual(code, "CHAIN_MISMATCH")
            self.assertIn("prev_hash mismatch", reason)

            # reorder
            ok, code, reason = hash_chain.verify_chain_lines([lines[0], lines[2], lines[1]])
            self.assertFalse(ok)
            self.assertEqual(code, "CHAIN_MISMATCH")
            self.assertIn("prev_hash mismatch", reason)

            # malformed tail fails closed on append
            bad = Path(td) / "bad.jsonl"
            bad.write_text('{"no_hash":true}\n', encoding="utf-8")
            with self.assertRaises(ValueError):
                hash_chain.append_chained_jsonl(bad, [{"x": 1}])
            ok, code, reason = hash_chain.verify_chain_lines(["not json"])
            self.assertFalse(ok)
            self.assertEqual(code, "CORRUPT_TAIL")
            self.assertIn("invalid json", reason)

    def test_46_safe_audit_claim_fail_closed(self):
        bad = claim_audit.safe_audit_claim("not-a-dict")
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["flags"], ["INVALID_INPUT"])
        self.assertIn("INVALID_INPUT", bad["summary"])
        self.assertTrue(bad["review_required"])

        bad2 = claim_audit.safe_audit_claim({"claim_id": "X", "allowed_amount": "NaN", "paid_amount": "0"})
        self.assertFalse(bad2["ok"])
        self.assertEqual(bad2["claim_id"], "X")
        self.assertIn("INVALID_INPUT", bad2["flags"])

    def test_47_intake_bounds_and_quarantine(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "claim.json"
            p.write_bytes(b'{"claim_id":"C1","allowed_cents":100,"denial_reason":"ok reason here"}')
            raw = intake_bounds.read_bounded(p, max_bytes=1024)
            claim = json.loads(raw.decode("utf-8"))
            ok, reason = intake_bounds.validate_claim_schema(claim)
            self.assertTrue(ok, reason)

            ok, reason = intake_bounds.validate_claim_schema({"allowed_cents": 1.5})
            self.assertFalse(ok)
            self.assertIn("integer cents", reason)
            ok, reason = intake_bounds.validate_claim_schema({"paid_amount": 10.5})
            self.assertFalse(ok)
            self.assertIn("binary float", reason)
            ok, reason = intake_bounds.validate_claim_schema({"present_disclosures": "NOPE"})
            self.assertFalse(ok)

            q = Path(td) / "q" / "quarantine.jsonl"
            rec = intake_bounds.quarantine_record(q, reason_code="BAD_SCHEMA", raw_bytes=b"{bad")
            self.assertEqual(rec["reason_code"], "BAD_SCHEMA")
            self.assertEqual(rec["byte_len"], 4)
            self.assertIn("sha256", rec)
            lines = q.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 1)

            big = Path(td) / "big.json"
            big.write_bytes(b"x" * 10)
            with self.assertRaises(ValueError):
                intake_bounds.read_bounded(big, max_bytes=5)

    def test_48_durable_outbox_idempotency_and_compaction(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            ob = durable_outbox.DurableOutbox(Path(td) / "outbox.jsonl")
            r1 = ob.append("k1", {"v": 1})
            self.assertEqual(r1["status"], "ACCEPTED")
            r2 = ob.append("k1", {"v": 1})
            self.assertEqual(r2["status"], "DUPLICATE")
            r3 = ob.append("k1", {"v": 2})
            self.assertEqual(r3["status"], "CONFLICT")
            pending = ob.pending()
            self.assertEqual(len(pending), 1)
            ob.mark_acked("k1")
            self.assertEqual(ob.pending(), [])
            summary = ob.compact()
            self.assertEqual(summary["entries"], 1)
            self.assertGreaterEqual(summary["conflicts"], 1)
            # survives reload
            ob2 = durable_outbox.DurableOutbox(Path(td) / "outbox.jsonl")
            self.assertEqual(ob2.append("k1", {"v": 1})["status"], "DUPLICATE")


if __name__ == "__main__":
    unittest.main()
