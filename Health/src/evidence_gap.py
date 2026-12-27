# ==============================================================================
# Health/src/evidence_gap.py
# Appeal evidence-gap list from denial codes (Item 6)
# ------------------------------------------------------------------------------
# Purpose:
#   Generate an appeal "evidence gap" list from each denial/audit rule code:
#   for every required evidence item, show whether it is attached or missing,
#   and name the Keystone Health (KH) form/template that collects it.
#
# Design:
#   - Requirements live in Health/resources/evidence_gap_requirements.json,
#     keyed by denial/audit rule code (CARC codes like CO-16, CO-29, plus
#     rule codes like NSA_45CFR149_BALANCE_BILL, IRS_501R_ECA_BREACH).
#   - The caller supplies the denial codes present on a claim and the set of
#     evidence IDs already attached.  Anything required but not attached is a
#     gap, tagged with the KH form that collects it.
#   - A helper extracts denial codes from an audit-engine output payload's
#     findings so the gap list can be produced straight from an audit report.
#
# Zero-dependency stdlib-only.  No PII; evidence IDs and form names are
# operational metadata only.
#
# Run / verify:
#   python3 -m compileall -q Health/src/evidence_gap.py
#   python3 -m unittest Health.tests.test_evidence_gap -v
# ==============================================================================
#!/usr/bin/env python3
"""Appeal evidence-gap list from denial codes (Item 6)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

DEFAULT_REQUIREMENTS_PATH = Path(__file__).resolve().parents[2] / "Health" / "resources" / "evidence_gap_requirements.json"

# Map audit-engine finding rule_codes to the requirement keys used in the
# requirements file, so an audit payload feeds the gap list directly.
RULE_CODE_TO_DENIAL_CODE: Dict[str, str] = {
    "DENIAL_RATIONALE_INTEGRITY": "DENIAL_RATIONALE_INTEGRITY",
    "PA_ZERO_PAYMENT": "PA_ZERO_PAYMENT",
    "NSA_45CFR149_BALANCE_BILL": "NSA_45CFR149_BALANCE_BILL",
    "IRS_501R_ECA_BREACH": "IRS_501R_ECA_BREACH",
    "PA_ACT252_IDR": "PA_ACT252_IDR",
    "FDCPA_FCEUA_EXPOSURE": "DENIAL_RATIONALE_INTEGRITY",
    "MPFS_GPCI_VARIANCE": "DENIAL_RATIONALE_INTEGRITY",
    "OUTLIER_CONSENSUS": "DENIAL_RATIONALE_INTEGRITY",
    "IDENTIFIER_FORMAT_INVALID": "DENIAL_RATIONALE_INTEGRITY",
}

# CARC code prefix pattern (e.g. "CO-16", "PR-2", "OA-23").
CARC_RE = __import__("re").compile(r"^(CO|PR|OA|PI|CR|OA)-\d{1,3}$")


@dataclass(frozen=True)
class EvidenceGap:
    """A single required evidence item and its attachment status."""

    denial_code: str
    classification: str
    evidence_id: str
    label: str
    description: str
    kh_form: str
    attached: bool

    @property
    def status(self) -> str:
        return "ATTACHED" if self.attached else "MISSING"

    @property
    def is_gap(self) -> bool:
        return not self.attached


@dataclass
class EvidenceGapResult:
    """Evidence-gap result for one claim."""

    claim_id: str
    denial_codes: List[str]
    gaps: List[EvidenceGap] = field(default_factory=list)

    @property
    def required_count(self) -> int:
        return len(self.gaps)

    @property
    def attached_count(self) -> int:
        return sum(1 for g in self.gaps if g.attached)

    @property
    def missing_count(self) -> int:
        return sum(1 for g in self.gaps if not g.attached)

    @property
    def complete(self) -> bool:
        return self.missing_count == 0

    def gaps_by_denial_code(self) -> Dict[str, List[EvidenceGap]]:
        out: Dict[str, List[EvidenceGap]] = {}
        for g in self.gaps:
            out.setdefault(g.denial_code, []).append(g)
        return out

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schema_version": "1.0.0",
            "kind": "evidence_gap_result",
            "claim_id": self.claim_id,
            "denial_codes": list(self.denial_codes),
            "required_count": self.required_count,
            "attached_count": self.attached_count,
            "missing_count": self.missing_count,
            "complete": self.complete,
            "gaps": [
                {
                    "denial_code": g.denial_code,
                    "classification": g.classification,
                    "evidence_id": g.evidence_id,
                    "label": g.label,
                    "description": g.description,
                    "kh_form": g.kh_form,
                    "status": g.status,
                    "attached": g.attached,
                }
                for g in self.gaps
            ],
        }

    def to_json(self) -> str:
        import json as _json

        return _json.dumps(self.to_dict(), ensure_ascii=False, sort_keys=True, indent=2)

    def to_markdown(self) -> str:
        lines: List[str] = []
        lines.append("# Appeal Evidence Gap List (Item 6)")
        lines.append("")
        lines.append(f"- **Claim ID:** `{self.claim_id}`")
        lines.append(f"- **Denial codes:** {', '.join(self.denial_codes) or 'none'}")
        lines.append(f"- **Required evidence items:** {self.required_count}")
        lines.append(f"- **Attached:** {self.attached_count}")
        lines.append(f"- **Missing (gaps):** {self.missing_count}")
        lines.append(f"- **Complete:** {self.complete}")
        lines.append("")
        if not self.gaps:
            lines.append("No evidence requirements found for the supplied denial codes.")
            return "\n".join(lines)
        lines.append("## Evidence Requirements by Denial Code")
        lines.append("")
        for denial_code, gaps in self.gaps_by_denial_code().items():
            classifications = {g.classification for g in gaps}
            classification = next(iter(classifications)) if classifications else ""
            lines.append(f"### {denial_code} — {classification}")
            lines.append("")
            for g in gaps:
                marker = "☑" if g.attached else "☐"
                lines.append(f"- {marker} **{g.evidence_id}** — {g.label}")
                lines.append(f"  - Status: {g.status}")
                lines.append(f"  - KH form: {g.kh_form}")
                lines.append(f"  - {g.description}")
                lines.append("")
        lines.append("## Missing Evidence (Gaps)")
        lines.append("")
        missing = [g for g in self.gaps if not g.attached]
        if not missing:
            lines.append("None — all required evidence is attached.")
        else:
            for g in missing:
                lines.append(f"- **{g.evidence_id}** ({g.denial_code}): {g.label}")
                lines.append(f"  - Collect via: {g.kh_form}")
                lines.append(f"  - {g.description}")
        lines.append("")
        lines.append(
            "> Gaps are evidence items required for the denial code(s) that are "
            "> not yet attached.  'kh_form' names the Keystone Health form or "
            "> template that helps collect each item."
        )
        return "\n".join(lines)


class EvidenceGapEngine:
    """Builds evidence-gap lists from denial codes and attached evidence."""

    def __init__(self, requirements: Dict[str, Any]) -> None:
        self.requirements = requirements
        self.code_requirements: Dict[str, Dict[str, Any]] = {}
        dcr = requirements.get("denial_code_requirements", {})
        if isinstance(dcr, dict):
            self.code_requirements = {str(k): v for k, v in dcr.items() if isinstance(v, dict)}

    @classmethod
    def from_file(cls, path: Path | str) -> EvidenceGapEngine:
        with open(path, "r", encoding="utf-8") as f:
            requirements = json.load(f)
        return cls(requirements)

    def _denial_keys(self, denial_codes: Iterable[str]) -> List[str]:
        """Normalize denial codes to requirement keys, de-duplicated."""
        keys: List[str] = []
        seen: Set[str] = set()
        for code in denial_codes:
            if not code:
                continue
            c = str(code).strip().upper()
            if c in seen:
                continue
            if c in self.code_requirements:
                keys.append(c)
            else:
                # Unknown code: record it as a requirement-free entry so it is
                # still visible in the result (no requirements → not a gap).
                keys.append(c)
            seen.add(c)
        return keys

    def compute_gap(
        self,
        claim_id: str,
        denial_codes: Iterable[str],
        attached_evidence_ids: Iterable[str] = (),
    ) -> EvidenceGapResult:
        """Compute the evidence gap list for a claim.

        Args:
            claim_id: opaque claim identifier.
            denial_codes: denial/audit rule codes present on the claim.
            attached_evidence_ids: evidence IDs already attached (e.g.
                {"EV-EOB", "EV-BILL"}).
        """
        attached: Set[str] = set(str(e).strip() for e in attached_evidence_ids if e)
        denial_keys = self._denial_keys(list(denial_codes))
        gaps: List[EvidenceGap] = []
        for key in denial_keys:
            req = self.code_requirements.get(key)
            if not req:
                # Unknown code — no requirements, but keep it visible.
                gaps.append(
                    EvidenceGap(
                        denial_code=key,
                        classification="UNKNOWN",
                        evidence_id="EV-NONE",
                        label="No evidence requirements mapped",
                        description=f"No evidence requirements are mapped for denial code {key}.",
                        kh_form="—",
                        attached=True,
                    )
                )
                continue
            classification = str(req.get("classification", ""))
            for item in req.get("requirements", []):
                evidence_id = str(item.get("evidence_id", ""))
                gaps.append(
                    EvidenceGap(
                        denial_code=key,
                        classification=classification,
                        evidence_id=evidence_id,
                        label=str(item.get("label", "")),
                        description=str(item.get("description", "")),
                        kh_form=str(item.get("kh_form", "")),
                        attached=evidence_id in attached,
                    )
                )
        # Stable order: by denial_code, then evidence_id.
        gaps.sort(key=lambda g: (g.denial_code, g.evidence_id))
        return EvidenceGapResult(
            claim_id=str(claim_id),
            denial_codes=list(denial_keys),
            gaps=gaps,
        )

    def gap_from_audit_payload(
        self,
        claim_id: Optional[str] = None,
        audit_payload: Dict[str, Any] = None,
        attached_evidence_ids: Iterable[str] = (),
    ) -> EvidenceGapResult:
        """Build a gap list from an audit-engine output payload.

        Extracts denial codes from findings.rule_code (and any CARC codes
        mentioned in finding summaries), then computes gaps.  ``claim_id`` is
        used when provided; otherwise the payload's ``record_id`` is used.
        """
        if audit_payload is None:
            audit_payload = {}
        codes: List[str] = []
        findings = audit_payload.get("findings", [])
        if isinstance(findings, list):
            for f in findings:
                if not isinstance(f, dict):
                    continue
                rule_code = f.get("rule_code")
                if rule_code:
                    codes.append(str(rule_code))
                summary = f.get("summary", "") or ""
                for token in summary.split():
                    token = token.strip(".,()[]")
                    if CARC_RE.match(token):
                        codes.append(token)
        # Also check top-level denial_reason / denial_reason_codes.
        dr = audit_payload.get("denial_reason")
        if dr:
            codes.append(str(dr))
        if not claim_id:
            claim_id = str(audit_payload.get("record_id", "UNKNOWN"))
        return self.compute_gap(str(claim_id), codes, attached_evidence_ids)


# ---------------------------------------------------------------------------
# Convenience: build engine from default requirements file
# ---------------------------------------------------------------------------


def default_engine() -> EvidenceGapEngine:
    return EvidenceGapEngine.from_file(DEFAULT_REQUIREMENTS_PATH)


# ---------------------------------------------------------------------------
# CLI smoke test
# ---------------------------------------------------------------------------


def _cli_main() -> None:
    import sys

    if len(sys.argv) < 2:
        print("Usage: python -m src.evidence_gap <claim_id> [denial_code] [denial_code] ...")
        print('       echo \'{"EV-EOB"}\' | python -m src.evidence_gap <claim_id> <denial_code> --attached-json -')
        sys.exit(2)
    claim_id = sys.argv[1]
    codes = sys.argv[2:]
    attached: Set[str] = set()
    if "--attached-json" in sys.argv:
        idx = sys.argv.index("--attached-json")
        val = sys.argv[idx + 1] if idx + 1 < len(sys.argv) else "[]"
        try:
            attached = set(json.loads(val)) if val not in ("-",) else set()
        except json.JSONDecodeError:
            attached = set()
    if "-" in sys.argv:
        import io

        attached = set(json.loads(io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8").read()))
    engine = default_engine()
    result = engine.compute_gap(claim_id, codes, attached)
    print(result.to_markdown())


if __name__ == "__main__":
    _cli_main()
