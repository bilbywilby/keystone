"""#N8: Bilingual (EN/ES) appeal safety pack."""
from __future__ import annotations
from typing import Any, Dict, List
from .appeal_language_lint import lint_appeal_text
from .citation_sheet import build_citation

_TEMPLATES = {
 'en': "I am requesting a review of this claim. Please provide a written explanation and the specific policy provision used for this decision.",
 'es': "Solicito una revisión de este reclamo. Por favor proporcione una explicación por escrito y la disposición específica de la póliza utilizada para esta decisión."
}


def build_bilingual_pack(text: str, rule_ids: List[str], cohort_size: int = 5) -> Dict[str, Any]:
    lint = lint_appeal_text(text, rule_ids=rule_ids, cohort_size=cohort_size)
    citations = [build_citation({'rule_id':r}) for r in (rule_ids or [])]
    return {'schema_version':'1.0','ok': lint.get('ok', False), 'lint': lint, 'citations': citations, 'templates': dict(_TEMPLATES), 'safe_to_send': lint.get('ok', False) and not lint.get('missing_citations')}
