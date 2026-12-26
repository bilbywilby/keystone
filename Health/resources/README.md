# Reference Resources

Reference data used for fixture design, validation rules, and audit scenarios. These files are **reference aids**, not legal advice and not a substitute for source contracts/regulations.

## Files
- `pa_reference_data.json` — Pennsylvania/federal reference anchors (SOL, FDCPA/FCEUA concepts, NSA, 501(r), common timelines) with source notes.
- `cpt_modifier_reference.json` — common CPT/HCPCS modifier reference used in fixtures (e.g., 26, TC, 59, XU).
- `denial_reason_codes.json` — common claim adjustment/denial reason code examples used for denial-rationale scenarios.
- `place_of_service_codes.json` — common CMS place-of-service code reference examples.
- `health_audit_rules.json` — operational audit-rule reference (DUP/TF/MOD/COB/NCCI/ZP).
- `payer_denial_scenarios.json` — synthetic real-world-style denial scenarios for testing.
- `sample_eob_835_reference.json` — synthetic EOB/835-style reference example (no PHI).
- `ncci_ptp_reference.json` — illustrative NCCI PTP-style edit pair examples.
- `appeal_checklist_reference.json` — operational appeal/IDR evidence checklist reference.
- `case_intake_template.json` — de-identified case intake template (no real PHI/PII).
- `common_words_plain_english.json` — plain-English explanations of common bill/insurance words.
- `project_profile.json` — machine-readable project/profile state (entry points, safety, status).
- `phone_script_plain_english.md` — plain-language phone script for calling insurance/provider.
- `dispute_letter_template.md` — plain-language appeal/dispute letter template.
- `sample_case_walkthrough.md` — fake end-to-end walkthrough (Peepaw ER bill example).
- `appeal_timeline_reference.json` — general appeal/filing timeline reference (verify plan-specific deadlines).
- `insurance_call_log_template.json` — de-identified call/portal log template.
- `financial_assistance_501r_checklist.md` — nonprofit hospital financial assistance / 501(r) checklist.
- `denial_playbook.md` — real-world denial scenarios mapped to next steps and repo examples.
- `golden_claim_matrix.json` — golden regression matrix mapping scenarios/codes to expected fixture outcomes.

## Usage
```sh
python3 -m json.tool Health/resources/pa_reference_data.json >/dev/null && echo OK
```
