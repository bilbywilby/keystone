"""#5: Bilingual EN/ES dispute letter compiler with explicit UNVERIFIED placeholders."""
from typing import Dict, List

TEMPLATES = {
    "en": (
        "RE: Formal Billing Dispute / Appeal — Claim {claim_id}\n"
        "Plan / Policy Term: {plan_term}\n"
        "Citations Triggered: {citations}\n\n"
        "I am formally disputing the determination on the above claim and request written itemized review."
    ),
    "es": (
        "ASUNTO: Disputa Formal de Facturación / Apelación — Reclamo {claim_id}\n"
        "Término del Plan / Póliza: {plan_term}\n"
        "Citas Aplicables: {citations}\n\n"
        "Presento una disputa formal sobre la determinación del reclamo anterior y solicito revisión detallada por escrito."
    ),
}

def expand_citations(citations: List[str], meanings: Dict[str, str]) -> List[str]:
    """Expand known CARC/RARC codes to their curated meanings.

    Unknown citations pass through unchanged (callers keep the explicit
    UNVERIFIED markers for genuinely unverified citations).
    """
    return [meanings[c] if c in meanings else c for c in citations]


def compile_packet(claim_id: str, citations: List[str], plan_term: str = "", lang: str = "en") -> Dict[str, str]:
    key = lang if lang in TEMPLATES else "en"
    verified_term = plan_term.strip() or "UNVERIFIED_CONTRACT_TERM"
    text = TEMPLATES[key].format(
        claim_id=claim_id,
        plan_term=verified_term,
        citations=", ".join(citations) if citations else "UNVERIFIED_CITATION",
    )
    return {"lang": key, "claim_id": claim_id, "body": text}
