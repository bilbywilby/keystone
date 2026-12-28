"""#1: Deterministic Claim-to-Statute Graph (CARC/RARC -> rule nodes & deadlines)."""
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Dict, List, Optional

@dataclass(frozen=True)
class StatuteNode:
    node_id: str
    citation: str
    title: str
    deadline_days: Optional[int]
    trigger_codes: tuple
    prerequisite: Optional[str] = None

DEFAULT_NODES: Dict[str, StatuteNode] = {
    "NSA_IDR": StatuteNode("NSA_IDR", "45 C.F.R. § 149.510", "Federal No Surprises Act IDR", 30, ("CO-96", "PR-204")),
    "PA_SOL_4Y": StatuteNode("PA_SOL_4Y", "42 Pa.C.S. § 5525(a)", "PA 4-Year Contract SOL", 1461, ("DEBT",)),
    "INTERNAL_APPEAL": StatuteNode("INTERNAL_APPEAL", "29 C.F.R. § 2560.503-1", "Internal Appeal Window", 180, ("CO-50", "CO-96", "CO-197")),
    "EXTERNAL_REVIEW": StatuteNode("EXTERNAL_REVIEW", "PA Act 146 / 45 C.F.R. § 147.136", "External Review", 120, ("FINAL_ADVERSE",), prerequisite="INTERNAL_APPEAL"),
}

def resolve_actions(codes: List[str], service_date: date) -> List[Dict[str, object]]:
    code_set = {c.strip().upper() for c in codes}
    out: List[Dict[str, object]] = []
    for node in DEFAULT_NODES.values():
        if code_set.intersection(node.trigger_codes):
            due = (service_date + timedelta(days=node.deadline_days)).isoformat() if node.deadline_days else None
            out.append({
                "node_id": node.node_id,
                "citation": node.citation,
                "title": node.title,
                "due_date": due,
                "prerequisite": node.prerequisite,
            })
    return sorted(out, key=lambda x: (x["due_date"] or "9999-12-31", x["node_id"]))
