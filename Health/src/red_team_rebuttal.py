"""Item 10: Red-team rebuttal mode (versioned rules, verified citations only).

Never invents law, never assigns win probabilities, never changes the verdict.
Returns UNABLE_TO_ASSESS if no versioned rule supports the finding.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


# ---------------------------------------------------------------------------
# Rebuttal response for a single finding
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class RebuttalResponse:
    """Response to a single [HIGH] or [MEDIUM] finding emitted by audit_engine.

    Attributes
    ----------
    finding_id: str
        e.g. "PA_SOL_4YEAR"
    finding_title: str
        short title
    statute_citation: str
        e.g. "42 Pa.C.S. § 5525"
    insurer_rebuttal: str
        strongest insurer / provider argument
    evidence_to_defeat: str
        what evidence would defeat the rebuttal
    missing: str
        what is missing from the record
    verdict: str
        never changes; "UNABLE_TO_ASSESS" if no support
    """

    finding_id: str
    finding_title: str
    statute_citation: str
    insurer_rebuttal: str
    evidence_to_defeat: str
    missing: str
    verdict: str

    def model_json(self) -> str:
        return json.dumps(self.__dict__, sort_keys=True, separators=(",", ":"))


# ---------------------------------------------------------------------------
# Red-team rebuttal engine (versioned rules, verified citations only)
# ---------------------------------------------------------------------------

class RedTeamRebuttal:
    """Exercises rebuttal arguments for each finding using versioned rules.

    Rules are loaded from JSON files keyed by effective date window.
    If there is no rule-support for a finding, returns UNABLE_TO_ASSESS.
    Never invents law, never assigns win probabilities, never changes the verdict.
    """

    def __init__(self, rules_dir: Path | str | None = None) -> None:
        self.rules_dir = Path(rules_dir or self._default_rules_dir())
        self._rules_cache: Dict[str, List[Dict[str, Any]]] = {}
        # Pre-load by calling _load_rules_for_date with a dummy date to init cache
        self._load_rules_for_date("2024-01-01")

    # ---- default rules directory (next to this module) --------------------

    @staticmethod
    def _default_rules_dir() -> Path:
        # Will be overridden per-installation; keep it relative to the repo root
        return Path("/data/user/0/ai.antigem/files/home/Keystone Health/rules")

    # ---- rule loading (versioned by effective_start / effective_end) ------

    def _load_rules_for_date(self, service_date: str) -> List[Dict[str, Any]]:
        """Load rebuttal rules that are in force for *service_date* (YYYY-MM-DD).

        Results are cached per date-string so the filesystem is only hit once.
        """
        key = service_date
        if key in self._rules_cache:
            return self._rules_cache[key]

        rules: List[Dict[str, Any]] = []
        rules_dir = self.rules_dir
        if rules_dir.is_dir():
            for f in sorted(rules_dir.glob("*.json")):
                try:
                    data = json.loads(f.read_text(encoding="utf-8"))
                except Exception:
                    continue
                # Each rule file may contain multiple rules; filter by date window
                for r in data.get("rules", []):
                    eff_start = r.get("effective_start")
                    eff_end = r.get("effective_end")
                    # Rule applies if service_date falls within [effective_start, effective_end]
                    if eff_start and eff_end:
                        try:
                            in_window = eff_start <= service_date <= eff_end
                        except Exception:
                            in_window = False
                    elif eff_start:
                        in_window = service_date >= eff_start
                    elif eff_end:
                        in_window = service_date <= eff_end
                    else:
                        in_window = True  # no date limits = always in force

                    if in_window:
                        rules.append(r)
                        # also add version_id for provenance
                        r["_rule_version"] = r.get("version_id", "unknown")

        self._rules_cache[key] = rules
        return rules

    # ---- public API -------------------------------------------------------

    def assess(
        self,
        finding_id: str,
        finding_title: str,
        statute_citation: str,
        service_date: str,
    ) -> RebuttalResponse:
        """Return a RebuttalResponse for the given finding.

        *finding_id*: e.g. "PA_SOL_4YEAR"
        *finding_title*: short title
        *statute_citation*: e.g. "42 Pa.C.S. § 5525"
        *service_date*: YYYY-MM-DD of the claim
        """
        rules = self._load_rules_for_date(service_date)

        matched_rule = None
        for r in rules:
            # Match by statute citation substring + finding title keyword
            citation_match = statute_citation in r.get("statute_citation", "").upper()
            title_match = (
                finding_title.upper() in r.get("finding_title", "").upper()
                or finding_id.upper() in r.get("finding_id", "").upper()
            )
            if citation_match or title_match:
                matched_rule = r
                break

        if matched_rule is None:
            # No rule supports this finding → UNABLE_TO_ASSESS
            return RebuttalResponse(
                finding_id=finding_id,
                finding_title=finding_title,
                statute_citation=statute_citation,
                insurer_rebuttal="",
                evidence_to_defeat="",
                missing="no matching rule found in versioned rule set",
                verdict="UNABLE_TO_ASSESS",
            )

        # Build the rebuttal response from the matched rule
        return RebuttalResponse(
            finding_id=finding_id,
            finding_title=finding_title,
            statute_citation=statute_citation,
            insurer_rebuttal=matched_rule.get("insurer_rebuttal", ""),
            evidence_to_defeat=matched_rule.get("evidence_to_defeat", ""),
            missing=matched_rule.get("missing", ""),
            verdict=matched_rule.get("verdict", "UNABLE_TO_ASSESS"),  # never changes
        )

    # ---- bulk assessment --------------------------------------------------

    def batch_assess(
        self,
        findings: List[Dict[str, str]],
        service_dates: Dict[str, str],
    ) -> List[RebuttalResponse]:
        """Assess a list of findings.

        *findings*: list of dicts with keys
            "finding_id", "finding_title", "statute_citation"
        *service_dates*: mapping finding_id → service_date (YYYY-MM-DD)
        """
        results: List[RebuttalResponse] = []
        for f in findings:
            sid = f["finding_id"]
            sdate = service_dates.get(sid, "2024-01-01")  # default if missing
            results.append(
                self.assess(
                    finding_id=sid,
                    finding_title=f["finding_title"],
                    statute_citation=f["statute_citation"],
                    service_date=sdate,
                )
            )
        return results


# ---------------------------------------------------------------------------
# Quick deterministic demo (until versioned rule files are placed at the
# default path, all assessments will return UNABLE_TO_ASSESS)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    rt = RedTeamRebuttal()  # no rules loaded → all UNABLE_TO_ASSESS

    # Example findings (as emitted by audit_engine.py)
    findings = [
        {
            "finding_id": "PA_SOL_4YEAR",
            "finding_title": "PA SOL time-barred",
            "statute_citation": "42 Pa.C.S. § 5525",
        },
        {
            "finding_id": "FIFTY_ONE_R_ECA",
            "finding_title": "501(r) ECA balance-billing prohibition",
            "statute_citation": "45 CFR 149",
        },
    ]

    service_dates = {
        "PA_SOL_4YEAR": "2020-01-15",
        "FIFTY_ONE_R_ECA": "2021-05-10",
    }

    responses = rt.batch_assess(findings, service_dates)
    for r in responses:
        print(f"Finding: {r.finding_id} ({r.finding_title})")
        print(f"  Verdict: {r.verdict}")
        print(f"  Insurer Rebuttal: {r.insurer_rebuttal or '(none)'}")
        print(f"  Evidence to defeat: {r.evidence_to_defeat or '(none)'}")
        print(f"  Missing: {r.missing or '(none)'}")
        print(f"  Statute: {r.statute_citation}")
        print()
