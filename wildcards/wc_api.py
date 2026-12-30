"""Stable JSON-in/JSON-out wildcard API (stdlib-only).

Human-friendly usage:
  python3 -m wildcards.wc_api --list-actions --describe --lang en
  python3 -m wildcards.wc_api --action wc06_oon --input payload.json
  echo '{"billed_cents":50000,...}' | python3 -m wildcards.wc_api --action wc06_oon

Notes:
  - Returns JSON on stdout (including structured errors, exit code 2).
  - Use --input - / --output - for stdin/stdout.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any, Dict

from .common import to_cents
from .pipeline import export_replay_bundle
from .wc01_fee_diff import FeeRow, diff_fee_pack
from .wc02_reconcile_graph import reconcile_claim_eob
from .wc03_statutory_clock import evaluate_clocks
from .wc04_ocr_quarantine import quarantine_ocr_span
from .wc05_redaction_diffs import scrub_records
from .wc06_oon_sb1071 import simulate_oon_exposure
from .wc07_fap_preflight import evaluate_fap_eligibility
from .wc08_vault_sync import build_hash_chain, verify_hash_chain
from .wc09_gatekeeper import lint_report_text
from .wc10_replay_harness import run_golden_replay
from . import cost_variance, deadline_copilot, evidence_chain, evidence_integrity, pii_redaction_studio, sol_clock_trap, timeline_rail
from . import appeal_language_lint, case_replay_pack, deadline_evidence_binder, evidence_audit_trail, fee_pack_impact, golden_drift_sentinel, ocr_handoff_queue, packet_preflight, pattern_risk_alerts, pii_safe_export, disclosure_preflight, statute_window_delta, pack_diff_oracle, reconciliation_graph, tolling_scenario_matrix, table_span_normalizer, appeal_packet_compiler, release_bundle_gate, reading_mode, proof_bundle, contradiction_detector, packet_export_gate, provenance_completeness_gate, telemetry_export_gate, rule_effective_window, statutory_window, vob_term_partition, hmac_scrub, dispute_letter_composer, case_next_steps, direct_pay_benchmark, direct_pay_dispute_draft, direct_pay_vs_oon_diff, counter_offer_matrix, coding_overlay_check, dispute_preflight_gate, direct_pay_audit_pack, cash_rate_snapshot_diff, reference_ceiling, itemized_bill_completeness, counter_offer_outcome_simulator, fap_eligibility_preflight, facility_fee_anomaly, dispute_timeline_packet, advocate_handoff_summary, duplicate_line_detector, episode_rollup, pa_fap_escalation, shadow_eob_reprice, itemized_bill_gate, x12_claim_diff, x12_835_837_diff, statutory_crossref, mrf_delta_tracker, adversarial_billing_fuzzer, statutory_deadline_engine, mrf_variance_engine, gfe_drift_engine, cash_settlement_ladder, ncci_unbundling_engine, section_501r_gate, provenance_poison_pill, bilingual_counter_offer, self_pay_dispute_engine, mrf_provenance_guard, split_bill_reconciler, gfe_ppdr_eligibility, mrf_snapshot_indexer, mrf_file_loader, state_rate_benchmark, itemized_bill_gate_v2, junk_fee_detector, gfe_ppdr_autopack, settlement_offer_planner, coverage_charity_router, dispute_packet_autobuilder, dispute_timeline_ledger, escalation_playbook, installment_plan_matrix, collector_freeze_guard, cash_price_benchmark_gate, charge_code_crosswalk, multi_encounter_cohort, exhibit_hash_binder, statute_packet_router, unbundling_stripper, bill_intake, mrf_index_cache, ppdr_packet_builder, itemized_demand, relief_triage, collections_defense_kit, cohort_audit, packet_verifier, case_workspace, outcome_library
from .common import atomic_write_bytes
from . import dispute_packet_builder
from . import audit_trail_timeline_merge, bilingual_appeal_pack, evidence_completeness_scorecard, fee_pack_regression_guard, fixture_rule_drift_matrix, oon_dispute_explainer, preflight_policy, redaction_proof_verifier, tolling_scenario_simulator, wildcard_contract_snapshot
from .action_registry import ACTION_METADATA, SUPPORTED_LANGS
from .contract_term_flags import apply_bridge_contract_term_flags


def _as_date(value: object, field: str) -> date:
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        return date.fromisoformat(value)
    raise ValueError(f"{field} must be ISO date")


SUPPORTED_ACTIONS = [
    'wc01_fee_diff','wc02_reconcile','wc03_clock','wc04_ocr_quarantine','wc05_scrub','wc06_oon','wc07_fap','wc08_chain_build','wc08_chain_verify','wc09_gatekeeper','wc10_replay',
    'packet_preflight','dispute_packet_build','pii_safe_export','deadline_evidence_binder','fee_pack_impact','ocr_handoff_queue','appeal_language_lint','pattern_risk_alerts','evidence_audit_trail','case_replay_pack',
    'fixture_rule_drift_matrix','preflight_policy','redaction_proof_verify','evidence_completeness_scorecard','oon_dispute_explainer','tolling_scenario_simulator','fee_pack_regression_guard','bilingual_appeal_pack','audit_trail_timeline_merge','wildcard_contract_snapshot',
    'bridge_pii_redact','bridge_sol_clock','bridge_timeline','bridge_cost_variance','bridge_deadline_copilot','bridge_evidence_integrity','bridge_evidence_chain','to_cents',
    'pipeline_export','golden_drift_sentinel','disclosure_preflight','statute_window_delta','pack_diff_oracle','reconciliation_graph','tolling_scenario_matrix','table_span_normalizer','appeal_packet_compiler','release_bundle_gate','reading_mode','proof_bundle','contradiction_detector','packet_export_gate','provenance_completeness_gate','telemetry_export_gate','rule_effective_window','statutory_window','vob_term_partition','hmac_scrub','dispute_letter_compose','case_next_steps','direct_pay_benchmark','direct_pay_dispute_draft','direct_pay_vs_oon_diff','counter_offer_matrix','coding_overlay_check','dispute_preflight_gate','direct_pay_audit_pack','cash_rate_snapshot_diff','reference_ceiling','itemized_bill_completeness','counter_offer_outcome_simulator','fap_eligibility_preflight','facility_fee_anomaly','dispute_timeline_packet','advocate_handoff_summary','duplicate_line_detector','episode_rollup','pa_fap_escalation','shadow_eob_reprice','itemized_bill_gate','x12_claim_diff','x12_835_837_diff','statutory_crossref','mrf_delta_tracker','adversarial_billing_fuzzer','statutory_deadline_engine','mrf_variance_engine','gfe_drift_engine','cash_settlement_ladder','ncci_unbundling_engine','section_501r_gate','provenance_poison_pill','bilingual_counter_offer','self_pay_dispute_engine','mrf_provenance_guard','split_bill_reconciler','gfe_ppdr_eligibility','mrf_snapshot_indexer','mrf_snapshot_index_file','state_rate_benchmark','itemized_bill_gate_v2','junk_fee_detector','gfe_ppdr_autopack','settlement_offer_planner','coverage_charity_router','dispute_packet_autobuilder','dispute_timeline_ledger','escalation_playbook','installment_plan_matrix','collector_freeze_guard','cash_price_benchmark_gate','charge_code_crosswalk','multi_encounter_cohort','exhibit_hash_binder','statute_packet_router','unbundling_stripper','bill_intake','bill_intake_csv','mrf_index_build','mrf_index_lookup','ppdr_packet_build','itemized_demand','relief_triage','collections_defense_kit','cohort_audit','cohort_audit_csv','packet_verify_manifest','case_workspace_init','outcome_library_aggregate']


def dispatch(action: str, payload: Dict[str, Any] | None = None) -> Dict[str, Any]:
    p = payload or {}
    if not isinstance(p, dict):
        raise ValueError("payload must be a JSON object")
    if action == "wc01_fee_diff":
        prev = [FeeRow(**row) for row in p.get("previous", [])]
        curr = [FeeRow(**row) for row in p.get("current", [])]
        return {"action": action, "result": diff_fee_pack(prev, curr)}
    if action == "wc02_reconcile":
        return {"action": action, "result": reconcile_claim_eob(list(p.get("lines") or []))}
    if action == "wc03_clock":
        return {"action": action, "result": evaluate_clocks(
            _as_date(p["service_date"], "service_date"),
            _as_date(p["as_of"], "as_of"),
            toll_days=int(p.get("toll_days", 0)),
            appeal_window_days=int(p.get("appeal_window_days", 180)),
            pa_sol_years=int(p.get("pa_sol_years", 4)),
        )}
    if action == "wc04_ocr_quarantine":
        return {"action": action, "result": quarantine_ocr_span(str(p.get("text", "")), dpi=int(p.get("dpi", 300)), rotation_deg=int(p.get("rotation_deg", 0)))}
    if action == "wc05_scrub":
        salt = p.get("salt")
        if isinstance(salt, str):
            salt_b = salt.encode("utf-8")
        elif isinstance(salt, list):
            salt_b = bytes(int(x) for x in salt)
        else:
            raise ValueError("salt must be utf-8 string or byte list")
        return {"action": action, "result": scrub_records(list(p.get("records") or []), salt=salt_b, sensitive_keys=tuple(p.get("sensitive_keys") or ("member_id","ssn","dob","name")), min_cohort_k=int(p.get("min_cohort_k", 5)))}
    if action == "wc06_oon":
        return {"action": action, "result": simulate_oon_exposure(int(p["billed_cents"]), int(p["qpa_cents"]), int(p["plan_paid_cents"]), sb1071_cap_cents=(None if p.get("sb1071_cap_cents") is None else int(p["sb1071_cap_cents"])), has_act252_disclosure=bool(p.get("has_act252_disclosure", False)))}
    if action == "wc07_fap":
        return {"action": action, "result": evaluate_fap_eligibility(int(p["household_income_cents"]), int(p["fpl_threshold_cents"]), bool(p.get("eca_complete", False)))}
    if action == "wc08_chain_build":
        return {"action": action, "result": {"chain": build_hash_chain(list(p.get("entries") or []), prev_hash=str(p.get("prev_hash", "GENESIS")))}}
    if action == "wc08_chain_verify":
        return {"action": action, "result": {"ok": verify_hash_chain(list(p.get("chain") or []), list(p.get("entries") or []), genesis=str(p.get("genesis", "GENESIS")))}}
    if action == "wc09_gatekeeper":
        return {"action": action, "result": lint_report_text(str(p.get("text", "")), cohort_size=int(p.get("cohort_size", 0)), min_k=int(p.get("min_k", 5)))}
    if action == "wc10_replay":
        salt = p.get("salt", b"0123456789abcdef")
        salt_b = salt.encode("utf-8") if isinstance(salt, str) else bytes(salt) if isinstance(salt, list) else salt
        return {"action": action, "result": run_golden_replay(salt=salt_b)}
    if action == "pipeline_export":
        out = Path(str(p["out_dir"]))
        manifest = export_replay_bundle(out, salt=(p.get("salt", "0123456789abcdef").encode("utf-8") if isinstance(p.get("salt", "0123456789abcdef"), str) else b"0123456789abcdef"))
        return {"action": action, "result": {"manifest": str(manifest)}}
    if action == "to_cents":
        return {"action": action, "result": {"cents": to_cents(p["value"])}}
    # Bridges to existing Keystone wildcard modules (M3/UI + audit helpers)
    if action == "bridge_pii_redact":
        salt = p.get("salt", "")
        salt_b = salt.encode("utf-8") if isinstance(salt, str) else bytes(salt)
        return {"action": action, "result": pii_redaction_studio.build_redaction_report(dict(p.get("record") or {}), salt_b)}
    if action == "bridge_sol_clock":
        result = sol_clock_trap.clock_anchor(dict(p.get("claim") or {}))
        return {"action": action, "result": apply_bridge_contract_term_flags(action, p, result)}
    if action == "bridge_timeline":
        result = timeline_rail.build_timeline_with_deadlines(dict(p.get("claim") or {}), str(p.get("as_of") or ""), deadlines=dict(p.get("deadlines") or {}), urgent_days=int(p.get("urgent_days", 30)))
        return {"action": action, "result": apply_bridge_contract_term_flags(action, p, result)}
    if action == "bridge_cost_variance":
        result = cost_variance.analyze_amounts(p["billed_cents"], p["allowed_cents"], p["paid_cents"], expected_allowed_cents=p.get("expected_allowed_cents"))
        flags = list(result.get("flags") or [])
        if p.get("expected_allowed_cents") is None:
            flags.append({"code":"UNVERIFIED_CONTRACT_TERM","field":"expected_allowed_cents","message":"Expected allowed amount missing (EOC/SBC/VoB needed); variance uses billed-vs-allowed only."})
        result["contract_term_flags"] = flags
        result["flags"] = flags
        return {"action": action, "result": result}
    if action == "bridge_deadline_copilot":
        result = deadline_copilot.build_tasks(str(p.get("claim_id_hash") or "UNKNOWN"), str(p.get("as_of") or ""), dict(p.get("anchors") or {}), urgent_days=int(p.get("urgent_days", 30)))
        return {"action": action, "result": apply_bridge_contract_term_flags(action, p, result)}
    if action == "bridge_evidence_integrity":
        if p.get("mode") == "verify_chain":
            return {"action": action, "result": evidence_integrity.verify_chain(list(p.get("artifacts") or []))}
        return {"action": action, "result": evidence_integrity.artifact_status(str(p.get("filename") or "artifact.bin"), bytes(p.get("content_bytes") or b""), expected_sha256=p.get("expected_sha256"), previous_hash=str(p.get("previous_hash") or ""))}
    if action == "bridge_evidence_chain":
        salt = p.get("salt", "")
        salt_b = salt.encode("utf-8") if isinstance(salt, str) else bytes(salt)
        if p.get("mode") == "verify":
            return {"action": action, "result": {"ok": evidence_chain.verify_evidence_chain(dict(p.get("receipt") or {}), salt_b)}}
        return {"action": action, "result": evidence_chain.chain_evidence(list(p.get("items") or []), salt_b)}

    # New integrated wildcard improvements
    if action == "golden_drift_sentinel":
        return {"action": action, "result": golden_drift_sentinel.evaluate_vectors(list(p.get("vectors") or []))}
    if action == "disclosure_preflight":
        return {"action": action, "result": disclosure_preflight.preflight_disclosure(str(p.get("text") or ""), cohort_size=p.get("cohort_size"), min_k=int(p.get("min_k", 5)), strict_k=int(p.get("strict_k", 11)))}
    if action == "statute_window_delta":
        return {"action": action, "result": statute_window_delta.compute_window(str(p.get("anchor_date") or ""), str(p.get("as_of") or ""), int(p["window_days"]), label=str(p.get("label") or "window"))}
    if action == "packet_preflight":
        result = packet_preflight.preflight_packet(p)
        return {"action": action, "result": apply_bridge_contract_term_flags(action, p, result)}
    if action == "dispute_packet_build":
        req = dispute_packet_builder.build_packet_request(str((p.get("request") or {}).get("claim_id_hash") or p.get("claim_id_hash") or ""), str((p.get("request") or {}).get("template_id") or p.get("template_id") or ""), (p.get("request") or p).get("finding_ids") or [], (p.get("request") or p).get("evidence_ids") or [], str((p.get("request") or p).get("notes") or ""))
        preflight = None
        if p.get("preflight", False):
            preflight = packet_preflight.preflight_packet({"packet_request": req, "draft_text": str(p.get("draft_text") or ""), "cohort_size": int(p.get("cohort_size", 5)), "lines": p.get("lines") or [], "clock": p.get("clock") or {}, "oon": p.get("oon") or {}})
            if not preflight.get("ok"):
                blocked = {"ok": False, "blocked": True, "preflight": preflight, "request": req}
                return {"action": action, "result": apply_bridge_contract_term_flags(action, p, blocked)}
        body = dispute_packet_builder.render_markdown_packet(req, citations=list(p.get("citations") or []))
        meta = dispute_packet_builder.packet_result(req, body)
        result = {"ok": True, "blocked": False, "preflight": preflight, "request": req, "packet": meta, "body": body}
        return {"action": action, "result": apply_bridge_contract_term_flags(action, p, result)}
    if action == "pii_safe_export":
        salt = p.get("salt", "")
        salt_b = salt.encode("utf-8") if isinstance(salt, str) else bytes(salt)
        return {"action": action, "result": pii_safe_export.build_safe_export(str(p.get("case_id_hash") or "case"), dict(p.get("record") or {}), salt_b, Path(str(p["out_dir"])))}
    if action == "deadline_evidence_binder":
        return {"action": action, "result": deadline_evidence_binder.bind_deadlines(str(p.get("claim_id_hash") or "UNKNOWN"), str(p.get("as_of") or ""), dict(p.get("anchors") or {}), evidence_present=list(p.get("evidence_present") or []), urgent_days=int(p.get("urgent_days", 30)))}
    if action == "fee_pack_impact":
        return {"action": action, "result": fee_pack_impact.compute_fee_pack_impact(list(p.get("lines") or []), list(p.get("previous") or []), list(p.get("current") or []))}
    if action == "ocr_handoff_queue":
        salt = p.get("salt", "")
        salt_b = salt.encode("utf-8") if isinstance(salt, str) else bytes(salt)
        return {"action": action, "result": ocr_handoff_queue.build_handoff_queue(list(p.get("items") or []), salt_b)}
    if action == "appeal_language_lint":
        return {"action": action, "result": appeal_language_lint.lint_appeal_text(str(p.get("text") or ""), rule_ids=list(p.get("rule_ids") or []), cohort_size=int(p.get("cohort_size", 5)))}
    if action == "pattern_risk_alerts":
        return {"action": action, "result": pattern_risk_alerts.build_risk_alerts(list(p.get("records") or []), min_flag_count=int(p.get("min_flag_count", 2)), min_high_severity=int(p.get("min_high_severity", 1)))}
    if action == "evidence_audit_trail":
        salt = p.get("salt", "")
        salt_b = salt.encode("utf-8") if isinstance(salt, str) else bytes(salt)
        mode = p.get("mode", "append_checkpoint")
        if mode == "receipt":
            return {"action": action, "result": evidence_audit_trail.build_receipt(list(p.get("items") or []), salt_b)}
        if mode == "verify_receipt":
            return {"action": action, "result": evidence_audit_trail.verify_receipt(dict(p.get("receipt") or {}), salt_b)}
        return {"action": action, "result": evidence_audit_trail.append_checkpoint(list(p.get("entries") or []), prev_hash=str(p.get("prev_hash", "GENESIS")))}
    if action == "case_replay_pack":
        return {"action": action, "result": case_replay_pack.build_case_replay_pack(Path(str(p["out_dir"])), vectors=list(p.get("vectors") or []), salt=(p.get("salt","0123456789abcdef").encode("utf-8") if isinstance(p.get("salt","0123456789abcdef"), str) else b"0123456789abcdef"))}

    # N1-N10
    if action == "fixture_rule_drift_matrix":
        return {"action": action, "result": fixture_rule_drift_matrix.build_drift_matrix(list(p.get("vectors") or []))}
    if action == "preflight_policy":
        return {"action": action, "result": preflight_policy.evaluate_preflight_policy(dict(p.get("payload") or {}), policy=dict(p.get("policy") or {}))}
    if action == "redaction_proof_verify":
        return {"action": action, "result": redaction_proof_verifier.verify_export_bundle(Path(str(p["out_dir"])))}
    if action == "evidence_completeness_scorecard":
        return {"action": action, "result": evidence_completeness_scorecard.build_scorecard(str(p.get("claim_id_hash") or "UNKNOWN"), str(p.get("as_of") or ""), dict(p.get("anchors") or {}), list(p.get("evidence_present") or []), artifacts=list(p.get("artifacts") or []), urgent_days=int(p.get("urgent_days",30)))}
    if action == "oon_dispute_explainer":
        return {"action": action, "result": oon_dispute_explainer.explain_oon(int(p["billed_cents"]), int(p["qpa_cents"]), int(p["plan_paid_cents"]), sb1071_cap_cents=p.get("sb1071_cap_cents"), has_act252_disclosure=bool(p.get("has_act252_disclosure", False)))}
    if action == "tolling_scenario_simulator":
        return {"action": action, "result": tolling_scenario_simulator.simulate_scenarios(str(p["service_date"]), str(p["as_of"]), list(p.get("scenarios") or []))}
    if action == "fee_pack_regression_guard":
        return {"action": action, "result": fee_pack_regression_guard.run_fee_pack_guard(list(p.get("cases") or []), list(p.get("previous") or []), list(p.get("current") or []))}
    if action == "bilingual_appeal_pack":
        return {"action": action, "result": bilingual_appeal_pack.build_bilingual_pack(str(p.get("text") or ""), list(p.get("rule_ids") or []), cohort_size=int(p.get("cohort_size",5)))}
    if action == "audit_trail_timeline_merge":
        return {"action": action, "result": audit_trail_timeline_merge.merge_timeline(dict(p.get("claim") or {}), evidence_entries=list(p.get("evidence_entries") or []))}
    if action == "wildcard_contract_snapshot":
        return {"action": action, "result": wildcard_contract_snapshot.build_contract_snapshot(Path(str(p.get("repo_root") or ".")), list(p.get("actions")) if p.get("actions") is not None else None, list(p.get("fixture_paths")) if p.get("fixture_paths") is not None else None)}
    if action == "pack_diff_oracle":
        return {"action": action, "result": pack_diff_oracle.diff_packs(list(p.get("old_rows") or []), list(p.get("new_rows") or []), key_fields=list(p.get("key_fields") or []), amount_fields=list(p.get("amount_fields") or []))}
    if action == "reconciliation_graph":
        return {"action": action, "result": reconciliation_graph.build_reconciliation_graph(list(p.get("lines") or []))}
    if action == "tolling_scenario_matrix":
        return {"action": action, "result": tolling_scenario_matrix.build_tolling_matrix(str(p.get("anchor_date") or ""), str(p.get("as_of") or ""), list(p.get("scenarios") or []))}
    if action == "table_span_normalizer":
        return {"action": action, "result": table_span_normalizer.normalize_html_tables(str(p.get("html") or ""), max_cells=int(p.get("max_cells", 20000)))}
    if action == "appeal_packet_compiler":
        return {"action": action, "result": appeal_packet_compiler.compile_appeal_packet(case_id_hash=str(p.get("case_id_hash") or ""), lang=str(p.get("lang") or "en"), facts=list(p.get("facts") or []), citations=list(p.get("citations") or []), exhibits=list(p.get("exhibits") or []), form_id=str(p.get("form_id") or "KH-IDX"))}
    if action == "release_bundle_gate":
        return {"action": action, "result": release_bundle_gate.verify_manifest_entries(Path(str(p.get("root") or ".")), Path(str(p.get("manifest_path") or "MANIFEST.sha256")))}
    if action == "reading_mode":
        return {"action": action, "result": reading_mode.build_reading_mode(str(p.get("text") or ""), lang=str(p.get("lang") or "en"), max_line_chars=int(p.get("max_line_chars",72)))}
    if action == "proof_bundle":
        return {"action": action, "result": proof_bundle.build_proof_bundle(repo_root=str(p.get("repo_root") or "."), manifest_path=str(p.get("manifest_path") or "MANIFEST.sha256"), include_snapshot=bool(p.get("include_snapshot", True)))}
    if action == "contradiction_detector":
        return {"action": action, "result": contradiction_detector.detect_contradictions(list(p.get("lines") or []))}
    if action == "packet_export_gate":
        return {"action": action, "result": packet_export_gate.gate_packet_export(case_id_hash=str(p.get("case_id_hash") or ""), lang=str(p.get("lang") or "en"), facts=list(p.get("facts") or []), citations=list(p.get("citations") or []), exhibits=list(p.get("exhibits") or []), text=str(p.get("text") or ""), cohort_size=p.get("cohort_size"), min_k=int(p.get("min_k",5)), strict_k=int(p.get("strict_k",11)), form_id=str(p.get("form_id") or "KH-IDX"))}
    if action == "provenance_completeness_gate":
        return {"action": action, "result": provenance_completeness_gate.check_provenance_completeness(list(p.get("entries") or []), require_provenance=bool(p.get("require_provenance", True)), require_reason_key=bool(p.get("require_reason_key", True)))}
    if action == "telemetry_export_gate":
        return {"action": action, "result": telemetry_export_gate.gate_telemetry_export(str(p.get("text") or ""), cohort_size=p.get("cohort_size"), min_k=int(p.get("min_k",5)), strict_k=int(p.get("strict_k",11)))}
    if action == "rule_effective_window":
        return {"action": action, "result": rule_effective_window.check_effective_window(as_of=str(p.get("as_of") or ""), effective_start=str(p.get("effective_start") or ""), effective_end=p.get("effective_end"), rule_id=str(p.get("rule_id") or ""), citation=str(p.get("citation") or ""))}
    if action == "statutory_window":
        return {"action": action, "result": statutory_window.evaluate_statutory_window(statute_id=str(p.get("statute_id") or ""), effective_from=str(p.get("effective_from") or ""), effective_to=p.get("effective_to"), sol_days=int(p.get("sol_days",0)), date_of_service=str(p.get("date_of_service") or ""), anchor_date=p.get("anchor_date"))}
    if action == "vob_term_partition":
        return {"action": action, "result": vob_term_partition.partition_vob_terms(list(p.get("terms") or []))}
    if action == "hmac_scrub":
        rows = p.get("rows")
        if rows is not None:
            return {"action": action, "result": hmac_scrub.suppress_small_cohorts(list(rows), cohort_key=str(p.get("cohort_key") or "cohort"), k_min=int(p.get("k_min",5)))}
        return {"action": action, "result": {"digest": hmac_scrub.pseudonymize_identifier(str(p.get("value") or ""), str(p.get("salt") or ""))}}
    if action == "dispute_letter_compose":
        lines = p.get("lines")
        if lines is None:
            text = str(p.get("jsonl_text") or "")
            lines = text.splitlines()
        return {"action": action, "result": dispute_letter_composer.compose_dispute_letter(str(p.get("claim_id") or ""), list(lines), billed_cents=int(p.get("billed_cents",0)), strict_raise=bool(p.get("strict_raise", False)), statute_window=p.get("statute_window"), strict_statute_raise=bool(p.get("strict_statute_raise", False)))}
    if action == "case_next_steps":
        return {"action": action, "result": case_next_steps.build_next_steps(lang=str(p.get("lang") or "en"), blocked=bool(p.get("blocked", False)), unverified_term_ids=list(p.get("unverified_term_ids") or []), missing_evidence=bool(p.get("missing_evidence", False)), expired_window=bool(p.get("expired_window", False)), disclosure_blocked=bool(p.get("disclosure_blocked", False)))}
    if action == "direct_pay_benchmark":
        lines = list(p.get("lines") or p.get("billed_lines") or p.get("items") or p.get("line_items") or [])
        return {"action": action, "result": direct_pay_benchmark.benchmark_bill_lines(lines, threshold_pct=int(p.get("threshold_pct",10)), benchmark_source=str(p.get("benchmark_source") or ""), benchmark_date=str(p.get("benchmark_date") or ""))}
    if action == "direct_pay_dispute_draft":
        return {"action": action, "result": direct_pay_dispute_draft.build_direct_pay_dispute_draft(claim_id=str(p.get("claim_id") or ""), lines=list(p.get("lines") or []), threshold_pct=int(p.get("threshold_pct",10)), benchmark_source=str(p.get("benchmark_source") or ""), benchmark_date=str(p.get("benchmark_date") or ""), lang=str(p.get("lang") or "en"))}
    if action == "direct_pay_vs_oon_diff":
        return {"action": action, "result": direct_pay_vs_oon_diff.compare_direct_pay_vs_oon(claim_id=str(p.get("claim_id") or ""), lines=list(p.get("lines") or []), billed_cents=int(p.get("billed_cents",0)), qpa_cents=int(p.get("qpa_cents",0)), plan_paid_cents=int(p.get("plan_paid_cents",0)), sb1071_cap_cents=(None if p.get("sb1071_cap_cents") is None else int(p.get("sb1071_cap_cents"))), has_act252_disclosure=bool(p.get("has_act252_disclosure", False)), threshold_pct=int(p.get("threshold_pct",10)), benchmark_source=str(p.get("benchmark_source") or ""), benchmark_date=str(p.get("benchmark_date") or ""))}
    if action == "counter_offer_matrix":
        return {"action": action, "result": counter_offer_matrix.build_counter_offer_matrix(billed_cents=int(p.get("billed_cents",0)), benchmark_cents=int(p.get("benchmark_cents",0)), posted_cash_cents=int(p.get("posted_cash_cents",0)), state_median_cents=int(p.get("state_median_cents",0)), threshold_pct=int(p.get("threshold_pct",10)))}
    if action == "coding_overlay_check":
        return {"action": action, "result": coding_overlay_check.check_coding_overlays(list(p.get("lines") or []))}
    if action == "dispute_preflight_gate":
        return {"action": action, "result": dispute_preflight_gate.run_dispute_preflight(lines=list(p.get("lines") or []), benchmark_source=str(p.get("benchmark_source") or ""), benchmark_date=str(p.get("benchmark_date") or ""), threshold_pct=int(p.get("threshold_pct",10)), text=str(p.get("text") or ""), cohort_size=int(p.get("cohort_size",0)), min_k=int(p.get("min_k",11)))}
    if action == "direct_pay_audit_pack":
        return {"action": action, "result": direct_pay_audit_pack.build_direct_pay_audit_pack(
            claim_id=str(p.get("claim_id") or ""), lines=list(p.get("lines") or []), benchmark_source=str(p.get("benchmark_source") or ""), benchmark_date=str(p.get("benchmark_date") or ""), threshold_pct=int(p.get("threshold_pct",10)), text=str(p.get("text") or ""), cohort_size=int(p.get("cohort_size",0)), min_k=int(p.get("min_k",11)), lang=str(p.get("lang") or "en"), posted_rates=(list(p.get("posted_rates")) if p.get("posted_rates") is not None else None), snapshot_source=str(p.get("snapshot_source") or ""), snapshot_date=str(p.get("snapshot_date") or ""), provider_name=str(p.get("provider_name") or ""), provider_npi=str(p.get("provider_npi") or ""), posted_cash_rates=(list(p.get("posted_cash_rates")) if p.get("posted_cash_rates") is not None else None), state_median_rates=(list(p.get("state_median_rates")) if p.get("state_median_rates") is not None else None), medicare_rates=(list(p.get("medicare_rates")) if p.get("medicare_rates") is not None else None),
            household_size=p.get("household_size"), annual_income_cents=p.get("annual_income_cents"), anchor_rate_cents=p.get("anchor_rate_cents"),
            free_care_max_fpl_pct=p.get("free_care_max_fpl_pct",200), discount_max_fpl_pct=p.get("discount_max_fpl_pct",400), hardship_balance_to_income_pct=p.get("hardship_balance_to_income_pct",10),
            medicaid_screen_completed=p.get("medicaid_screen_completed",False),
            has_coverage_or_network_issue=p.get("has_coverage_or_network_issue",False), act_252_disclosure_violation=p.get("act_252_disclosure_violation",False), gfe_variance_over_400_cents=p.get("gfe_variance_over_400_cents",False), fap_noncompliance_or_improper_eca=p.get("fap_noncompliance_or_improper_eca",False), payer_eob_conflict=p.get("payer_eob_conflict",False),
            hospital_responded=p.get("hospital_responded",True), days_since_initial_dispute=p.get("days_since_initial_dispute",0), response_sla_days=p.get("response_sla_days",30),
            shadow_lines=(list(p.get("shadow_lines")) if p.get("shadow_lines") is not None else None), shadow_threshold_bps=p.get("shadow_threshold_bps",1000),
        )}
    if action == "cash_rate_snapshot_diff":
        return {"action": action, "result": cash_rate_snapshot_diff.diff_cash_rates(lines=list(p.get("lines") or []), posted_rates=list(p.get("posted_rates") or []), threshold_pct=int(p.get("threshold_pct",10)), snapshot_source=str(p.get("snapshot_source") or ""), snapshot_date=str(p.get("snapshot_date") or ""))}
    if action == "reference_ceiling":
        return {"action": action, "result": reference_ceiling.compute_reference_ceiling(lines=list(p.get("lines") or []), posted_cash_rates=list(p.get("posted_cash_rates") or []), state_median_rates=list(p.get("state_median_rates") or []), medicare_rates=list(p.get("medicare_rates") or []), threshold_pct=int(p.get("threshold_pct",10)), snapshot_source=str(p.get("snapshot_source") or ""), snapshot_date=str(p.get("snapshot_date") or ""))}
    if action == "itemized_bill_completeness":
        return {"action": action, "result": itemized_bill_completeness.check_itemized_bill_completeness(lines=list(p.get("lines") or []), claim_id=str(p.get("claim_id") or ""), provider_name=str(p.get("provider_name") or ""), provider_npi=str(p.get("provider_npi") or ""))}
    if action == "counter_offer_outcome_simulator":
        return {"action": action, "result": counter_offer_outcome_simulator.simulate_counter_offers(billed_cents=int(p.get("billed_cents",0)), posted_cash_cents=int(p.get("posted_cash_cents",0)), median_cents=int(p.get("median_cents",0)), reference_ceiling_cents=int(p.get("reference_ceiling_cents",0)), prompt_pay_discount_pct=int(p.get("prompt_pay_discount_pct",0)))}
    if action == "fap_eligibility_preflight":
        return {"action": action, "result": fap_eligibility_preflight.check_fap_preflight(is_nonprofit=p.get("is_nonprofit"), fap_policy_seen=bool(p.get("fap_policy_seen",False)), fap_application_submitted=bool(p.get("fap_application_submitted",False)), income_docs_ready=bool(p.get("income_docs_ready",False)), bill_in_collections=bool(p.get("bill_in_collections",False)), financial_assistance_screened=bool(p.get("financial_assistance_screened",False)))}
    if action == "facility_fee_anomaly":
        return {"action": action, "result": facility_fee_anomaly.detect_facility_fee_anomalies(list(p.get("lines") or []))}
    if action == "dispute_timeline_packet":
        return {"action": action, "result": dispute_timeline_packet.build_dispute_timeline(case_id=str(p.get("case_id") or ""), events=list(p.get("events") or []))}
    if action == "duplicate_line_detector":
        return {"action": action, "result": duplicate_line_detector.detect_duplicate_lines(lines=list(p.get("lines") or []), max_units=int(p.get("max_units",24)))}

    if action == "episode_rollup":
        ek = p.get("episode_key_fields")
        return {"action": action, "result": episode_rollup.rollup_episode(lines=list(p.get("lines") or []), episode_key_fields=(list(ek) if ek is not None else None))}

    if action == "pa_fap_escalation":
        return {"action": action, "result": pa_fap_escalation.build_pa_fap_escalation(
            household_size=p.get("household_size",1),
            annual_income_cents=p.get("annual_income_cents",0),
            billed_cents=p.get("billed_cents",0),
            anchor_rate_cents=p.get("anchor_rate_cents",0),
            free_care_max_fpl_pct=p.get("free_care_max_fpl_pct",200),
            discount_max_fpl_pct=p.get("discount_max_fpl_pct",400),
            hardship_balance_to_income_pct=p.get("hardship_balance_to_income_pct",10),
            medicaid_screen_completed=p.get("medicaid_screen_completed",False),
            has_coverage_or_network_issue=p.get("has_coverage_or_network_issue",False),
            act_252_disclosure_violation=p.get("act_252_disclosure_violation",False),
            gfe_variance_over_400_cents=p.get("gfe_variance_over_400_cents",False),
            fap_noncompliance_or_improper_eca=p.get("fap_noncompliance_or_improper_eca",False),
            payer_eob_conflict=p.get("payer_eob_conflict",False),
            hospital_responded=p.get("hospital_responded",True),
            days_since_initial_dispute=p.get("days_since_initial_dispute",0),
            response_sla_days=p.get("response_sla_days",30),
        )}

    if action == "shadow_eob_reprice":
        kwargs = {"lines": p.get("lines")}
        if "threshold_bps" in p:
            kwargs["threshold_bps"] = p.get("threshold_bps")
        if "priority" in p:
            kwargs["priority"] = p.get("priority")
        return {"action": action, "result": shadow_eob_reprice.build_shadow_eob(**kwargs)}

    if action == "itemized_bill_gate":
        return {"action": action, "result": itemized_bill_gate.evaluate_itemized_bill_gate(claim_id=str(p.get("claim_id") or ""), provider_name=str(p.get("provider_name") or ""), provider_npi=str(p.get("provider_npi") or ""), lines=list(p.get("lines") or []), facility=str(p.get("facility") or ""), service_dates=str(p.get("service_dates") or ""))}

    if action == "x12_claim_diff":
        return {"action": action, "result": x12_claim_diff.diff_x12_pair(
            str(p.get("submitted_837p") or p.get("submitted") or ""),
            str(p.get("remittance_835") or p.get("remittance") or ""),
            ledger_path=(p.get("ledger_path") or None),
            case_id=str(p.get("case_id") or ""),
        )}

    if action == "x12_835_837_diff":
        return {"action": action, "result": x12_835_837_diff.diff_x12_835_837(
            submitted_x12=str(p.get("submitted_x12") or p.get("submitted_837p") or p.get("submitted") or ""),
            remittance_x12=str(p.get("remittance_x12") or p.get("remittance_835") or p.get("remittance") or ""),
            claim_id=str(p.get("claim_id") or ""),
            ledger_path=(p.get("ledger_path") or None),
        )}

    if action == "statutory_crossref":
        return {"action": action, "result": statutory_crossref.lookup_codes(
            carc_codes=list(p.get("carc_codes") or []),
            rarc_codes=list(p.get("rarc_codes") or []),
            cpt_codes=list(p.get("cpt_codes") or []),
            include_pa=bool(p.get("include_pa", True)),
            include_federal=bool(p.get("include_federal", True)),
        )}

    if action == "mrf_delta_tracker":
        return {"action": action, "result": mrf_delta_tracker.diff_mrf_snapshots(
            baseline_rates=list(p.get("baseline_rates") or []),
            current_snapshot=list(p.get("current_snapshot") or []),
            previous_snapshot=(list(p.get("previous_snapshot")) if p.get("previous_snapshot") is not None else None),
            top_n=int(p.get("top_n", 25)),
        )}

    if action == "adversarial_billing_fuzzer":
        cases = adversarial_billing_fuzzer.generate_corpus(seed=int(p.get("seed", 42)), count=int(p.get("count", 200)))
        result = {"summary": adversarial_billing_fuzzer.summarize_corpus(cases)}
        if bool(p.get("include_cases", False)):
            result["cases"] = cases
        return {"action": action, "result": result}

    if action == "statutory_deadline_engine":
        if p.get("ledger_path"):
            return {"action": action, "result": statutory_deadline_engine.deadlines_from_ledger(ledger_path=str(p.get("ledger_path")), as_of=p.get("as_of") or date.today().isoformat())}
        return {"action": action, "result": statutory_deadline_engine.compute_deadlines(
            as_of=p.get("as_of") or date.today().isoformat(),
            first_collection_notice_date=p.get("first_collection_notice_date"),
            denial_date=p.get("denial_date"),
            open_negotiation_start_date=p.get("open_negotiation_start_date"),
            open_negotiation_end_date=p.get("open_negotiation_end_date"),
            service_date=p.get("service_date"),
            toll_days=int(p.get("toll_days", 0)),
        )}

    if action == "mrf_variance_engine":
        return {"action": action, "result": mrf_variance_engine.evaluate_variance(
            billed_lines=list(p.get("billed_lines") or []),
            reference_rows=list(p.get("reference_rows") or []),
            default_band=str(p.get("default_band", "1.10")),
        )}

    if action == "gfe_drift_engine":
        return {"action": action, "result": gfe_drift_engine.evaluate_gfe_drift(
            gfe_lines=list(p.get("gfe_lines") or []),
            actual_lines=list(p.get("actual_lines") or []),
            gfe_date=p.get("gfe_date"),
            bill_date=p.get("bill_date"),
            as_of=p.get("as_of"),
            threshold_cents=int(p.get("threshold_cents", gfe_drift_engine.PPDR_THRESHOLD_CENTS)),
            window_days=int(p.get("window_days", gfe_drift_engine.PPDR_WINDOW_DAYS)),
        )}

    if action == "cash_settlement_ladder":
        return {"action": action, "result": cash_settlement_ladder.build_ladder(
            billed_cents=p.get("billed_cents", 0),
            medicare_cents=p.get("medicare_cents"),
            fmv_cents=p.get("fmv_cents"),
            mrf_p10_cents=p.get("mrf_p10_cents"),
            mrf_p50_cents=p.get("mrf_p50_cents"),
            cash_cents=p.get("cash_cents"),
            prompt_pay_discount_pct=str(p.get("prompt_pay_discount_pct", "0.05")),
        )}

    if action == "ncci_unbundling_engine":
        return {"action": action, "result": ncci_unbundling_engine.evaluate_direct_bill_ncci(p)}

    if action == "section_501r_gate":
        return {"action": action, "result": section_501r_gate.evaluate_501r_gate(p)}

    if action == "provenance_poison_pill":
        return {"action": action, "result": provenance_poison_pill.verify_provenance_records(p)}

    if action == "bilingual_counter_offer":
        return {"action": action, "result": bilingual_counter_offer.build_bilingual_counter_offer(p)}

    if action == "self_pay_dispute_engine":
        return {"action": action, "result": self_pay_dispute_engine.build_self_pay_dispute(
            billed_lines=list(p.get("billed_lines") or []),
            reference_rows=list(p.get("reference_rows") or []),
            mrf_rows=list(p.get("mrf_rows") or []),
            provenance_records=list(p.get("provenance_records") or []),
            gfe_lines=list(p.get("gfe_lines") or []),
            actual_lines=list(p.get("actual_lines") or []),
            gfe_date=p.get("gfe_date"),
            bill_date=p.get("bill_date"),
            as_of=p.get("as_of"),
            billed_cents=p.get("billed_cents"),
            medicare_cents=p.get("medicare_cents"),
            fmv_cents=p.get("fmv_cents"),
            mrf_p10_cents=p.get("mrf_p10_cents"),
            mrf_p50_cents=p.get("mrf_p50_cents"),
            cash_cents=p.get("cash_cents"),
            prompt_pay_discount_pct=str(p.get("prompt_pay_discount_pct", "0.05")),
            mrf_max_age_days=int(p.get("mrf_max_age_days", 365)),
            claim_lines=list(p.get("claim_lines") or []),
            gfe_items=list(p.get("gfe_items") or []),
            initial_bill_date=p.get("initial_bill_date"),
            evaluation_date=p.get("evaluation_date"),
        )}

    if action == "mrf_provenance_guard":
        return {"action": action, "result": mrf_provenance_guard.evaluate_mrf_rows(
            rows=list(p.get("rows") or []),
            as_of=p.get("as_of"),
            max_age_days=int(p.get("max_age_days", 365)),
        )}

    if action == "split_bill_reconciler":
        return {"action": action, "result": split_bill_reconciler.reconcile_split_bills(
            gfe_lines=list(p.get("gfe_lines") or []),
            invoices=list(p.get("invoices") or []),
        )}

    if action == "gfe_ppdr_eligibility":
        return {"action": action, "result": gfe_ppdr_eligibility.evaluate_gfe_ppdr_eligibility(
            claim_lines=list(p.get("claim_lines") or p.get("billed_lines") or []),
            gfe_items=list(p.get("gfe_items") or p.get("gfe_lines") or []),
            threshold_cents=int(p.get("threshold_cents", gfe_ppdr_eligibility.GFE_PPDR_THRESHOLD_CENTS)),
            initial_bill_date=p.get("initial_bill_date") or p.get("bill_date"),
            evaluation_date=p.get("evaluation_date") or p.get("as_of"),
            filing_window_days=int(p.get("filing_window_days", gfe_ppdr_eligibility.GFE_PPDR_FILING_WINDOW_DAYS)),
        )}

    if action == "mrf_snapshot_indexer":
        return {"action": action, "result": mrf_snapshot_indexer.index_mrf_snapshot(rows=list(p.get("rows") or []), as_of=p.get("as_of"), max_age_days=int(p.get("max_age_days", 365)), source_name=str(p.get("source_name") or "local_mrf_snapshot"))}
    if action == "mrf_snapshot_index_file":
        loaded = mrf_file_loader.load_mrf_rows(str(p.get("path") or p.get("file") or ""), fmt=str(p.get("format") or "auto"))
        result = mrf_snapshot_indexer.index_mrf_snapshot(rows=list(loaded.get("rows") or []), as_of=p.get("as_of"), max_age_days=int(p.get("max_age_days", 365)), source_name=str(p.get("source_name") or loaded.get("source_path") or "local_mrf_snapshot"))
        result["source_path"] = loaded.get("source_path")
        result["source_format"] = loaded.get("format")
        result["source_sha256"] = loaded.get("snapshot_sha256")
        return {"action": action, "result": result}
    if action == "state_rate_benchmark":
        return {"action": action, "result": state_rate_benchmark.evaluate_state_rate_benchmark(billed_lines=list(p.get("billed_lines") or []), benchmark_rows=list(p.get("benchmark_rows") or []), band_pct=str(p.get("band_pct", "110")))}
    if action == "itemized_bill_gate_v2":
        return {"action": action, "result": itemized_bill_gate_v2.evaluate_itemized_bill_gate_v2(lines=list(p.get("lines") or p.get("billed_lines") or []), require_rev_code=bool(p.get("require_rev_code", False)))}
    if action == "junk_fee_detector":
        return {"action": action, "result": junk_fee_detector.detect_junk_fees(lines=list(p.get("lines") or p.get("billed_lines") or []))}
    if action == "gfe_ppdr_autopack":
        return {"action": action, "result": gfe_ppdr_autopack.build_gfe_ppdr_autopack(gfe_lines=list(p.get("gfe_lines") or []), actual_lines=list(p.get("actual_lines") or []), claim_lines=list(p.get("claim_lines") or []), gfe_items=list(p.get("gfe_items") or []), gfe_date=p.get("gfe_date"), bill_date=p.get("bill_date"), initial_bill_date=p.get("initial_bill_date"), as_of=p.get("as_of"), evaluation_date=p.get("evaluation_date"))}
    if action == "settlement_offer_planner":
        return {"action": action, "result": settlement_offer_planner.plan_settlement_offer(account_ref=str(p.get("account_ref") or ""), provider_or_collector=str(p.get("provider_or_collector") or ""), billed_cents=p.get("billed_cents", 0), medicare_cents=p.get("medicare_cents"), fmv_cents=p.get("fmv_cents"), mrf_p10_cents=p.get("mrf_p10_cents"), mrf_p50_cents=p.get("mrf_p50_cents"), cash_cents=p.get("cash_cents"), prompt_pay_discount_pct=str(p.get("prompt_pay_discount_pct", "0.05")), response_deadline_days=int(p.get("response_deadline_days", 30)))}
    if action == "coverage_charity_router":
        return {"action": action, "result": coverage_charity_router.route_coverage_charity(section_501r=p.get("section_501r"), fap_profile=p.get("fap_profile"))}
    if action == "dispute_packet_autobuilder":
        return {"action": action, "result": dispute_packet_autobuilder.autobuild_dispute_packet(case_id=str(p.get("case_id") or "CASE"), billed_lines=list(p.get("billed_lines") or []), reference_rows=list(p.get("reference_rows") or []), mrf_rows=list(p.get("mrf_rows") or []), provenance_records=list(p.get("provenance_records") or []), gfe_lines=list(p.get("gfe_lines") or []), actual_lines=list(p.get("actual_lines") or []), gfe_items=list(p.get("gfe_items") or []), claim_lines=list(p.get("claim_lines") or []), invoices=list(p.get("invoices") or []), as_of=p.get("as_of"), bill_date=p.get("bill_date"), billed_cents=p.get("billed_cents"), medicare_cents=p.get("medicare_cents"), fmv_cents=p.get("fmv_cents"), mrf_p10_cents=p.get("mrf_p10_cents"), mrf_p50_cents=p.get("mrf_p50_cents"), cash_cents=p.get("cash_cents"), section_501r=p.get("section_501r"), fap_profile=p.get("fap_profile"), ncci_unbundled=bool(p.get("ncci_unbundled", False)), provider_unresponsive=bool(p.get("provider_unresponsive", False)))}
    if action == "dispute_timeline_ledger":
        return {"action": action, "result": dispute_timeline_ledger.build_dispute_timeline_ledger(case_id=str(p.get("case_id") or "CASE"), events=list(p.get("events") or []), prev_hash=str(p.get("prev_hash") or "0"*64))}
    if action == "escalation_playbook":
        return {"action": action, "result": escalation_playbook.route_escalation(itemized_bill_ready=bool(p.get("itemized_bill_ready", False)), over_benchmark=bool(p.get("over_benchmark", False)), ppdr_eligible=bool(p.get("ppdr_eligible", False)), section_501r_hold=bool(p.get("section_501r_hold", False)), ncci_unbundled=bool(p.get("ncci_unbundled", False)), junk_fees=bool(p.get("junk_fees", False)), provider_unresponsive=bool(p.get("provider_unresponsive", False)), packet=p.get("packet") if isinstance(p.get("packet"), dict) else None)}
    if action == "installment_plan_matrix":
        return {"action": action, "result": installment_plan_matrix.build_installment_plan_matrix(balance_cents=p.get("balance_cents", 0), months_options=list(p.get("months_options") or [3,6,12,24]), min_monthly_cents=int(p.get("min_monthly_cents", 2500)))}
    if action == "collector_freeze_guard":
        return {"action": action, "result": collector_freeze_guard.evaluate_collector_freeze_guard(account_status=str(p.get("account_status") or ""), collector_contacted=bool(p.get("collector_contacted", False)), written_validation_requested=bool(p.get("written_validation_requested", False)), disputed_in_writing=bool(p.get("disputed_in_writing", False)), last_notice_date=p.get("last_notice_date"), days_since_notice=p.get("days_since_notice"))}
    if action == "cash_price_benchmark_gate":
        return {"action": action, "result": cash_price_benchmark_gate.evaluate_cash_price_benchmark_gate(billed_lines=list(p.get("billed_lines") or p.get("lines") or []), benchmark_rows=list(p.get("benchmark_rows") or p.get("reference_rows") or []), threshold_pct=str(p.get("threshold_pct", "110")))}
    if action == "charge_code_crosswalk":
        return {"action": action, "result": charge_code_crosswalk.apply_charge_code_crosswalk(lines=list(p.get("lines") or p.get("billed_lines") or []), crosswalk=list(p.get("crosswalk") or []))}
    if action == "multi_encounter_cohort":
        return {"action": action, "result": multi_encounter_cohort.analyze_multi_encounter_cohort(encounters=list(p.get("encounters") or []), drift_pct=str(p.get("drift_pct", "10")))}
    if action == "exhibit_hash_binder":
        return {"action": action, "result": exhibit_hash_binder.bind_exhibits(exhibits=list(p.get("exhibits") or []))}
    if action == "statute_packet_router":
        return {"action": action, "result": statute_packet_router.route_statute_packet(facility_type=str(p.get("facility_type") or ""), nonprofit_501c3=p.get("nonprofit_501c3"), has_gfe=bool(p.get("has_gfe", False)), has_collections=bool(p.get("has_collections", False)), state=str(p.get("state") or "PA"))}
    if action == "unbundling_stripper":
        return {"action": action, "result": unbundling_stripper.strip_unbundling_and_duplicates(payload=p if isinstance(p, dict) else {})}
    if action == "bill_intake":
        return {"action": action, "result": bill_intake.normalize_bill_lines(list(p.get("lines") or p.get("items") or p.get("line_items") or p.get("billed_lines") or []))}
    if action == "bill_intake_csv":
        return {"action": action, "result": bill_intake.normalize_csv_bill(str(p.get("csv_text") or ""))}
    if action == "mrf_index_build":
        return {"action": action, "result": mrf_index_cache.build_mrf_index(list(p.get("rows") or p.get("items") or []), source_label=str(p.get("source_label") or "mrf"))}
    if action == "mrf_index_lookup":
        return {"action": action, "result": mrf_index_cache.lookup_benchmark(p.get("index_doc") or {}, code=str(p.get("code") or ""), npi=str(p.get("npi") or ""), dos=str(p.get("dos") or ""))}
    if action == "ppdr_packet_build":
        return {"action": action, "result": ppdr_packet_builder.build_ppdr_packet(gfe=dict(p.get("gfe") or {}), final_bill=dict(p.get("final_bill") or {}))}
    if action == "itemized_demand":
        return {"action": action, "result": itemized_demand.generate_itemized_demand(provider_name=str(p.get("provider_name") or "Provider"), account_ref=str(p.get("account_ref") or "ACCOUNT"), patient_label=str(p.get("patient_label") or "Patient"), lang=str(p.get("lang") or "en"))}
    if action == "relief_triage":
        return {"action": action, "result": relief_triage.triage_relief(billed_cents=int(p.get("billed_cents") or 0), cash_benchmark_cents=(None if p.get("cash_benchmark_cents") is None else int(p.get("cash_benchmark_cents"))), is_nonprofit_hospital=bool(p.get("is_nonprofit_hospital", False)), fpl_percent=(None if p.get("fpl_percent") is None else int(p.get("fpl_percent"))), has_collections=bool(p.get("has_collections", False)))}
    if action == "collections_defense_kit":
        return {"action": action, "result": collections_defense_kit.build_collections_kit(collector=str(p.get("collector") or "Collector"), account_ref=str(p.get("account_ref") or "ACCOUNT"), notice_date=str(p.get("notice_date") or ""), contact_log=list(p.get("contact_log") or []))}
    if action == "cohort_audit":
        return {"action": action, "result": cohort_audit.audit_cohort(list(p.get("records") or p.get("rows") or []))}
    if action == "cohort_audit_csv":
        report = cohort_audit.audit_cohort(list(p.get("records") or p.get("rows") or []))
        return {"action": action, "result": report, "csv": cohort_audit.cohort_to_csv(report)}
    if action == "packet_verify_manifest":
        from pathlib import Path as _P
        return {"action": action, "result": packet_verifier.verify_manifest_dir(_P(str(p.get("root") or p.get("packet_dir") or ".")))}
    if action == "case_workspace_init":
        return {"action": action, "result": case_workspace.init_case_workspace(cases_root=str(p.get("cases_root") or "cases"), case_id=str(p.get("case_id") or ""))}
    if action == "outcome_library_aggregate":
        return {"action": action, "result": outcome_library.aggregate_outcomes(list(p.get("rows") or p.get("records") or []), min_k=int(p.get("min_k", 5)))}

    if action == "advocate_handoff_summary":
        return {"action": action, "result": advocate_handoff_summary.build_advocate_handoff_summary(case_id=str(p.get("case_id") or ""), flagged_lines=list(p.get("flagged_lines") or []), total_billed_cents=int(p.get("total_billed_cents",0)), total_target_cents=int(p.get("total_target_cents",0)), citation_ids=list(p.get("citation_ids") or []), evidence_hashes=list(p.get("evidence_hashes") or []), next_steps=list(p.get("next_steps") or []))}
    import difflib
    suggestions = difflib.get_close_matches(action, SUPPORTED_ACTIONS, n=3, cutoff=0.4)
    hint = f" Did you mean: {', '.join(suggestions)}?" if suggestions else ""
    raise ValueError(f"unknown action: {action}.{hint} Use --list-actions --describe --lang en.")


def _attach_contract_term_provenance(entry: dict, payload: dict) -> dict:
    # Backward-compatible helper (additive). Existing flag paths use contract_term_flags.
    raw = payload.get("provenance") if isinstance(payload, dict) else None
    if raw is None:
        return entry
    from .contract_term_provenance import normalize_provenance
    term_key = str(entry.get("term_key") or entry.get("field") or payload.get("term_key") or "")
    normalized = normalize_provenance(raw, term_key=term_key)
    if normalized is not None:
        entry["provenance"] = normalized
    return entry


def _build_unverified_contract_term_entry(payload: dict) -> dict:
    # Compatibility helper for callers expecting a single-entry builder.
    entry = {
        "code": "UNVERIFIED_CONTRACT_TERM",
        "term_key": payload.get("term_key"),
        "status": "unverified",
    }
    if payload.get("field"):
        entry["field"] = payload["field"]
    if payload.get("reason"):
        entry["reason"] = payload["reason"]
    return _attach_contract_term_provenance(entry, payload)


def _human_summary(result: Dict[str, Any]) -> str:
    lines = []
    action = result.get("action")
    if action:
        lines.append(f"action: {action}")
    if result.get("ok") is False:
        err = result.get("error") or {}
        lines.append(f"error: {err.get('type','Error')}: {err.get('message',err)}")
        return "\n".join(lines) + "\n"
    res = result.get("result")
    if isinstance(res, dict):
        for k in ("gate_status","ppdr_eligible","over_threshold","total_disputed","total_disputed_cents","unquoted_total_cents","unquoted_line_count","quarantined_count","poison_pill_detected","packet_sha256","route","status","flagged_count","over_count","incomplete_count","entry_count","head_hash","line_count","missing_benchmark_count","total_overage_cents"):
            if k in res:
                lines.append(f"{k}: {res[k]}")
        if isinstance(res.get("summary"), str) and res.get("summary"):
            lines.append(f"summary: {res['summary']}")
        totals = res.get("totals")
        if isinstance(totals, dict):
            for k in ("billed_total","gfe_total","gfe_variance","gfe_ppdr_eligible","flagged_line_count"):
                if k in totals:
                    lines.append(f"totals.{k}: {totals[k]}")
        next_steps = res.get("next_steps")
        if isinstance(next_steps, list) and next_steps:
            lines.append("next_steps:")
            for step in next_steps[:8]:
                lines.append(f"- {step}")
        actions = res.get("actions")
        if isinstance(actions, list) and actions and not next_steps:
            lines.append("actions:")
            for a in actions[:8]:
                if isinstance(a, dict):
                    lines.append(f"- {a.get('action')} (priority {a.get('priority')})")
                else:
                    lines.append(f"- {a}")
        reason_codes = res.get("reason_codes")
        if isinstance(reason_codes, list) and reason_codes:
            lines.append("reason_codes: " + ", ".join(str(x) for x in reason_codes[:12]))
    if not lines:
        lines.append(json.dumps(result, sort_keys=True, ensure_ascii=False))
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Keystone wildcards API (JSON in/out, stdlib-only).",
        epilog=(
            "Examples:\n"
            "  python3 -m wildcards.wc_api --list-actions --describe --lang en\n"
            "  python3 -m wildcards.wc_api --list-actions --search direct_pay --format text\n"
            "  python3 -m wildcards.wc_api --action direct_pay_benchmark --input bill.json\n"
            "  echo '{\"billed_cents\":20000}' | python3 -m wildcards.wc_api --action cash_price_benchmark_gate --input -\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--action", help="Action name (use --list-actions to discover)")
    ap.add_argument("--input", help="JSON input file path, or '-' for stdin (default: stdin)")
    ap.add_argument("--output", help="Output file path, or '-' for stdout (default: stdout)")
    ap.add_argument("--list-actions", action='store_true', help="List supported actions and exit")
    ap.add_argument("--describe", action='store_true', help="Include plain-language descriptions (with --list-actions)")
    ap.add_argument("--search", help="Filter --list-actions by keyword (matches action name/category/label)")
    ap.add_argument("--lang", default='en', help="Language for descriptions (en|es)")
    ap.add_argument("--format", choices=["json", "text"], default="json", help="Output format: json (default, machine-stable) or text (human summary)")
    args = ap.parse_args(argv)
    try:
        if args.list_actions:
            actions = sorted(set(SUPPORTED_ACTIONS))
            lang = args.lang or 'en'
            if lang not in SUPPORTED_LANGS:
                err = {
                    "ok": False,
                    "action": args.action,
                    "error": {"type": "ValueError", "message": f"unsupported lang: {lang}; supported: {','.join(SUPPORTED_LANGS)}"},
                    "supported_langs": list(SUPPORTED_LANGS),
                }
                sys.stdout.write(json.dumps(err, sort_keys=True, ensure_ascii=False, indent=2) + "\n")
                return 2
            search = (args.search or "").strip().lower()
            if search:
                filtered = []
                for action_name in actions:
                    meta = ACTION_METADATA.get(action_name, {}).get(lang) or ACTION_METADATA.get(action_name, {}).get('en') or {}
                    hay = " ".join([action_name, str(meta.get('label','')), str(meta.get('category','')), str(meta.get('summary',''))]).lower()
                    if search in hay:
                        filtered.append(action_name)
                actions = filtered
            result: Dict[str, Any] = {"ok": True, "actions": actions, "action_count": len(actions)}
            if args.search:
                result["search"] = args.search
                if not actions:
                    all_actions = sorted(set(SUPPORTED_ACTIONS))
                    q = search
                    close = [a for a in all_actions if q in a or a in q or q[:4] in a][:10]
                    if close:
                        result["suggestions"] = close
            if args.describe or args.format == "text":
                descriptions = {}
                for action_name in actions:
                    meta = ACTION_METADATA.get(action_name, {}).get(lang)
                    if meta is None:
                        # fall back to en metadata if present, else fail closed
                        meta = ACTION_METADATA.get(action_name, {}).get('en')
                    if meta is None:
                        raise ValueError(f"missing action metadata for {action_name} lang={lang}")
                    descriptions[action_name] = meta
                result["schema_version"] = "1.1"
                result["lang"] = lang
                result["descriptions"] = descriptions
            if args.format == "text":
                lines = [f"Keystone wildcard actions ({len(actions)})" + (f" [search={args.search}]" if args.search else "") + f" [lang={lang}]"]
                for action_name in actions:
                    meta = (result.get("descriptions") or {}).get(action_name, {})
                    label = meta.get("label") or action_name
                    cat = meta.get("category") or ""
                    summary = meta.get("summary") or ""
                    cents = " [cents]" if meta.get("requires_cents") else ""
                    suffix = f" — {summary}" if summary else ""
                    prefix = f"[{cat}] " if cat else ""
                    lines.append(f"- {action_name}: {prefix}{label}{cents}{suffix}")
                sys.stdout.write("\n".join(lines) + "\n")
                return 0
            text = json.dumps(result, sort_keys=True, ensure_ascii=False, indent=2) + "\n"
            sys.stdout.write(text)
            return 0
        if not args.action:
            raise ValueError("--action is required (or use --list-actions)")
        if args.input and args.input != '-':
            payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
        else:
            raw = sys.stdin.read()
            payload = json.loads(raw) if raw.strip() else {}
        if payload is None:
            payload = {}
        if not isinstance(payload, dict):
            raise ValueError("payload must be a JSON object")
        result = dispatch(args.action, payload)
        text = _human_summary(result) if args.format == "text" else (json.dumps(result, sort_keys=True, ensure_ascii=False, indent=2) + "\n")
        if args.output and args.output != '-':
            atomic_write_bytes(Path(args.output), text.encode('utf-8'))
        else:
            sys.stdout.write(text)
        return 0
    except Exception as e:
        msg = str(e)
        if isinstance(e, KeyError) and e.args:
            msg = f"missing required field: {e.args[0]}"
        err = {"ok": False, "error": {"type": e.__class__.__name__, "message": msg}, "action": getattr(args, "action", None)}
        text = _human_summary(err) if getattr(args, "format", "json") == "text" else (json.dumps(err, sort_keys=True, ensure_ascii=False, indent=2) + "\n")
        sys.stdout.write(text)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
