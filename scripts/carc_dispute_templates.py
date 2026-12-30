"""Deterministic CARC/RARC dispute-template mappings (stdlib-only, informational).

Templates are reference hooks only; verify applicability and current law/policy before use.
No ledger mutation, no legal advice.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List, Tuple


@dataclass(frozen=True)
class DisputeTemplate:
    template_id: str
    citations: tuple[str, ...]
    summary: str


# Informational starter mappings; verify against current primary sources.
DISPUTE_TEMPLATES: dict[tuple[str, str], DisputeTemplate] = {
    ("CO", "45"): DisputeTemplate(
        template_id="pa_contractual_writeoff_audit",
        citations=("45 C.F.R. Part 149 (NSA, if applicable)", "PA contract/rate review (verify)"),
        summary="Verify contractual adjustment/allowed amount against contract and itemized charges; flag over-anchor variance.",
    ),
    ("PR", "1"): DisputeTemplate(
        template_id="pa_deductible_eoc_check",
        citations=("Plan EOC/SBC (verify)", "45 C.F.R. Part 149 (if NSA applies)"),
        summary="Reconcile deductible/patient-responsibility against EOB and accumulator evidence.",
    ),
    ("OA", "23"): DisputeTemplate(
        template_id="cob_primary_payer_reconciliation",
        citations=("COB/primary payer EOB (verify)", "45 C.F.R. § 149.410 (if NSA applies)"),
        summary="Request primary payer remittance/COB proof before secondary or patient liability shift.",
    ),
    ("CO", "97"): DisputeTemplate(
        template_id="bundling_ncci_review",
        citations=("NCCI/claim edit policy (verify)", "Payer contract/EOB (verify)"),
        summary="Review bundled/included-service denial against itemized bill and coding edits.",
    ),
}


def select_dispute_templates(pairs: Iterable[Tuple[str, str]], nsa_rarcs: Iterable[str] = ()) -> List[DisputeTemplate]:
    selected: List[DisputeTemplate] = []
    seen: set[str] = set()
    for group, carc in pairs:
        key = (str(group).upper().strip(), str(carc).upper().strip())
        tpl = DISPUTE_TEMPLATES.get(key)
        if tpl and tpl.template_id not in seen:
            seen.add(tpl.template_id)
            selected.append(tpl)
    nsa_list = [str(x).upper().strip() for x in nsa_rarcs if str(x).strip()]
    if nsa_list and "nsa_idr_notice" not in seen:
        selected.append(DisputeTemplate(
            template_id="nsa_idr_notice",
            citations=("45 C.F.R. Part 149", "42 U.S.C. § 300gg-111 (No Surprises Act, verify applicability)"),
            summary="NSA-flagged RARC/code present; preserve IDR/notice evidence and verify eligibility before escalation.",
        ))
    return selected
