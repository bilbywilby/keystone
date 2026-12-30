"""#N10: Deterministic wildcard contract snapshot for CI drift detection."""
from __future__ import annotations
import hashlib, json
from pathlib import Path
from typing import Any, Dict, List
from .wc10_replay_harness import run_golden_replay


def _sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode('utf-8')).hexdigest()


DEFAULT_ACTIONS = [
    'wc01_fee_diff','wc02_reconcile','wc03_clock','wc04_ocr_quarantine','wc05_scrub','wc06_oon','wc07_fap','wc08_chain_build','wc08_chain_verify','wc09_gatekeeper','wc10_replay',
    'packet_preflight','dispute_packet_build','pii_safe_export','deadline_evidence_binder','fee_pack_impact','ocr_handoff_queue','appeal_language_lint','pattern_risk_alerts','evidence_audit_trail','case_replay_pack',
    'fixture_rule_drift_matrix','preflight_policy','redaction_proof_verify','evidence_completeness_scorecard','oon_dispute_explainer','tolling_scenario_simulator','fee_pack_regression_guard','bilingual_appeal_pack','audit_trail_timeline_merge','wildcard_contract_snapshot','disclosure_preflight','statute_window_delta','pack_diff_oracle','reconciliation_graph','tolling_scenario_matrix','table_span_normalizer','appeal_packet_compiler','release_bundle_gate','reading_mode','proof_bundle','contradiction_detector','packet_export_gate','provenance_completeness_gate','telemetry_export_gate','rule_effective_window','statutory_window','vob_term_partition','hmac_scrub','dispute_letter_compose','case_next_steps','direct_pay_benchmark','direct_pay_dispute_draft','direct_pay_vs_oon_diff','counter_offer_matrix','coding_overlay_check','dispute_preflight_gate','direct_pay_audit_pack','cash_rate_snapshot_diff','reference_ceiling','itemized_bill_completeness','counter_offer_outcome_simulator','fap_eligibility_preflight','facility_fee_anomaly','dispute_timeline_packet','advocate_handoff_summary'
    ,'x12_claim_diff','x12_835_837_diff','statutory_crossref','mrf_delta_tracker','adversarial_billing_fuzzer','statutory_deadline_engine'
]
DEFAULT_FIXTURE_PATHS = ['wildcards/fixtures/wc_golden_vectors.json', 'wildcards/tests/fixtures/pa_nsa_vectors.json']

def build_contract_snapshot(repo_root: Path, actions: List[str] | None = None, fixture_paths: List[str] | None = None) -> Dict[str, Any]:
    root = Path(repo_root)
    fixture_paths = fixture_paths or list(DEFAULT_FIXTURE_PATHS)
    actions = actions or DEFAULT_ACTIONS
    fixtures = []
    for rel in sorted(set(fixture_paths)):
        p = root / rel
        if not p.exists():
            raise FileNotFoundError(f"fixture not found: {rel}")
        data = p.read_bytes()
        fixtures.append({'path': rel, 'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)})
    replay = run_golden_replay()
    snap = {
        'schema_version':'1.1',
        'actions': sorted(set(actions)),
        'action_count': len(sorted(set(actions))),
        'fixtures': fixtures,
        'default_fixture_paths': list(DEFAULT_FIXTURE_PATHS),
        'replay_ok': all(replay.values()),
        'replay': replay,
    }
    snap['snapshot_sha256'] = _sha256_text(json.dumps(snap, sort_keys=True, separators=(',',':')))
    return snap
