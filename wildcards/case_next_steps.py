"""Deterministic plain-language next-steps checklist (EN/ES, no legal advice)."""
from __future__ import annotations
from typing import Any, Dict, List


def build_next_steps(*, lang: str = "en", blocked: bool = False, unverified_term_ids: List[str] | None = None, missing_evidence: bool = False, expired_window: bool = False, disclosure_blocked: bool = False) -> Dict[str, Any]:
    if lang not in ("en", "es"):
        raise ValueError("unsupported lang")
    unverified_term_ids = list(unverified_term_ids or [])
    steps: List[str] = []
    if lang == "en":
        if blocked:
            steps.append("Do not send a final demand yet. The packet is blocked until missing items are verified.")
        if unverified_term_ids:
            steps.append(f"Request written EOC/SBC/plan documents for unverified terms: {', '.join(unverified_term_ids)}.")
        if missing_evidence:
            steps.append("Collect missing evidence (EOB, itemized bill, denial letter, VoB notes) and link each item to the claim.")
        if expired_window:
            steps.append("A deadline window may be expired. Check the exact dates and ask a qualified advocate about options before filing.")
        if disclosure_blocked:
            steps.append("Remove personal information and confirm cohort/privacy checks before sharing or exporting.")
        if not steps:
            steps.append("Review the verified totals and supporting citations, then export the packet.")
        disclaimer = "This is an informational checklist, not legal advice."
    else:
        if blocked:
            steps.append("No envíe una demanda final todavía. El paquete está bloqueado hasta verificar los elementos faltantes.")
        if unverified_term_ids:
            steps.append(f"Solicite por escrito EOC/SBC/documentos del plan para términos no verificados: {', '.join(unverified_term_ids)}.")
        if missing_evidence:
            steps.append("Reúna evidencia faltante (EOB, factura detallada, carta de denegación, notas de VoB) y vincule cada elemento al reclamo.")
        if expired_window:
            steps.append("Un plazo puede haber vencido. Verifique las fechas exactas y consulte con un defensor calificado antes de presentar.")
        if disclosure_blocked:
            steps.append("Quite información personal y confirme las verificaciones de privacidad/cohorte antes de compartir o exportar.")
        if not steps:
            steps.append("Revise los totales verificados y las citas de respaldo, luego exporte el paquete.")
        disclaimer = "Esta es una lista informativa, no asesoría legal."
    return {"lang": lang, "steps": steps, "step_count": len(steps), "disclaimer": disclaimer}
