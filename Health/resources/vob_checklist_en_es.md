# Bilingual Verification of Benefits (VoB) Checklist (EN/ES)

<!--
Purpose: Resolve UNVERIFIED_CONTRACT_TERM blockers before locking appeal/IDR math.
Safety: No PHI. Do NOT log SSNs, full names, DOBs, member IDs, addresses, phone/email.
Record only: blocker_id, claim_token, representative reference/call ID, date/time, confirmed values.
-->

Mapped to `vob_prompt_key` values used by `Health/src/unknowns_ledger.py`.

| vob_prompt_key | Artifact / Domain | English (EN) prompt | Spanish (ES) prompt | Evidence to log |
|---|---|---|---|---|
| outpatient_facility_coinsurance_cap | EOC / COINSURANCE | Confirm exact outpatient hospital/facility coinsurance after deductible, whether PA SB 1071 cap rules apply, and if a separate facility fee is billed. | Confirme el porcentaje exacto de coseguro hospitalario/ambulatorio después del deducible, si aplican los topes de PA SB 1071 y si se factura una tarifa de instalación por separado. | Post-deductible %, facility vs professional split, ref # |
| ytd_deductible_and_oop_remaining | YTD_ACCUMULATOR / OOP_MAX | Request individual/family year-to-date deductible met, out-of-pocket max met, remaining balances, and pending claims affecting accumulators. | Solicite deducible individual/familiar acumulado, máximo de desembolso personal acumulado, saldos restantes y reclamos pendientes que afecten acumuladores. | Individual/family YTD & remaining cents, pending count, as-of date |
| drug_tier_and_step_therapy_status | FORMULARY / FORMULARY_TIER | Verify NDC/HCPCS formulary tier, preferred/non-preferred status, prior auth requirement, and step-therapy/quantity-limit edits. | Verifique nivel del medicamento (NDC/HCPCS), preferido/no preferido, autorización previa y terapia escalonada/límites de cantidad. | Tier, PA/ST flag, effective date, formulary ID |
| deductible_cross_accumulation_rules | EOC / DEDUCTIBLE | Ask whether medical and pharmacy deductibles cross-accumulate and whether embedded or aggregate family deductible governs this plan year. | Pregunte si deducibles médicos y de farmacia se acumulan entre sí y si rige deducible familiar integrado o agregado este año. | Cross-accumulate yes/no, embedded vs aggregate, plan year |
| copay_vs_coinsurance_pos_trigger | SBC / COPAY | Confirm whether Place of Service triggers flat copay or coinsurance, and whether copays count toward deductible or only OOP max. | Confirme si el lugar de servicio activa copago fijo o coseguro, y si copagos cuentan al deducible o solo al máximo de desembolso. | POS code, copay/coinsurance rule, accumulator target |
| prior_auth_retro_review_window | EOC / PRIOR_AUTH | Confirm if prior auth was required for billed CPT/HCPCS, whether retro review is permitted, and appeal/auth reference number. | Confirme si se requería autorización previa para CPT/HCPCS facturados, si se permite revisión retroactiva y número de referencia. | Auth required yes/no, retro window, auth/ref # |
| network_status_by_npi_and_tin | PROVIDER_NETWORK_ROSTER / IN_NETWORK_STATUS | Verify network status on date of service for rendering provider NPI and billing TIN, plus any ancillary/NSA (45 CFR 149) carve-outs. | Verifique estado en red en la fecha de servicio para NPI del proveedor y TIN de facturación, más excepciones auxiliares/NSA (45 CFR 149). | NPI/TIN status on DOS, NSA/Act 252 flag, rep ID |
| contracted_rate_or_allowable_basis | FEE_SCHEDULE / FEE_SCHEDULE | Ask whether allowed amount derives from contracted fee schedule, Medicare/MPFS reference, or UCR benchmark, and request allowance basis. | Pregunte si el monto permitido proviene de arancel contratado, referencia Medicare/MPFS o UCR, y solicite base de cálculo. | Allowance basis, repricing note, case/ref # |

## Post-call closure
- **Upgrade path:** when all HARD_BLOCK keys for a `claim_token` are confirmed, attach call reference hash to blocker record and re-run audit/fold-in so variance math unlocks deterministically.
- **Escalation:** if carrier refuses/conflicts (oral vs written), keep blocker active and log discrepancy in appeal/IDR cover sheet.
