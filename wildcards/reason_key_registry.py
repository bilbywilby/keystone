"""Byte-sorted reason_key registry (EN/ES glosses) for contract_term_flags."""
from __future__ import annotations

# Sorted by key (LC_ALL=C / ASCII).
REASON_KEY_REGISTRY: dict[str, dict[str, str]] = {
    "wc.missing_as_of": {
        "en": "Missing as-of date; deadline status cannot be verified.",
        "es": "Falta la fecha de referencia; no se puede verificar el estado del plazo.",
    },
    "wc.missing_citations": {
        "en": "Missing statutory or contract citations.",
        "es": "Faltan citas legales o contractuales.",
    },
    "wc.missing_contract_terms": {
        "en": "Missing contract/coverage timing or out-of-network term inputs.",
        "es": "Faltan datos de términos contractuales/cobertura o fuera de red.",
    },
    "wc.missing_deadline_anchors": {
        "en": "Missing deadline anchor dates.",
        "es": "Faltan fechas de anclaje para plazos.",
    },
    "wc.missing_deadline_terms": {
        "en": "Missing deadline terms in timeline/deadline inputs.",
        "es": "Faltan términos de plazos en la cronología/fechas límite.",
    },
    "wc.missing_evidence_ids": {
        "en": "Missing linked evidence identifiers.",
        "es": "Faltan identificadores de evidencia vinculada.",
    },
    "wc.missing_service_date": {
        "en": "Missing service date anchor.",
        "es": "Falta la fecha de servicio.",
    },
    "wc.missing_sol_anchor": {
        "en": "Missing statute-of-limitations anchor date.",
        "es": "Falta la fecha de anclaje de prescripción.",
    },
}

SUPPORTED_GLOSS_LANGS = ("en", "es")
