.PHONY: test health demo scenarios triage case diff gates intake intake-pipe cob drift help wc-replay wc-api wc-snapshot wc-contract-check wc-ledger-verify wc-shadow-check wc-proof-bundle wc-mutation-smoke wc-repro-check dispute-smoke direct-pay-audit

help:
	@echo "Targets: test | health | demo | scenarios | triage | case | diff | gates | intake | intake-pipe | cob | drift"

test:
	PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_*.py'
	PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s wildcards/tests -p 'test_*.py'

wc-replay:
	sh scripts/wc_replay_check.sh

wc-api:
	sh scripts/wc_api.sh --action $(ACTION)

wc-snapshot:
	python3 scripts/audit_wildcards_gate.py

wc-contract-check:
	python3 scripts/check_wc_contract.py

wc-ledger-verify:
	python3 scripts/verify_wc_ledger.py $(LEDGER)

wc-shadow-check:
	python3 scripts/shadow_contract_check.py --require-reason-key

wc-proof-bundle:
	python3 scripts/build_wc_proof_bundle.py --no-snapshot

wc-mutation-smoke:
	PYTHONDONTWRITEBYTECODE=1 python3 scripts/wc_mutation_smoke.py --seed 1337 --cases-per-action 8

wc-repro-check:
	sh scripts/wc_repro_check.sh

health:
	sh scripts/verify_repo_health.sh

demo:
	sh scripts/demo_examples.sh

scenarios:
	python3 scripts/check_scenarios.py examples/scenarios

triage:
	sh scripts/triage_bill_wizard_models.sh .

case:
	python3 scripts/make_case_bundle.py examples/appeal_packet_input.json --out $${TMPDIR:-/tmp}/keystone_case_bundle

diff:
	python3 scripts/rules_shadow_diff.py examples/rules_sample.json examples/rules_sample.json --fail-on-change

gates:
	sh scripts/wildcard_gates.sh

intake:
	python3 scripts/intake_gate.py ingest examples/adversarial/claims_malformed.jsonl --out $${TMPDIR:-/tmp}/keystone_intake_out

intake-pipe:
	python3 scripts/claim_intake_pipeline.py examples/eob_sample.txt --out $${TMPDIR:-/tmp}/keystone_claim_intake

cob:
	PYTHONDONTWRITEBYTECODE=1 python3 -m unittest Health.tests.test_cob_reconciliation Health.tests.test_cob_reconciliation_adversarial Health.tests.test_cob_ledger Health.tests.test_cob_order_invariance Health.tests.test_ocr_canary Health.tests.test_cob_disclosure -v
	PYTHONDONTWRITEBYTECODE=1 python3 scripts/cob_reconcile_check.py

drift:
	sh scripts/check_fold_drift_defaults.sh

dispute-smoke:
	PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_keystone_dispute_cli tests.test_keystone_dispute_ledger tests.test_keystone_dispute_concurrency tests.test_keystone_dispute_vendor_fsm tests.test_keystone_dispute_code_overlay tests.test_keystone_dispute_hold_sla -v

direct-pay-audit:
	@if [ -z "$(INPUT)" ]; then echo "Usage: make direct-pay-audit INPUT=bill.json [OUTPUT=audit.json]"; exit 2; fi
	PYTHONDONTWRITEBYTECODE=1 python3 scripts/direct_pay_audit.py --input "$(INPUT)" $(if $(OUTPUT),--output "$(OUTPUT)",)
