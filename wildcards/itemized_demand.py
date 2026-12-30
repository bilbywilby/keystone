"""Bilingual itemized-bill / records demand letter generator (stdlib-only)."""
from __future__ import annotations

from typing import Any, Dict


def generate_itemized_demand(*, provider_name: str = "Provider", account_ref: str = "ACCOUNT", patient_label: str = "Patient", lang: str = "en") -> Dict[str, Any]:
    en = (
        f"Subject: Request for Itemized Bill and Records - {account_ref}\n"
        f"Provider: {provider_name}\nPatient: {patient_label}\n\n"
        "Please provide an itemized statement and supporting records for this account, including:\n"
        "1. CPT/HCPCS codes, units, modifiers, and diagnosis pointers (if used)\n"
        "2. Date(s) of service and rendering/billing NPI\n"
        "3. Billed charges, adjustments, payments, and amount due\n"
        "4. Posted cash/self-pay price for each billed service (and MRF reference if available)\n"
        "5. Any financial assistance/charity care policy and application instructions\n\n"
        "Please pause collections activity while this information is reviewed. Keep this request with the account record."
    )
    es = (
        f"Asunto: Solicitud de Factura Detallada y Registros - {account_ref}\n"
        f"Proveedor: {provider_name}\nPaciente: {patient_label}\n\n"
        "Solicite una factura detallada y registros de respaldo para esta cuenta, incluyendo:\n"
        "1. Códigos CPT/HCPCS, unidades, modificadores y punteros de diagnóstico (si aplica)\n"
        "2. Fecha(s) de servicio y NPI de facturación/prestación\n"
        "3. Cargos facturados, ajustes, pagos y saldo adeudado\n"
        "4. Precio publicado de efectivo/autopago para cada servicio (y referencia MRF si existe)\n"
        "5. Política de asistencia financiera/caridad e instrucciones para solicitarla\n\n"
        "Por favor pause la actividad de cobro mientras se revisa esta información. Conserve esta solicitud con el registro de la cuenta."
    )
    text = es if str(lang).lower().startswith("es") else en
    return {"engine": "itemized_demand", "lang": "es" if str(lang).lower().startswith("es") else "en",
            "text": text, "text_en": en, "text_es": es,
            "summary": "Generated bilingual itemized-bill/records demand letter.",
            "next_steps": ["Send by a trackable method and keep a dated copy.", "Compare returned codes/rates to MRF/cash benchmark before paying."],
            "disclaimer": "Informational only. Not legal advice. Verify account details before sending."}
