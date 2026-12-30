"""Deterministic action metadata for CLI/UI discovery (offline, stdlib-only)."""
from __future__ import annotations

from typing import Any, Dict

SUPPORTED_LANGS = ("en", "es")

# Keep keys aligned 1:1 with wc_api.SUPPORTED_ACTIONS.
ACTION_METADATA: Dict[str, Dict[str, Dict[str, Any]]] = {
    "wc01_fee_diff": {
        "en": {"label":"Fee Schedule Diff","summary":"Compares old and new fee schedules and flags cent-level changes.","talkback":"Fee Schedule Diff. Compares old and new fee schedules and flags cent-level changes.","category":"audit","statute_refs":["42 U.S.C. § 1395w-4 (MPFS)"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Diferencia de tarifas","summary":"Compara tarifas nuevas y anteriores y marca cambios en centavos.","talkback":"Diferencia de tarifas. Compara tarifas nuevas y anteriores y marca cambios en centavos.","category":"audit","statute_refs":["42 U.S.C. § 1395w-4 (MPFS)"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "wc02_reconcile": {
        "en": {"label":"Claim Reconcile","summary":"Reconciles billed, allowed, and paid amounts to show balance differences.","talkback":"Claim Reconcile. Reconciles billed, allowed, and paid amounts to show balance differences.","category":"math","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Conciliación de reclamo","summary":"Concilia montos facturados, permitidos y pagados para mostrar diferencias.","talkback":"Conciliación de reclamo. Concilia montos facturados, permitidos y pagados para mostrar diferencias.","category":"math","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "wc03_clock": {
        "en": {"label":"Deadline Clock","summary":"Calculates appeal and limitation deadlines from service dates.","talkback":"Deadline Clock. Calculates appeal and limitation deadlines from service dates.","category":"audit","statute_refs":["42 Pa.C.S. § 5525(a)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Reloj de plazos","summary":"Calcula plazos de apelación y prescripción desde la fecha de servicio.","talkback":"Reloj de plazos. Calcula plazos de apelación y prescripción desde la fecha de servicio.","category":"audit","statute_refs":["42 Pa.C.S. § 5525(a)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "wc04_ocr_quarantine": {
        "en": {"label":"OCR Quarantine","summary":"Flags low-quality or suspicious OCR text before it enters audit flows.","talkback":"OCR Quarantine. Flags low-quality or suspicious OCR text before it enters audit flows.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Cuarentena de OCR","summary":"Marca texto OCR sospechoso o de baja calidad antes de la auditoría.","talkback":"Cuarentena de OCR. Marca texto OCR sospechoso o de baja calidad antes de la auditoría.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
    },
    "wc05_scrub": {
        "en": {"label":"PII Scrub","summary":"Redacts sensitive identifiers before export or sharing.","talkback":"PII Scrub. Redacts sensitive identifiers before export or sharing.","category":"validation","statute_refs":["HIPAA Privacy Rule"],"requires_cents":False,"unverified_term_policy":"reject"},
        "es": {"label":"Limpieza de PII","summary":"Oculta identificadores sensibles antes de exportar o compartir.","talkback":"Limpieza de PII. Oculta identificadores sensibles antes de exportar o compartir.","category":"validation","statute_refs":["HIPAA Privacy Rule"],"requires_cents":False,"unverified_term_policy":"reject"},
    },
    "wc06_oon": {
        "en": {"label":"Out-of-Network Check","summary":"Estimates out-of-network exposure and surprise-billing dispute amounts.","talkback":"Out-of-Network Check. Estimates out-of-network exposure and surprise-billing dispute amounts.","category":"math","statute_refs":["45 C.F.R. Part 149","PA Act 146","PA SB 1071"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Revisión fuera de red","summary":"Estima exposición fuera de red y montos en disputa por facturación sorpresa.","talkback":"Revisión fuera de red. Estima exposición fuera de red y montos en disputa por facturación sorpresa.","category":"math","statute_refs":["45 C.F.R. Part 149","PA Act 146","PA SB 1071"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "wc07_fap": {
        "en": {"label":"Financial Assistance Check","summary":"Checks basic financial assistance policy eligibility signals.","talkback":"Financial Assistance Check. Checks basic financial assistance policy eligibility signals.","category":"audit","statute_refs":["26 U.S.C. § 501(r)"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Asistencia financiera","summary":"Revisa señales básicas de elegibilidad para asistencia financiera.","talkback":"Asistencia financiera. Revisa señales básicas de elegibilidad para asistencia financiera.","category":"audit","statute_refs":["26 U.S.C. § 501(r)"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "wc08_chain_build": {
        "en": {"label":"Evidence Chain Build","summary":"Builds a hash chain for evidence records to detect tampering.","talkback":"Evidence Chain Build. Builds a hash chain for evidence records to detect tampering.","category":"snapshot","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Crear cadena de evidencia","summary":"Crea una cadena hash de evidencia para detectar alteraciones.","talkback":"Crear cadena de evidencia. Crea una cadena hash de evidencia para detectar alteraciones.","category":"snapshot","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
    },
    "wc08_chain_verify": {
        "en": {"label":"Evidence Chain Verify","summary":"Verifies an evidence hash chain and reports integrity status.","talkback":"Evidence Chain Verify. Verifies an evidence hash chain and reports integrity status.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Verificar cadena de evidencia","summary":"Verifica una cadena hash de evidencia e informa su integridad.","talkback":"Verificar cadena de evidencia. Verifica una cadena hash de evidencia e informa su integridad.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
    },
    "wc09_gatekeeper": {
        "en": {"label":"Language Gatekeeper","summary":"Flags unsafe or unsupported claim language before sending.","talkback":"Language Gatekeeper. Flags unsafe or unsupported claim language before sending.","category":"validation","statute_refs":["FDCPA 15 U.S.C. § 1692"],"requires_cents":False,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Control de lenguaje","summary":"Marca lenguaje inseguro o no respaldado antes de enviarlo.","talkback":"Control de lenguaje. Marca lenguaje inseguro o no respaldado antes de enviarlo.","category":"validation","statute_refs":["FDCPA 15 U.S.C. § 1692"],"requires_cents":False,"unverified_term_policy":"not_applicable"},
    },
    "wc10_replay": {
        "en": {"label":"Golden Replay","summary":"Runs deterministic replay checks to confirm outputs still match.","talkback":"Golden Replay. Runs deterministic replay checks to confirm outputs still match.","category":"snapshot","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Repetición dorada","summary":"Ejecuta pruebas deterministas para confirmar que los resultados coinciden.","talkback":"Repetición dorada. Ejecuta pruebas deterministas para confirmar que los resultados coinciden.","category":"snapshot","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
    },

    "packet_preflight": {
        "en": {"label":"Packet Preflight","summary":"Checks a dispute packet for missing fields and blocking issues.","talkback":"Packet Preflight. Checks a dispute packet for missing fields and blocking issues.","category":"validation","statute_refs":["42 Pa.C.S. § 5525(a)"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Previsión de paquete","summary":"Revisa un paquete de disputa por campos faltantes y bloqueos.","talkback":"Previsión de paquete. Revisa un paquete de disputa por campos faltantes y bloqueos.","category":"validation","statute_refs":["42 Pa.C.S. § 5525(a)"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "dispute_packet_build": {
        "en": {"label":"Build Dispute Packet","summary":"Builds a dispute packet after preflight checks pass.","talkback":"Build Dispute Packet. Builds a dispute packet after preflight checks pass.","category":"audit","statute_refs":["45 C.F.R. Part 149","FDCPA 15 U.S.C. § 1692"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Crear paquete de disputa","summary":"Crea un paquete de disputa después de pasar la previsión.","talkback":"Crear paquete de disputa. Crea un paquete de disputa después de pasar la previsión.","category":"audit","statute_refs":["45 C.F.R. Part 149","FDCPA 15 U.S.C. § 1692"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "pii_safe_export": {
        "en": {"label":"PII-Safe Export","summary":"Exports case data with sensitive identifiers removed or masked.","talkback":"PII-Safe Export. Exports case data with sensitive identifiers removed or masked.","category":"validation","statute_refs":["HIPAA Privacy Rule"],"requires_cents":False,"unverified_term_policy":"reject"},
        "es": {"label":"Exportación segura de PII","summary":"Exporta datos del caso con identificadores sensibles ocultos.","talkback":"Exportación segura de PII. Exporta datos del caso con identificadores sensibles ocultos.","category":"validation","statute_refs":["HIPAA Privacy Rule"],"requires_cents":False,"unverified_term_policy":"reject"},
    },
    "deadline_evidence_binder": {
        "en": {"label":"Deadline Evidence Binder","summary":"Links deadlines to the evidence needed before each due date.","talkback":"Deadline Evidence Binder. Links deadlines to the evidence needed before each due date.","category":"audit","statute_refs":["42 Pa.C.S. § 5525(a)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Vincular evidencia y plazos","summary":"Vincula plazos con la evidencia necesaria antes de cada fecha.","talkback":"Vincular evidencia y plazos. Vincula plazos con la evidencia necesaria antes de cada fecha.","category":"audit","statute_refs":["42 Pa.C.S. § 5525(a)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "fee_pack_impact": {
        "en": {"label":"Fee Pack Impact","summary":"Calculates how a fee-pack change affects case dollar amounts.","talkback":"Fee Pack Impact. Calculates how a fee-pack change affects case dollar amounts.","category":"math","statute_refs":["42 U.S.C. § 1395w-4 (MPFS)"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Impacto de paquete de tarifas","summary":"Calcula cómo un cambio de tarifas afecta montos del caso.","talkback":"Impacto de paquete de tarifas. Calcula cómo un cambio de tarifas afecta montos del caso.","category":"math","statute_refs":["42 U.S.C. § 1395w-4 (MPFS)"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "ocr_handoff_queue": {
        "en": {"label":"OCR Handoff Queue","summary":"Queues OCR items that need human review before use.","talkback":"OCR Handoff Queue. Queues OCR items that need human review before use.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Cola de revisión OCR","summary":"Pone en cola elementos OCR que necesitan revisión humana.","talkback":"Cola de revisión OCR. Pone en cola elementos OCR que necesitan revisión humana.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
    },
    "appeal_language_lint": {
        "en": {"label":"Appeal Language Lint","summary":"Checks appeal text for risky language and missing citations.","talkback":"Appeal Language Lint. Checks appeal text for risky language and missing citations.","category":"validation","statute_refs":["FDCPA 15 U.S.C. § 1692"],"requires_cents":False,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Revisión de lenguaje de apelación","summary":"Revisa texto de apelación por lenguaje riesgoso o citas faltantes.","talkback":"Revisión de lenguaje de apelación. Revisa texto de apelación por lenguaje riesgoso o citas faltantes.","category":"validation","statute_refs":["FDCPA 15 U.S.C. § 1692"],"requires_cents":False,"unverified_term_policy":"not_applicable"},
    },
    "pattern_risk_alerts": {
        "en": {"label":"Pattern Risk Alerts","summary":"Flags billing patterns that may need closer review.","talkback":"Pattern Risk Alerts. Flags billing patterns that may need closer review.","category":"audit","statute_refs":["45 C.F.R. Part 149"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Alertas de patrones","summary":"Marca patrones de facturación que pueden requerir revisión.","talkback":"Alertas de patrones. Marca patrones de facturación que pueden requerir revisión.","category":"audit","statute_refs":["45 C.F.R. Part 149"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "evidence_audit_trail": {
        "en": {"label":"Evidence Audit Trail","summary":"Records evidence actions in a verifiable audit trail.","talkback":"Evidence Audit Trail. Records evidence actions in a verifiable audit trail.","category":"snapshot","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Registro de evidencia","summary":"Registra acciones de evidencia en una pista verificable.","talkback":"Registro de evidencia. Registra acciones de evidencia en una pista verificable.","category":"snapshot","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
    },
    "case_replay_pack": {
        "en": {"label":"Case Replay Pack","summary":"Builds a replay pack for a case with deterministic outputs.","talkback":"Case Replay Pack. Builds a replay pack for a case with deterministic outputs.","category":"snapshot","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Paquete de repetición","summary":"Crea un paquete de repetición del caso con resultados deterministas.","talkback":"Paquete de repetición. Crea un paquete de repetición del caso con resultados deterministas.","category":"snapshot","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
    },
    "fixture_rule_drift_matrix": {
        "en": {"label":"Fixture Drift Matrix","summary":"Compares expected and actual rule results to show drift.","talkback":"Fixture Drift Matrix. Compares expected and actual rule results to show drift.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Matriz de deriva","summary":"Compara resultados esperados y reales para mostrar deriva.","talkback":"Matriz de deriva. Compara resultados esperados y reales para mostrar deriva.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
    },
    "preflight_policy": {
        "en": {"label":"Preflight Policy","summary":"Applies block or warn policy to preflight findings.","talkback":"Preflight Policy. Applies block or warn policy to preflight findings.","category":"validation","statute_refs":["42 Pa.C.S. § 5525(a)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Política de previsión","summary":"Aplica política de bloqueo o aviso a hallazgos de previsión.","talkback":"Política de previsión. Aplica política de bloqueo o aviso a hallazgos de previsión.","category":"validation","statute_refs":["42 Pa.C.S. § 5525(a)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "redaction_proof_verify": {
        "en": {"label":"Redaction Proof Verify","summary":"Verifies exported files are redacted and hashes match.","talkback":"Redaction Proof Verify. Verifies exported files are redacted and hashes match.","category":"validation","statute_refs":["HIPAA Privacy Rule"],"requires_cents":False,"unverified_term_policy":"reject"},
        "es": {"label":"Verificar prueba de redacción","summary":"Verifica que exportaciones estén redactadas y los hashes coincidan.","talkback":"Verificar prueba de redacción. Verifica que exportaciones estén redactadas y los hashes coincidan.","category":"validation","statute_refs":["HIPAA Privacy Rule"],"requires_cents":False,"unverified_term_policy":"reject"},
    },
    "evidence_completeness_scorecard": {
        "en": {"label":"Evidence Scorecard","summary":"Scores missing evidence and urgency for a claim.","talkback":"Evidence Scorecard. Scores missing evidence and urgency for a claim.","category":"audit","statute_refs":["42 Pa.C.S. § 5525(a)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Tarjeta de evidencia","summary":"Puntúa evidencia faltante y urgencia para un reclamo.","talkback":"Tarjeta de evidencia. Puntúa evidencia faltante y urgencia para un reclamo.","category":"audit","statute_refs":["42 Pa.C.S. § 5525(a)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "oon_dispute_explainer": {
        "en": {"label":"OON Dispute Explainer","summary":"Explains out-of-network dispute math in plain language.","talkback":"Out-of-network dispute explainer. Explains out-of-network dispute math in plain language.","category":"math","statute_refs":["45 C.F.R. Part 149","PA Act 146"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Explicador de disputa fuera de red","summary":"Explica en lenguaje simple el cálculo de disputa fuera de red.","talkback":"Explicador de disputa fuera de red. Explica en lenguaje simple el cálculo de disputa fuera de red.","category":"math","statute_refs":["45 C.F.R. Part 149","PA Act 146"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "tolling_scenario_simulator": {
        "en": {"label":"Tolling Scenario Simulator","summary":"Compares deadline outcomes under different tolling scenarios.","talkback":"Tolling Scenario Simulator. Compares deadline outcomes under different tolling scenarios.","category":"audit","statute_refs":["42 Pa.C.S. § 5525(a)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Simulador de plazos","summary":"Compara resultados de plazos con distintos escenarios de suspensión.","talkback":"Simulador de plazos. Compara resultados de plazos con distintos escenarios de suspensión.","category":"audit","statute_refs":["42 Pa.C.S. § 5525(a)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "fee_pack_regression_guard": {
        "en": {"label":"Fee Pack Regression Guard","summary":"Checks fee-pack updates against cases for unexpected cent shifts.","talkback":"Fee Pack Regression Guard. Checks fee-pack updates against cases for unexpected cent shifts.","category":"math","statute_refs":["42 U.S.C. § 1395w-4 (MPFS)"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Guardia de regresión de tarifas","summary":"Revisa actualizaciones de tarifas por cambios inesperados en centavos.","talkback":"Guardia de regresión de tarifas. Revisa actualizaciones de tarifas por cambios inesperados en centavos.","category":"math","statute_refs":["42 U.S.C. § 1395w-4 (MPFS)"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "bilingual_appeal_pack": {
        "en": {"label":"Bilingual Appeal Pack","summary":"Builds a plain-language appeal pack with English and Spanish text.","talkback":"Bilingual Appeal Pack. Builds a plain-language appeal pack with English and Spanish text.","category":"audit","statute_refs":["FDCPA 15 U.S.C. § 1692"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Paquete de apelación bilingüe","summary":"Crea un paquete de apelación en lenguaje simple en inglés y español.","talkback":"Paquete de apelación bilingüe. Crea un paquete de apelación en lenguaje simple en inglés y español.","category":"audit","statute_refs":["FDCPA 15 U.S.C. § 1692"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "audit_trail_timeline_merge": {
        "en": {"label":"Timeline Merge","summary":"Merges claim events and evidence checkpoints into one timeline.","talkback":"Timeline Merge. Merges claim events and evidence checkpoints into one timeline.","category":"snapshot","statute_refs":["42 Pa.C.S. § 5525(a)"],"requires_cents":False,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Unir cronología","summary":"Une eventos del reclamo y puntos de evidencia en una cronología.","talkback":"Unir cronología. Une eventos del reclamo y puntos de evidencia en una cronología.","category":"snapshot","statute_refs":["42 Pa.C.S. § 5525(a)"],"requires_cents":False,"unverified_term_policy":"not_applicable"},
    },
    "wildcard_contract_snapshot": {
        "en": {"label":"Contract Snapshot","summary":"Creates a deterministic snapshot of actions, fixtures, and replay status.","talkback":"Contract Snapshot. Creates a deterministic snapshot of actions, fixtures, and replay status.","category":"snapshot","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Instantánea de contrato","summary":"Crea una instantánea determinista de acciones, fixtures y repetición.","talkback":"Instantánea de contrato. Crea una instantánea determinista de acciones, fixtures y repetición.","category":"snapshot","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
    },
    "bridge_pii_redact": {
        "en": {"label":"PII Redact Bridge","summary":"Bridges case data into the PII redaction workflow.","talkback":"PII Redact Bridge. Bridges case data into the PII redaction workflow.","category":"bridge","statute_refs":["HIPAA Privacy Rule"],"requires_cents":False,"unverified_term_policy":"reject"},
        "es": {"label":"Puente de redacción PII","summary":"Conecta datos del caso al flujo de redacción de PII.","talkback":"Puente de redacción PII. Conecta datos del caso al flujo de redacción de PII.","category":"bridge","statute_refs":["HIPAA Privacy Rule"],"requires_cents":False,"unverified_term_policy":"reject"},
    },
    "bridge_sol_clock": {
        "en": {"label":"Deadline Clock Bridge","summary":"Bridges claim data into statute-of-limitations clock checks.","talkback":"Deadline Clock Bridge. Bridges claim data into statute-of-limitations clock checks.","category":"bridge","statute_refs":["42 Pa.C.S. § 5525(a)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Puente de reloj legal","summary":"Conecta datos del reclamo al cálculo de plazos legales.","talkback":"Puente de reloj legal. Conecta datos del reclamo al cálculo de plazos legales.","category":"bridge","statute_refs":["42 Pa.C.S. § 5525(a)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "bridge_timeline": {
        "en": {"label":"Timeline Bridge","summary":"Bridges claim data into the timeline view.","talkback":"Timeline Bridge. Bridges claim data into the timeline view.","category":"bridge","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Puente de cronología","summary":"Conecta datos del reclamo a la vista de cronología.","talkback":"Puente de cronología. Conecta datos del reclamo a la vista de cronología.","category":"bridge","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
    },
    "bridge_cost_variance": {
        "en": {"label":"Cost Variance Bridge","summary":"Bridges amounts into a cost-variance summary.","talkback":"Cost Variance Bridge. Bridges amounts into a cost-variance summary.","category":"bridge","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Puente de variación de costos","summary":"Conecta montos a un resumen de variación de costos.","talkback":"Puente de variación de costos. Conecta montos a un resumen de variación de costos.","category":"bridge","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "bridge_deadline_copilot": {
        "en": {"label":"Deadline Copilot Bridge","summary":"Bridges claim deadlines into the deadline copilot.","talkback":"Deadline Copilot Bridge. Bridges claim deadlines into the deadline copilot.","category":"bridge","statute_refs":["42 Pa.C.S. § 5525(a)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Puente de copiloto de plazos","summary":"Conecta plazos del reclamo al copiloto de plazos.","talkback":"Puente de copiloto de plazos. Conecta plazos del reclamo al copiloto de plazos.","category":"bridge","statute_refs":["42 Pa.C.S. § 5525(a)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "bridge_evidence_integrity": {
        "en": {"label":"Evidence Integrity Bridge","summary":"Bridges evidence data into integrity verification.","talkback":"Evidence Integrity Bridge. Bridges evidence data into integrity verification.","category":"bridge","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Puente de integridad de evidencia","summary":"Conecta datos de evidencia a la verificación de integridad.","talkback":"Puente de integridad de evidencia. Conecta datos de evidencia a la verificación de integridad.","category":"bridge","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
    },
    "bridge_evidence_chain": {
        "en": {"label":"Evidence Chain Bridge","summary":"Bridges evidence items into hash-chain build and verify.","talkback":"Evidence Chain Bridge. Bridges evidence items into hash-chain build and verify.","category":"bridge","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Puente de cadena de evidencia","summary":"Conecta evidencia a creación y verificación de cadena hash.","talkback":"Puente de cadena de evidencia. Conecta evidencia a creación y verificación de cadena hash.","category":"bridge","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
    },
    "to_cents": {
        "en": {"label":"Exact Cent Converter","summary":"Converts a dollar amount into exact integer cents.","talkback":"Exact Cent Converter. Converts a dollar amount into exact integer cents.","category":"math","statute_refs":[],"requires_cents":True,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Convertidor a centavos","summary":"Convierte un monto en dólares a centavos enteros exactos.","talkback":"Convertidor a centavos. Convierte un monto en dólares a centavos enteros exactos.","category":"math","statute_refs":[],"requires_cents":True,"unverified_term_policy":"not_applicable"},
    },
    "pipeline_export": {
        "en": {"label":"Pipeline Export","summary":"Exports a pipeline run into a deterministic artifact bundle.","talkback":"Pipeline Export. Exports a pipeline run into a deterministic artifact bundle.","category":"snapshot","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Exportar pipeline","summary":"Exporta una ejecución del pipeline en un paquete determinista.","talkback":"Exportar pipeline. Exporta una ejecución del pipeline en un paquete determinista.","category":"snapshot","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
    },
    "golden_drift_sentinel": {
        "en": {"label":"Golden Drift Sentinel","summary":"Compares current outputs to golden vectors and reports drift.","talkback":"Golden Drift Sentinel. Compares current outputs to golden vectors and reports drift.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Centinela de deriva","summary":"Compara salidas actuales con vectores dorados e informa deriva.","talkback":"Centinela de deriva. Compara salidas actuales con vectores dorados e informa deriva.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
    },
    "disclosure_preflight": {
        "en": {"label":"Disclosure Preflight","summary":"Checks text for PII, k-anonymity, and unsafe wording before export.","talkback":"Disclosure Preflight. Checks text for PII, k-anonymity, and unsafe wording before export.","category":"validation","statute_refs":["HIPAA Privacy Rule","FDCPA 15 U.S.C. § 1692"],"requires_cents":False,"unverified_term_policy":"reject"},
        "es": {"label":"Previsión de divulgación","summary":"Revisa texto por PII, k-anonimato y lenguaje inseguro antes de exportar.","talkback":"Previsión de divulgación. Revisa texto por PII, k-anonimato y lenguaje inseguro antes de exportar.","category":"validation","statute_refs":["HIPAA Privacy Rule","FDCPA 15 U.S.C. § 1692"],"requires_cents":False,"unverified_term_policy":"reject"},
    },
    "statute_window_delta": {
        "en": {"label":"Statute Window Delta","summary":"Calculates deterministic days remaining before a statute or appeal window expires.","talkback":"Statute Window Delta. Calculates deterministic days remaining before a statute or appeal window expires.","category":"audit","statute_refs":["42 Pa.C.S. § 5525(a)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Delta de plazo legal","summary":"Calcula días deterministas restantes antes de que venza un plazo legal o de apelación.","talkback":"Delta de plazo legal. Calcula días deterministas restantes antes de que venza un plazo legal o de apelación.","category":"audit","statute_refs":["42 Pa.C.S. § 5525(a)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "pack_diff_oracle": {
        "en": {"label":"Pack Diff Oracle","summary":"Diffs fee or rate packs and reports deterministic cent-level changes.","talkback":"Pack Diff Oracle. Diffs fee or rate packs and reports deterministic cent-level changes.","category":"audit","statute_refs":["42 U.S.C. § 1395w-4 (MPFS)"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Oráculo de diferencias de paquetes","summary":"Compara paquetes de tarifas y reporta cambios deterministas en centavos.","talkback":"Oráculo de diferencias de paquetes. Compara paquetes de tarifas y reporta cambios deterministas en centavos.","category":"audit","statute_refs":["42 U.S.C. § 1395w-4 (MPFS)"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "reconciliation_graph": {
        "en": {"label":"Reconciliation Graph","summary":"Builds a line-level claim/EOB reconciliation graph and flags mismatches.","talkback":"Reconciliation Graph. Builds a line-level claim and EOB reconciliation graph and flags mismatches.","category":"math","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Gráfico de conciliación","summary":"Crea un gráfico de conciliación de reclamo/EOB y marca discrepancias.","talkback":"Gráfico de conciliación. Crea un gráfico de conciliación de reclamo y EOB y marca discrepancias.","category":"math","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "tolling_scenario_matrix": {
        "en": {"label":"Tolling Scenario Matrix","summary":"Compares deadline outcomes across tolling and window scenarios.","talkback":"Tolling Scenario Matrix. Compares deadline outcomes across tolling and window scenarios.","category":"audit","statute_refs":["42 Pa.C.S. § 5525(a)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Matriz de escenarios de plazos","summary":"Compara resultados de plazos en distintos escenarios de suspensión.","talkback":"Matriz de escenarios de plazos. Compara resultados de plazos en distintos escenarios de suspensión.","category":"audit","statute_refs":["42 Pa.C.S. § 5525(a)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "table_span_normalizer": {
        "en": {"label":"Table Span Normalizer","summary":"Normalizes HTML tables with rowspan/colspan into a rectangular grid.","talkback":"Table Span Normalizer. Normalizes HTML tables with rowspan and colspan into a rectangular grid.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Normalizador de tablas","summary":"Normaliza tablas HTML con rowspan/colspan en una cuadrícula rectangular.","talkback":"Normalizador de tablas. Normaliza tablas HTML con rowspan y colspan en una cuadrícula rectangular.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
    },
    "appeal_packet_compiler": {
        "en": {"label":"Appeal Packet Compiler","summary":"Builds a deterministic bilingual-ready appeal packet with exhibit hashes.","talkback":"Appeal Packet Compiler. Builds a deterministic bilingual-ready appeal packet with exhibit hashes.","category":"audit","statute_refs":["45 C.F.R. Part 149","PA Act 146"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Compilador de paquete de apelación","summary":"Crea un paquete de apelación determinista con hashes de anexos.","talkback":"Compilador de paquete de apelación. Crea un paquete de apelación determinista con hashes de anexos.","category":"audit","statute_refs":["45 C.F.R. Part 149","PA Act 146"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "release_bundle_gate": {
        "en": {"label":"Release Bundle Gate","summary":"Verifies manifest file digests for a release or evidence bundle.","talkback":"Release Bundle Gate. Verifies manifest file digests for a release or evidence bundle.","category":"snapshot","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Puerta de paquete de versión","summary":"Verifica hashes de manifiesto para un paquete de versión o evidencia.","talkback":"Puerta de paquete de versión. Verifica hashes de manifiesto para un paquete de versión o evidencia.","category":"snapshot","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
    },
    "reading_mode": {
        "en": {"label":"Reading Mode","summary":"Formats text into short, accessible lines for easier reading.","talkback":"Reading Mode. Formats text into short, accessible lines for easier reading.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Modo de lectura","summary":"Formatea texto en líneas cortas y accesibles para facilitar la lectura.","talkback":"Modo de lectura. Formatea texto en líneas cortas y accesibles para facilitar la lectura.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
    },
    "proof_bundle": {
        "en": {"label":"Proof Bundle","summary":"Creates a verification bundle (manifest + contract snapshot) to prove files were not changed.","talkback":"Proof Bundle. Creates a verification bundle to prove files were not changed.","category":"snapshot","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Paquete de prueba","summary":"Crea un paquete de verificación (manifiesto + snapshot de contrato) para demostrar que no hubo cambios.","talkback":"Paquete de prueba. Crea un paquete de verificación para demostrar que no hubo cambios.","category":"snapshot","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
    },
    "contradiction_detector": {
        "en": {"label":"Contradiction Check","summary":"Finds mismatches between claim and EOB lines (codes, dates, amounts) and math that does not add up.","talkback":"Contradiction Check. Finds mismatches between claim and EOB lines and math that does not add up.","category":"math","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Revisión de contradicciones","summary":"Encuentra diferencias entre líneas del reclamo y EOB (códigos, fechas, montos) y cálculos que no cuadran.","talkback":"Revisión de contradicciones. Encuentra diferencias entre reclamo y EOB y cálculos que no cuadran.","category":"math","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "packet_export_gate": {
        "en": {"label":"Export Safety Check","summary":"Blocks export when packet data is incomplete or privacy/disclosure checks fail.","talkback":"Export Safety Check. Blocks export when packet data is incomplete or privacy checks fail.","category":"validation","statute_refs":["HIPAA Privacy Rule","45 C.F.R. Part 149"],"requires_cents":False,"unverified_term_policy":"reject"},
        "es": {"label":"Control de seguridad de exportación","summary":"Bloquea la exportación si faltan datos del paquete o fallan controles de privacidad/divulgación.","talkback":"Control de seguridad de exportación. Bloquea la exportación si faltan datos o fallan controles de privacidad.","category":"validation","statute_refs":["HIPAA Privacy Rule","45 C.F.R. Part 149"],"requires_cents":False,"unverified_term_policy":"reject"},
    },
    "provenance_completeness_gate": {
        "en": {"label":"Provenance Completeness Gate","summary":"Fail-closed check that unverified contract terms have reason keys and valid provenance.","talkback":"Provenance Completeness Gate. Fail-closed check that unverified contract terms have reason keys and valid provenance.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"reject"},
        "es": {"label":"Puerta de completitud de procedencia","summary":"Verificación fail-closed de que términos no verificados tengan reason_key y procedencia válida.","talkback":"Puerta de completitud de procedencia. Verificación fail-closed de que términos no verificados tengan reason key y procedencia válida.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"reject"},
    },
    "telemetry_export_gate": {
        "en": {"label":"Telemetry Export Gate","summary":"Fail-closed public export gate requiring cohort size and disclosure safety.","talkback":"Telemetry Export Gate. Fail-closed public export gate requiring cohort size and disclosure safety.","category":"validation","statute_refs":["HIPAA Privacy Rule"],"requires_cents":False,"unverified_term_policy":"reject"},
        "es": {"label":"Puerta de exportación de telemetría","summary":"Puerta fail-closed para exportación pública que exige tamaño de cohorte y seguridad de divulgación.","talkback":"Puerta de exportación de telemetría. Puerta fail-closed para exportación pública que exige tamaño de cohorte y seguridad de divulgación.","category":"validation","statute_refs":["HIPAA Privacy Rule"],"requires_cents":False,"unverified_term_policy":"reject"},
    },
    "rule_effective_window": {
        "en": {"label":"Rule Effective Window","summary":"Checks whether a rule/citation applies on a given as-of date.","talkback":"Rule Effective Window. Checks whether a rule or citation applies on a given as-of date.","category":"audit","statute_refs":[],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Ventana de vigencia de regla","summary":"Verifica si una regla/cita aplica en una fecha determinada.","talkback":"Ventana de vigencia de regla. Verifica si una regla o cita aplica en una fecha determinada.","category":"audit","statute_refs":[],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "statutory_window": {
        "en": {"label":"Statutory Window","summary":"Evaluates effective-date activity and SOL deadline for a statute window.","talkback":"Statutory Window. Evaluates effective-date activity and SOL deadline for a statute window.","category":"audit","statute_refs":["42 Pa.C.S. § 5525(a)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Ventana estatutaria","summary":"Evalúa vigencia por fecha efectiva y plazo de prescripción para una norma.","talkback":"Ventana estatutaria. Evalúa vigencia por fecha efectiva y plazo de prescripción para una norma.","category":"audit","statute_refs":["42 Pa.C.S. § 5525(a)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "vob_term_partition": {
        "en": {"label":"VoB Term Partition","summary":"Separates verified vs unverified contract terms and fails closed on missing citations.","talkback":"VoB Term Partition. Separates verified versus unverified contract terms and fails closed on missing citations.","category":"validation","statute_refs":[],"requires_cents":True,"unverified_term_policy":"reject"},
        "es": {"label":"Partición de términos VoB","summary":"Separa términos verificados y no verificados y falla si faltan citas.","talkback":"Partición de términos VoB. Separa términos verificados y no verificados y falla si faltan citas.","category":"validation","statute_refs":[],"requires_cents":True,"unverified_term_policy":"reject"},
    },
    "hmac_scrub": {
        "en": {"label":"HMAC Scrub","summary":"Pseudonymizes identifiers with HMAC-SHA256 or suppresses small cohorts.","talkback":"HMAC Scrub. Pseudonymizes identifiers with HMAC SHA 256 or suppresses small cohorts.","category":"validation","statute_refs":["HIPAA Privacy Rule"],"requires_cents":False,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Limpieza HMAC","summary":"Seudonimiza identificadores con HMAC-SHA256 o suprime cohortes pequeñas.","talkback":"Limpieza HMAC. Seudonimiza identificadores con HMAC SHA 256 o suprime cohortes pequeñas.","category":"validation","statute_refs":["HIPAA Privacy Rule"],"requires_cents":False,"unverified_term_policy":"not_applicable"},
    },
    "dispute_letter_compose": {
        "en": {"label":"Dispute Letter Compose","summary":"Fail-closed JSONL VoB composer; withholds final demand when unverified terms exist.","talkback":"Dispute Letter Compose. Fail-closed JSONL VoB composer; withholds final demand when unverified terms exist.","category":"audit","statute_refs":["45 C.F.R. Part 149"],"requires_cents":True,"unverified_term_policy":"reject"},
        "es": {"label":"Componer carta de disputa","summary":"Compositor JSONL VoB fail-closed; retiene demanda final si hay términos no verificados.","talkback":"Componer carta de disputa. Compositor JSONL VoB fail-closed; retiene demanda final si hay términos no verificados.","category":"audit","statute_refs":["45 C.F.R. Part 149"],"requires_cents":True,"unverified_term_policy":"reject"},
    },
    "case_next_steps": {
        "en": {"label":"Case Next Steps","summary":"Builds a plain-language checklist of next steps (informational, not legal advice).","talkback":"Case Next Steps. Builds a plain-language checklist of next steps. Informational, not legal advice.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Próximos pasos del caso","summary":"Crea una lista clara de próximos pasos (informativa, no asesoría legal).","talkback":"Próximos pasos del caso. Crea una lista clara de próximos pasos. Informativa, no asesoría legal.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
    },
    "direct_pay_benchmark": {
        "en": {"label":"Direct-Pay Benchmark","summary":"Compares a hospital bill to posted/state benchmark prices and flags lines over the threshold (informational).","talkback":"Direct-Pay Benchmark. Compares a hospital bill to posted or state benchmark prices and flags lines over the threshold. Informational.","category":"math","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Referencia de pago directo","summary":"Compara una factura hospitalaria con precios publicados/estatales y marca líneas sobre el umbral (informativo).","talkback":"Referencia de pago directo. Compara una factura hospitalaria con precios publicados o estatales y marca líneas sobre el umbral. Informativo.","category":"math","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "direct_pay_dispute_draft": {
        "en": {"label":"Direct-Pay Dispute Draft","summary":"Builds a benchmark audit plus a fail-closed dispute-letter skeleton and next steps (informational).","talkback":"Direct-Pay Dispute Draft. Builds a benchmark audit plus a fail-closed dispute letter skeleton and next steps. Informational.","category":"audit","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Borrador de disputa de pago directo","summary":"Crea una auditoría de referencia más un borrador fail-closed de carta de disputa y próximos pasos (informativo).","talkback":"Borrador de disputa de pago directo. Crea una auditoría de referencia más un borrador fail-closed de carta de disputa y próximos pasos. Informativo.","category":"audit","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "direct_pay_vs_oon_diff": {
        "en": {"label":"Direct-Pay vs OON/NSA Compare","summary":"Side-by-side direct-pay benchmark audit and OON/NSA exposure estimate with offer tiers (informational).","talkback":"Direct-Pay versus OON NSA Compare. Side-by-side direct-pay benchmark audit and OON NSA exposure estimate with offer tiers. Informational.","category":"math","statute_refs":["45 C.F.R. Part 149"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Comparar pago directo vs OON/NSA","summary":"Comparación lado a lado de auditoría de pago directo y estimación de exposición OON/NSA con niveles de oferta (informativo).","talkback":"Comparar pago directo versus OON NSA. Comparación lado a lado de auditoría de pago directo y estimación de exposición OON NSA con niveles de oferta. Informativo.","category":"math","statute_refs":["45 C.F.R. Part 149"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "counter_offer_matrix": {
        "en": {"label":"Counter-Offer Matrix","summary":"Deterministic offer ladder from billed/posted/median/benchmark cents (informational).","talkback":"Counter-Offer Matrix. Deterministic offer ladder from billed and benchmark cents. Informational.","category":"math","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Matriz de contraoferta","summary":"Escala determinista de ofertas con centavos facturados/publicados/mediana/referencia (informativo).","talkback":"Matriz de contraoferta. Escala determinista de ofertas en centavos. Informativo.","category":"math","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "coding_overlay_check": {
        "en": {"label":"Coding Overlay Check","summary":"Local sanity checks for duplicate lines, missing codes, and modifier-review hints (informational).","talkback":"Coding Overlay Check. Local sanity checks for duplicate lines, missing codes, and modifier-review hints. Informational.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Revisión de codificación","summary":"Revisiones locales de líneas duplicadas, códigos faltantes y modificadores (informativo).","talkback":"Revisión de codificación. Revisiones locales de duplicados, códigos faltantes y modificadores. Informativo.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "duplicate_line_detector": {
        "en": {"label":"Duplicate Line Detector","summary":"Deterministic duplicate/overlap and suspicious-units detector for itemized bill lines (informational).","talkback":"Duplicate Line Detector. Flags duplicate lines and suspicious units for human review. Informational.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Detector de líneas duplicadas","summary":"Detector determinista de líneas duplicadas/superpuestas y unidades sospechosas en facturas detalladas (informativo).","talkback":"Detector de líneas duplicadas. Marca líneas duplicadas y unidades sospechosas para revisión humana. Informativo.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
    },
    "episode_rollup": {
        "en": {"label":"Episode Rollup","summary":"Deterministic rollup of split itemized bills into episode/provider totals in integer cents (informational).","talkback":"Episode Rollup. Deterministic rollup of split itemized bills into episode and provider totals. Informational.","category":"math","statute_refs":[],"requires_cents":True,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Resumen de episodio","summary":"Resumen determinista de facturas detalladas divididas en totales por episodio/proveedor en centavos enteros (informativo).","talkback":"Resumen de episodio. Resumen determinista de facturas divididas en totales por episodio y proveedor. Informativo.","category":"math","statute_refs":[],"requires_cents":True,"unverified_term_policy":"not_applicable"},
    },
    "pa_fap_escalation": {
        "en": {"label":"PA FAP Escalation","summary":"Deterministic 2026 FPL/FAP preflight and PA/CMS dispute escalation routing (informational; verify current policy/law).","talkback":"PA FAP Escalation. Deterministic 2026 FPL and FAP preflight with Pennsylvania and CMS escalation routing. Informational; verify current policy and law.","category":"validation","statute_refs":["IRC 501(r)","45 C.F.R. Part 149","PA Act 55","PA Act 252-2023"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Escalación FAP de PA","summary":"Prevalidación determinista de FPL/FAP 2026 y ruta de escalación de disputas en PA/CMS (informativo; verifique política/ley vigente).","talkback":"Escalación FAP de PA. Prevalidación determinista de FPL y FAP 2026 con ruta de escalación en Pensilvania y CMS. Informativo; verifique la política y la ley vigentes.","category":"validation","statute_refs":["IRC 501(r)","45 C.F.R. Part 149","PA Act 55","PA Act 252-2023"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "shadow_eob_reprice": {
        "en": {"label":"Shadow EOB Reprice","summary":"Deterministic multi-benchmark repricing cascade in integer cents/basis points (informational).","talkback":"Shadow EOB Reprice. Deterministic multi-benchmark repricing cascade in integer cents and basis points. Informational.","category":"math","statute_refs":["45 C.F.R. Part 180"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Reprecio EOB sombra","summary":"Cascada determinista de reprecio con múltiples referencias en centavos enteros/puntos base (informativo).","talkback":"Reprecio EOB sombra. Cascada determinista de reprecio con múltiples referencias en centavos enteros y puntos base. Informativo.","category":"math","statute_refs":["45 C.F.R. Part 180"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "dispute_preflight_gate": {
        "en": {"label":"Dispute Preflight Gate","summary":"Fail-closed preflight combining benchmark provenance and disclosure checks before compiling a dispute.","talkback":"Dispute Preflight Gate. Fail-closed preflight combining benchmark provenance and disclosure checks before compiling a dispute.","category":"validation","statute_refs":["HIPAA Privacy Rule"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Prevalidación de disputa","summary":"Prevalidación fail-closed que combina procedencia de referencia y controles de divulgación antes de compilar una disputa.","talkback":"Prevalidación de disputa. Prevalidación fail-closed antes de compilar una disputa.","category":"validation","statute_refs":["HIPAA Privacy Rule"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "direct_pay_audit_pack": {
        "en": {"label":"Direct-Pay Audit Pack","summary":"One-call direct-pay audit: benchmark, coding sanity, preflight gate, and next steps (informational).","talkback":"Direct-Pay Audit Pack. One-call direct-pay audit with benchmark, coding sanity, preflight gate, and next steps. Informational.","category":"audit","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Paquete de auditoría de pago directo","summary":"Auditoría de pago directo en una llamada: referencia, codificación, prevalidación y próximos pasos (informativo).","talkback":"Paquete de auditoría de pago directo. Auditoría en una llamada con referencia, codificación, prevalidación y próximos pasos. Informativo.","category":"audit","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "cash_rate_snapshot_diff": {
        "en": {"label":"Cash Rate Snapshot Diff","summary":"Compares billed lines to a posted-cash snapshot and flags over-threshold lines (informational).","talkback":"Cash Rate Snapshot Diff. Compares billed lines to a posted cash snapshot and flags over-threshold lines. Informational.","category":"math","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Diferencia de tarifas en efectivo","summary":"Compara líneas facturadas con una captura de precios en efectivo publicados y marca líneas sobre el umbral (informativo).","talkback":"Diferencia de tarifas en efectivo. Compara líneas facturadas con precios en efectivo publicados y marca sobre el umbral. Informativo.","category":"math","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "reference_ceiling": {
        "en": {"label":"Reference Ceiling","summary":"Computes lowest defensible ceiling from posted-cash/state-median/Medicare references (informational).","talkback":"Reference Ceiling. Computes lowest defensible ceiling from reference packs. Informational.","category":"math","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Techo de referencia","summary":"Calcula el techo de referencia más bajo con precios publicados/mediana/Medicare (informativo).","talkback":"Techo de referencia. Calcula el techo de referencia más bajo. Informativo.","category":"math","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "itemized_bill_completeness": {
        "en": {"label":"Itemized Bill Completeness","summary":"Fail-closed check for missing itemized-bill fields before dispute (informational).","talkback":"Itemized Bill Completeness. Fail-closed check for missing itemized bill fields. Informational.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Completitud de factura detallada","summary":"Revisión fail-closed de campos faltantes en factura detallada antes de disputar (informativo).","talkback":"Completitud de factura detallada. Revisión fail-closed de campos faltantes. Informativo.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "itemized_bill_gate": {
        "en": {"label":"Itemized Bill Gate","summary":"Fail-closed gate blocking dispute compile until itemized bill is complete; emits demand/hold template (informational).","talkback":"Itemized Bill Gate. Blocks dispute compile until itemized bill is complete and emits a demand and hold template. Informational.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Puerta de factura detallada","summary":"Puerta fail-closed que bloquea la disputa hasta completar la factura detallada; emite plantilla de solicitud/pausa (informativo).","talkback":"Puerta de factura detallada. Bloquea la disputa hasta completar la factura detallada y emite una plantilla de solicitud y pausa. Informativo.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "counter_offer_outcome_simulator": {
        "en": {"label":"Counter-Offer Outcome Simulator","summary":"Deterministic worksheet of pay/offer options and savings in cents (informational).","talkback":"Counter-Offer Outcome Simulator. Deterministic worksheet of pay options and savings in cents. Informational.","category":"math","statute_refs":[],"requires_cents":True,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Simulador de contraofertas","summary":"Hoja determinista de opciones de pago y ahorro en centavos (informativo).","talkback":"Simulador de contraofertas. Hoja determinista de opciones de pago y ahorro en centavos. Informativo.","category":"math","statute_refs":[],"requires_cents":True,"unverified_term_policy":"not_applicable"},
    },
    "fap_eligibility_preflight": {
        "en": {"label":"FAP Eligibility Preflight","summary":"Evidence-only financial assistance/charity-care preflight checklist (informational).","talkback":"FAP Eligibility Preflight. Evidence-only financial assistance preflight checklist. Informational.","category":"validation","statute_refs":["IRC 501(r)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Prevalidación de asistencia financiera","summary":"Lista de verificación de asistencia financiera/charity care basada en evidencia (informativo).","talkback":"Prevalidación de asistencia financiera. Lista basada en evidencia. Informativo.","category":"validation","statute_refs":["IRC 501(r)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "facility_fee_anomaly": {
        "en": {"label":"Facility Fee Anomaly","summary":"Flags duplicate/misc/facility-fee charge anomalies for review (informational).","talkback":"Facility Fee Anomaly. Flags duplicate, misc, and facility fee anomalies for review. Informational.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Anomalía de cargo de instalación","summary":"Marca anomalías de cargos duplicados/misceláneos/de instalación para revisión (informativo).","talkback":"Anomalía de cargo de instalación. Marca anomalías para revisión. Informativo.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "dispute_timeline_packet": {
        "en": {"label":"Dispute Timeline Packet","summary":"Builds a neutral dispute timeline from ledger events (informational).","talkback":"Dispute Timeline Packet. Builds a neutral dispute timeline from ledger events. Informational.","category":"audit","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
        "es": {"label":"Cronología de disputa","summary":"Crea una cronología neutral de disputa a partir de eventos del ledger (informativo).","talkback":"Cronología de disputa. Crea una cronología neutral de disputa. Informativo.","category":"audit","statute_refs":[],"requires_cents":False,"unverified_term_policy":"not_applicable"},
    },
    "advocate_handoff_summary": {
        "en": {"label":"Advocate Handoff Summary","summary":"Privacy-safe handoff summary (no raw PII) with totals, citations, hashes, and next steps.","talkback":"Advocate Handoff Summary. Privacy-safe handoff summary with totals, citations, hashes, and next steps.","category":"validation","statute_refs":["HIPAA Privacy Rule"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Resumen para defensor","summary":"Resumen seguro para entrega (sin PII cruda) con totales, citas, hashes y próximos pasos.","talkback":"Resumen para defensor. Resumen seguro para entrega sin PII cruda. Informativo.","category":"validation","statute_refs":["HIPAA Privacy Rule"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "x12_claim_diff": {
        "en": {"label":"X12 835/837P Diff","summary":"Diffs a submitted 837P claim against an 835 remittance; flags silent downcoding, NCCI PTP/bundle denials, and missing 25/59 modifiers; can append flags to the hash-chained ledger.","talkback":"X12 835 837 P diff. Compares submitted claim to remittance and flags downcoding, bundle denials, and missing modifier overrides. Informational.","category":"validation","statute_refs":["45 C.F.R. Part 149","CMS NCCI PTP"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Diferencia X12 835/837P","summary":"Compara un reclamo 837P con una remesa 835; marca downcoding silencioso, denegaciones NCCI PTP/bundle y modificadores 25/59 faltantes; puede anexar al ledger encadenado.","talkback":"Diferencia X12 835 837 P. Compara reclamo y remesa y marca downcoding, denegaciones bundle y modificadores faltantes. Informativo.","category":"validation","statute_refs":["45 C.F.R. Part 149","CMS NCCI PTP"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "x12_835_837_diff": {
        "en": {"label":"X12 835/837P Diff (strict)","summary":"Deterministic X12 837P vs 835 diff (strict SVC grammar); flags silent downcoding, unbundled NCCI PTP denials, missing 25/59 overrides, missing/extra lines.","talkback":"X12 835 837 P strict diff. Compares claim to remittance and flags downcoding, bundle denials, and missing modifier overrides. Informational.","category":"validation","statute_refs":["45 C.F.R. Part 149"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Diferencia X12 835/837P (estricta)","summary":"Diferencia determinista 837P vs 835 (gramática SVC estricta); marca downcoding silencioso, denegaciones NCCI PTP, modificadores 25/59 faltantes y líneas faltantes/extra.","talkback":"Diferencia X12 835 837 P estricta. Compara reclamo y remesa y marca discrepancias. Informativo.","category":"validation","statute_refs":["45 C.F.R. Part 149"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "statutory_crossref": {
        "en": {"label":"Statutory Cross-Reference","summary":"Looks up CARC/RARC/CPT codes and returns exact federal/PA statutory hooks (No Surprises Act, FDCPA/Reg F, IRS 501(r), PA acts).","talkback":"Statutory cross reference. Returns exact statutory hooks for denial and procedure codes. Informational.","category":"reference","statute_refs":["45 C.F.R. Part 149","15 U.S.C. § 1692","26 U.S.C. § 501(r)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Referencia cruzada legal","summary":"Busca códigos CARC/RARC/CPT y devuelve ganchos legales federales/PA exactos (No Surprises Act, FDCPA/Reg F, IRS 501(r), leyes de PA).","talkback":"Referencia cruzada legal. Devuelve ganchos legales exactos para códigos de denegación y procedimiento. Informativo.","category":"reference","statute_refs":["45 C.F.R. Part 149","15 U.S.C. § 1692","26 U.S.C. § 501(r)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "mrf_delta_tracker": {
        "en": {"label":"MRF Delta Tracker","summary":"Diffs hospital MRF price-transparency snapshots against a cached MPFS/FMV baseline per CPT/ZIP cluster and surfaces cash-vs-negotiated anomalies.","talkback":"MRF delta tracker. Compares hospital price snapshots to FMV baseline and surfaces cash versus negotiated anomalies. Informational.","category":"validation","statute_refs":["45 C.F.R. Part 180"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Rastreador de delta MRF","summary":"Compara snapshots MRF de transparencia de precios hospitalarios contra una línea base MPFS/FMV por CPT/ZIP y resalta anomalías cash-vs-negociado.","talkback":"Rastreador de delta MRF. Compara precios hospitalarios con línea base FMV y resalta anomalías. Informativo.","category":"validation","statute_refs":["45 C.F.R. Part 180"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "adversarial_billing_fuzzer": {
        "en": {"label":"Adversarial Billing Fuzzer","summary":"Generates seeded edge-case EOB/claim cases across PA RA1-RA9 and all 67 counties (duplicate lines, split tax-ID, OON surprise bills, crossed deductibles).","talkback":"Adversarial billing fuzzer. Generates seeded edge-case claims across Pennsylvania rating areas and counties. Informational.","category":"validation","statute_refs":["45 C.F.R. Part 149"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Fuzzer adversarial de facturación","summary":"Genera casos EOB/reclamo de borde con semilla en PA RA1-RA9 y los 67 condados (líneas duplicadas, tax-ID dividido, facturas sorpresa OON, deducibles cruzados).","talkback":"Fuzzer adversarial de facturación. Genera casos de borde con semilla para áreas y condados de Pennsylvania. Informativo.","category":"validation","statute_refs":["45 C.F.R. Part 149"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "statutory_deadline_engine": {
        "en": {"label":"Statutory Deadline Engine","summary":"Computes hard statutory clocks (30-day FDCPA validation, NSA open negotiation/IDR, 42 Pa.C.S. § 5525(a) SOL) from exact dates or ledger.","talkback":"Statutory deadline engine. Computes hard statutory clocks from exact dates. Informational.","category":"timeline","statute_refs":["15 U.S.C. § 1692g","45 C.F.R. § 149.510","42 Pa.C.S. § 5525(a)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Motor de plazos legales","summary":"Calcula relojes legales (validación FDCPA 30 días, negociación/IDR NSA, prescripción 42 Pa.C.S. § 5525(a)) desde fechas exactas o ledger.","talkback":"Motor de plazos legales. Calcula relojes legales desde fechas exactas. Informativo.","category":"timeline","statute_refs":["15 U.S.C. § 1692g","45 C.F.R. § 149.510","42 Pa.C.S. § 5525(a)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "mrf_variance_engine": {
        "en": {"label":"MRF-to-Ledger Variance Engine","summary":"Computes deterministic billed-vs-MRF/cash/median/GPCI variance with +10% band and percentile guardrails (Type 2 NPI + CPT/HCPCS keyed).","talkback":"MRF to ledger variance engine. Flags lines over ten percent band versus posted references. Informational.","category":"validation","statute_refs":["45 C.F.R. Part 180","45 C.F.R. § 149.610"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Motor de variación MRF-a-ledger","summary":"Calcula variación determinista facturado-vs-MRF/efectivo/mediana/GPCI con banda +10% y guardas percentiles (clave NPI tipo 2 + CPT/HCPCS).","talkback":"Motor de variación MRF a ledger. Marca líneas sobre banda del diez por ciento. Informativo.","category":"validation","statute_refs":["45 C.F.R. Part 180","45 C.F.R. § 149.610"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "gfe_drift_engine": {
        "en": {"label":"GFE Drift & PPDR Threshold","summary":"Compares GFE vs actual itemized charges, flags $400 PPDR threshold and 120-day window from bill date.","talkback":"GFE drift and PPDR threshold. Flags when actual charges exceed good faith estimate threshold. Informational.","category":"timeline","statute_refs":["45 C.F.R. § 149.610","45 C.F.R. § 149.620"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Deriva GFE y umbral PPDR","summary":"Compara GFE vs cargos reales, marca umbral PPDR de $400 y ventana de 120 días desde la factura.","talkback":"Deriva GFE y umbral PPDR. Marca cuando cargos reales superan el umbral. Informativo.","category":"timeline","statute_refs":["45 C.F.R. § 149.610","45 C.F.R. § 149.620"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "cash_settlement_ladder": {
        "en": {"label":"Cash Settlement Ladder","summary":"Builds tiered cash-settlement anchors (Medicare/FMV/MRF percentiles/prompt-pay) with escrow-hold checklist. No rights waiver.","talkback":"Cash settlement ladder. Shows negotiation anchors and hold checklist. Informational only.","category":"validation","statute_refs":["45 C.F.R. Part 180"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Escalera de liquidación en efectivo","summary":"Construye anclas escalonadas (Medicare/FMV/percentiles MRF/pago pronto) con lista de retención. Sin renuncia de derechos.","talkback":"Escalera de liquidación en efectivo. Muestra anclas y lista de retención. Informativo.","category":"validation","statute_refs":["45 C.F.R. Part 180"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "ncci_unbundling_engine": {
        "en": {"label":"NCCI Unbundling Audit","summary":"Deterministic direct-bill NCCI PTP unbundling audit (column1/2, indicator 0/1/9, 59/X modifier check) with disputed cents.","talkback":"NCCI unbundling audit. Flags bundled or missing-modifier direct-bill lines. Informational.","category":"validation","statute_refs":["CMS NCCI PTP"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Auditoría de desagregación NCCI","summary":"Auditoría determinista de desagregación NCCI PTP en factura directa (columna 1/2, indicador 0/1/9, modificador 59/X) con centavos en disputa.","talkback":"Auditoría de desagregación NCCI. Marca líneas agrupadas o sin modificador. Informativo.","category":"validation","statute_refs":["CMS NCCI PTP"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "section_501r_gate": {
        "en": {"label":"501(r) FAP/ECA Gate","summary":"Checks IRC 501(r) 240-day notification window, pending FAP hold, AGB excess, and ECA actions before negotiation/collections.","talkback":"501 r gate. Checks financial assistance policy and extraordinary collection action rules. Informational.","category":"validation","statute_refs":["26 U.S.C. § 501(r)","26 C.F.R. § 1.501(r)-6"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Compuerta 501(r) FAP/ECA","summary":"Verifica ventana de notificación 240 días de 501(r), retención por FAP pendiente, exceso AGB y acciones ECA antes de cobro.","talkback":"Compuerta 501 r. Verifica política de asistencia financiera y acciones extraordinarias de cobro. Informativo.","category":"validation","statute_refs":["26 U.S.C. § 501(r)","26 C.F.R. § 1.501(r)-6"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "provenance_poison_pill": {
        "en": {"label":"Provenance & Poison-Pill Guard","summary":"Verifies provenance fields + SHA-256 digest and quarantines prompt/markup injection poison pills before ingestion.","talkback":"Provenance and poison pill guard. Quarantines mismatched or injected records. Informational.","category":"security","statute_refs":["NIST SP 800-53 AU-10"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Guardia de procedencia y poison-pill","summary":"Verifica procedencia + hash SHA-256 y pone en cuarentena inyecciones prompt/markup antes de ingerir.","talkback":"Guardia de procedencia y poison pill. Pone en cuarentena registros alterados o inyectados. Informativo.","category":"security","statute_refs":["NIST SP 800-53 AU-10"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "bilingual_counter_offer": {
        "en": {"label":"Bilingual Counter-Offer / 1692g Pack","summary":"Generates deterministic EN/ES counter-offer and optional FDCPA/Reg F 1692g debt-validation demand text.","talkback":"Bilingual counter offer and debt validation pack. Generates English and Spanish dispute text. Informational.","category":"letters","statute_refs":["15 U.S.C. § 1692g","12 C.F.R. § 1006.34"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Contraoferta bilingüe / paquete 1692g","summary":"Genera texto determinista EN/ES de contraoferta y solicitud opcional de validación de deuda FDCPA/Reg F 1692g.","talkback":"Contraoferta bilingüe y paquete de validación de deuda. Genera texto en inglés y español. Informativo.","category":"letters","statute_refs":["15 U.S.C. § 1692g","12 C.F.R. § 1006.34"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "self_pay_dispute_engine": {
        "en": {"label":"Self-Pay Dispute Composer","summary":"Composes MRF variance, GFE/PPDR drift, and cash-settlement ladder into one deterministic dispute packet result.","talkback":"Self pay dispute composer. Combines variance, GFE drift, and settlement ladder. Informational.","category":"validation","statute_refs":["45 C.F.R. Part 180","45 C.F.R. § 149.610"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Compositor de disputa de autopago","summary":"Compone variación MRF, deriva GFE/PPDR y escalera de liquidación en un resultado determinista.","talkback":"Compositor de disputa de autopago. Combina variación, deriva GFE y escalera de liquidación. Informativo.","category":"validation","statute_refs":["45 C.F.R. Part 180","45 C.F.R. § 149.610"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "mrf_provenance_guard": {
        "en": {"label":"MRF Provenance Guard","summary":"Quarantines stale/zeroed/unit-mismatched/missing-hash MRF rows before citing prices in disputes.","talkback":"MRF provenance guard. Quarantines bad price rows before dispute use. Informational.","category":"security","statute_refs":["45 C.F.R. Part 180"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Guardia de procedencia MRF","summary":"Pone en cuarentena filas MRF obsoletas/cero/incompatibles o sin hash antes de citarlas en disputas.","talkback":"Guardia de procedencia MRF. Pone en cuarentena filas de precios inválidas. Informativo.","category":"security","statute_refs":["45 C.F.R. Part 180"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "gfe_ppdr_eligibility": {
        "en": {"label":"GFE PPDR Eligibility (45 CFR 149.620)","summary":"Per-provider GFE-vs-billed PPDR check: >=$400 threshold and 120-calendar-day filing window (no cross-provider pooling).","talkback":"GFE PPDR eligibility. Checks 400 dollar threshold and 120 day filing window per provider. Informational.","category":"validation","statute_refs":["45 C.F.R. § 149.620"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Elegibilidad PPDR GFE (45 CFR 149.620)","summary":"Verificación por proveedor GFE vs facturado: umbral >=$400 y ventana de 120 días calendario (sin agrupar proveedores).","talkback":"Elegibilidad PPDR GFE. Verifica umbral de 400 dólares y ventana de 120 días por proveedor. Informativo.","category":"validation","statute_refs":["45 C.F.R. § 149.620"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "split_bill_reconciler": {
        "en": {"label":"Split-Bill Reconciler","summary":"Reconciles ancillary/provider split bills against convening-facility GFE to surface unquoted charges.","talkback":"Split bill reconciler. Flags unquoted ancillary charges not in the GFE. Informational.","category":"validation","statute_refs":["45 C.F.R. § 149.610"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Conciliador de facturas divididas","summary":"Concilia facturas auxiliares/proveedor contra GFE de instalación para detectar cargos no cotizados.","talkback":"Conciliador de facturas divididas. Marca cargos auxiliares no cotizados. Informativo.","category":"validation","statute_refs":["45 C.F.R. § 149.610"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "mrf_snapshot_index_file": {
        "en": {"label":"MRF Snapshot Index (File)","summary":"Load local MRF JSON/CSV file, hash provenance, quarantine bad rows, and index accepted rows.","talkback":"MRF snapshot file indexer. Loads local file and quarantines bad rows. Informational.","category":"validation","statute_refs":["45 C.F.R. Part 180"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Índice de instantánea MRF (archivo)","summary":"Carga archivo MRF JSON/CSV local, calcula hash de procedencia, cuarentena filas malas e indexa filas aceptadas.","talkback":"Indexador de archivo MRF. Carga archivo local y pone en cuarentena filas malas. Informativo.","category":"validation","statute_refs":["45 C.F.R. Part 180"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "mrf_snapshot_indexer": {
        "en": {"label":"MRF Snapshot Indexer","summary":"Indexes local MRF rows (hash/provenance-guarded) by NPI+code+setting for direct-pay variance checks.","talkback":"MRF snapshot indexer. Quarantines bad rows and builds a local price index. Informational.","category":"validation","statute_refs":["45 C.F.R. Part 180"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Indexador de instantáneas MRF","summary":"Indexa filas MRF locales (con guardia de procedencia) por NPI+código+entorno para variación de autopago.","talkback":"Indexador de instantáneas MRF. Pone en cuarentena filas malas y crea un índice local. Informativo.","category":"validation","statute_refs":["45 C.F.R. Part 180"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "state_rate_benchmark": {
        "en": {"label":"State/Area Rate Benchmark","summary":"Compares billed lines to a local state/area benchmark table and flags >band (default 110%).","talkback":"State rate benchmark. Flags charges above local benchmark band. Informational.","category":"validation","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Referencia de tarifas estatal/área","summary":"Compara líneas facturadas con una tabla local estatal/área y marca >banda (110% por defecto).","talkback":"Referencia de tarifas estatal. Marca cargos sobre la banda. Informativo.","category":"validation","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "itemized_bill_gate_v2": {
        "en": {"label":"Itemized Bill Gate v2","summary":"Fail-closed preflight: requires code/amount/DOS/NPI/units before dispute review.","talkback":"Itemized bill gate. Requests a complete itemized bill before dispute. Informational.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Puerta de factura detallada v2","summary":"Prevuelo fail-closed: requiere código/monto/fecha/NPI/unidades antes de disputar.","talkback":"Puerta de factura detallada. Pide factura completa antes de disputar. Informativo.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "junk_fee_detector": {
        "en": {"label":"Junk Fee Detector","summary":"Heuristic flags for facility/supply/unclassified junk-fee lines in direct-pay bills.","talkback":"Junk fee detector. Flags facility and junk fee lines for review. Informational.","category":"validation","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Detector de cargos basura","summary":"Heurísticas para cargos de instalación/suministros/no clasificados en facturas de autopago.","talkback":"Detector de cargos basura. Marca cargos para revisión. Informativo.","category":"validation","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "gfe_ppdr_autopack": {
        "en": {"label":"GFE/PPDR Autopack","summary":"Combines GFE drift + per-provider PPDR eligibility into one evidence pack.","talkback":"GFE PPDR autopack. Builds PPDR evidence summary. Informational.","category":"validation","statute_refs":["45 C.F.R. § 149.610","45 C.F.R. § 149.620"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Autopaquete GFE/PPDR","summary":"Combina deriva GFE + elegibilidad PPDR por proveedor en un paquete de evidencia.","talkback":"Autopaquete GFE PPDR. Crea resumen de evidencia. Informativo.","category":"validation","statute_refs":["45 C.F.R. § 149.610","45 C.F.R. § 149.620"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "settlement_offer_planner": {
        "en": {"label":"Settlement Offer Planner","summary":"Builds a cash settlement ladder and bilingual counter-offer letter from local anchors.","talkback":"Settlement offer planner. Creates counter offer ladder and letter. Informational.","category":"letters","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Planificador de oferta de liquidación","summary":"Crea escalera de liquidación y carta bilingüe de contraoferta con anclas locales.","talkback":"Planificador de oferta. Crea escalera y carta de contraoferta. Informativo.","category":"letters","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "coverage_charity_router": {
        "en": {"label":"Coverage/Charity Router","summary":"Routes case to 501(r)/FAP screening or self-pay negotiation based on inputs.","talkback":"Coverage and charity router. Routes to FAP hold or negotiation. Informational.","category":"validation","statute_refs":["26 U.S.C. § 501(r)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Enrutador de cobertura/caridad","summary":"Dirige el caso a 501(r)/FAP o negociación de autopago según insumos.","talkback":"Enrutador de cobertura y caridad. Dirige a FAP o negociación. Informativo.","category":"validation","statute_refs":["26 U.S.C. § 501(r)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "dispute_packet_autobuilder": {
        "en": {"label":"Dispute Packet Autobuilder","summary":"Composes itemized-bill gate, junk fees, split-bill, and self-pay dispute into one packet summary.","talkback":"Dispute packet autobuilder. Builds one dispute packet summary. Informational.","category":"validation","statute_refs":["45 C.F.R. Part 180","45 C.F.R. § 149.610"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Autoconstructor de paquete de disputa","summary":"Compone puerta de factura, cargos basura, factura dividida y disputa de autopago en un resumen.","talkback":"Autoconstructor de paquete de disputa. Crea un resumen. Informativo.","category":"validation","statute_refs":["45 C.F.R. Part 180","45 C.F.R. § 149.610"],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "dispute_timeline_ledger": {
        "en": {"label":"Dispute Timeline Ledger","summary":"Builds a hash-chained local timeline of dispute events (no network).","talkback":"Dispute timeline ledger. Hash chained local event record. Informational.","category":"evidence","statute_refs":[],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Libro mayor de cronología de disputa","summary":"Crea cronología local encadenada por hash de eventos de disputa (sin red).","talkback":"Libro mayor de cronología. Registro local encadenado por hash. Informativo.","category":"evidence","statute_refs":[],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "collector_freeze_guard": {
        "en": {"label":"Collector Freeze Guard","summary":"Detects collections/dunning handoff and emits written validation/dispute/hold next steps.","talkback":"Collector freeze guard. Prompts written validation and dispute steps. Informational.","category":"workflow","statute_refs":["15 U.S.C. § 1692g"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Guardia de congelación por cobranza","summary":"Detecta transferencia a cobranza y emite pasos de validación/disputa por escrito.","talkback":"Guardia de congelación por cobranza. Indica pasos de validación y disputa. Informativo.","category":"workflow","statute_refs":["15 U.S.C. § 1692g"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "installment_plan_matrix": {
        "en": {"label":"Installment Plan Matrix","summary":"Deterministic 0%-interest installment schedule options (integer cents) for a disputed balance.","talkback":"Installment plan matrix. Creates payment schedule options. Informational.","category":"workflow","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Matriz de plan de pagos","summary":"Opciones deterministas de plan de pagos sin interés (centavos enteros) para saldo en disputa.","talkback":"Matriz de plan de pagos. Crea opciones de cronograma. Informativo.","category":"workflow","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "escalation_playbook": {
        "en": {"label":"Escalation Playbook","summary":"Deterministic next-action router (itemized bill, 501(r) hold, dispute, PPDR, complaint).","talkback":"Escalation playbook. Routes next dispute actions. Informational.","category":"workflow","statute_refs":["45 C.F.R. § 149.620","26 U.S.C. § 501(r)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Guía de escalamiento","summary":"Enrutador determinista de próximas acciones (factura detallada, retención 501(r), disputa, PPDR, queja).","talkback":"Guía de escalamiento. Indica próximas acciones. Informativo.","category":"workflow","statute_refs":["45 C.F.R. § 149.620","26 U.S.C. § 501(r)"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },

    "cash_price_benchmark_gate": {
        "en": {"label":"Cash-Price Benchmark Gate","summary":"Flags billed lines over benchmark threshold (default 110%); degrades to itemized-bill demand when no valid benchmark exists.","talkback":"Cash price benchmark gate. Flags over benchmark or requests itemized bill. Informational.","category":"validation","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Puerta de referencia de precio en efectivo","summary":"Marca líneas sobre umbral de referencia (110% por defecto); pide factura detallada si no hay referencia válida.","talkback":"Puerta de referencia de precio. Marca sobre umbral o pide factura detallada. Informativo.","category":"validation","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "charge_code_crosswalk": {
        "en": {"label":"Charge Code Crosswalk","summary":"Maps rev/chargemaster codes to CPT/HCPCS before variance/NCCI scoring.","talkback":"Charge code crosswalk. Maps codes before scoring. Informational.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Cruce de códigos de cargo","summary":"Mapea códigos rev/chargemaster a CPT/HCPCS antes de puntuar variación/NCCI.","talkback":"Cruce de códigos. Mapea códigos antes de puntuar. Informativo.","category":"validation","statute_refs":[],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "multi_encounter_cohort": {
        "en": {"label":"Multi-Encounter Cohort","summary":"Detects systemic price creep across encounters for same facility/code.","talkback":"Multi encounter cohort. Detects price creep across visits. Informational.","category":"analysis","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Cohorte multi-encuentro","summary":"Detecta aumento sistémico de precios entre encuentros para misma instalación/código.","talkback":"Cohorte multi encuentro. Detecta aumento de precios. Informativo.","category":"analysis","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },
    "exhibit_hash_binder": {
        "en": {"label":"Exhibit Hash Binder","summary":"Builds deterministic SHA-256 manifest for packet exhibits.","talkback":"Exhibit hash binder. Creates SHA-256 exhibit manifest. Informational.","category":"evidence","statute_refs":[],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Vinculador de hash de anexos","summary":"Crea manifiesto SHA-256 determinista para anexos del paquete.","talkback":"Vinculador de anexos. Crea manifiesto SHA-256. Informativo.","category":"evidence","statute_refs":[],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "statute_packet_router": {
        "en": {"label":"Statute Packet Router","summary":"Selects applicable statute/notice sections for a dispute packet based on facts.","talkback":"Statute packet router. Selects applicable notices. Informational.","category":"workflow","statute_refs":["45 CFR 149.610/149.620","26 U.S.C. § 501(r)","15 U.S.C. § 1692g"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Enrutador de estatutos del paquete","summary":"Selecciona secciones legales/avisos aplicables para un paquete de disputa según hechos.","talkback":"Enrutador de estatutos. Selecciona avisos aplicables. Informativo.","category":"workflow","statute_refs":["45 CFR 149.610/149.620","26 U.S.C. § 501(r)","15 U.S.C. § 1692g"],"requires_cents":False,"unverified_term_policy":"flag_as_unverified"},
    },
    "unbundling_stripper": {
        "en": {"label":"Unbundling Stripper","summary":"Composes NCCI unbundling and duplicate-line checks into one deterministic pre-packet pass.","talkback":"Unbundling stripper. Runs NCCI and duplicate checks. Informational.","category":"validation","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
        "es": {"label":"Depurador de desagregación","summary":"Compone verificaciones NCCI y líneas duplicadas en un pase determinista previo al paquete.","talkback":"Depurador de desagregación. Ejecuta NCCI y duplicados. Informativo.","category":"validation","statute_refs":[],"requires_cents":True,"unverified_term_policy":"flag_as_unverified"},
    },

}
