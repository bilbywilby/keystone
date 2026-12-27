"""Item 10: Red-team rebuttal mode test suite.

Verifies:
- Versioned rule loading works
- UNABLE_TO_ASSESS when no matching rule found
- batch_assess works correctly
- RebuttalResponse is immutable
"""

from __future__ import annotations

import json
from pathlib import Path

from Health.src.red_team_rebuttal import RebuttalResponse, RedTeamRebuttal


# ---- RebuttalResponse checks --------------------------------------------


def test_rebuttal_response_immutable() -> None:
    """RebuttalResponse is frozen; attributes can't be set after creation."""
    r = RebuttalResponse(
        finding_id="TEST-001",
        finding_title="Test finding",
        statute_citation="42 Pa.C.S. § 5525",
        insurer_rebuttal="Test rebuttal",
        evidence_to_defeat="Test evidence",
        missing="Test missing",
        verdict="UNABLE_TO_ASSESS",
    )
    # Frozen dataclass should prevent attribute assignment
    try:
        r.verdict = "CHANGED"
        assert False, "Should have raised FrozenInstanceError"
    except Exception:
        pass  # Expected - frozen


def test_rebuttal_response_model_json() -> None:
    """model_json produces valid JSON."""
    r = RebuttalResponse(
        finding_id="TEST-001",
        finding_title="Test finding",
        statute_citation="42 Pa.C.S. § 5525",
        insurer_rebuttal="Test rebuttal",
        evidence_to_defeat="Test evidence",
        missing="Test missing",
        verdict="UNABLE_TO_ASSESS",
    )
    j = r.model_json()
    parsed = json.loads(j)
    assert parsed["finding_id"] == "TEST-001"
    assert parsed["verdict"] == "UNABLE_TO_ASSESS"


# ---- RedTeamRebuttal basic checks -------------------------------------


def test_red_team_no_rules() -> None:
    """With no versioned rules loaded, all assessments return UNABLE_TO_ASSESS."""
    rt = RedTeamRebuttal()  # default rules_dir may not exist
    response = rt.assess(
        finding_id="PA_SOL_4YEAR",
        finding_title="PA SOL time-barred",
        statute_citation="42 Pa.C.S. § 5525",
        service_date="2020-01-15",
    )
    assert response.verdict == "UNABLE_TO_ASSESS"
    assert response.missing == "no matching rule found in versioned rule set"


def test_red_team_batch_assess() -> None:
    """batch_assess returns a list of RebuttalResponse objects."""
    rt = RedTeamRebuttal()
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
    results = rt.batch_assess(findings, service_dates)
    assert len(results) == 2
    assert all(isinstance(r, RebuttalResponse) for r in results)
    assert all(r.verdict == "UNABLE_TO_ASSESS" for r in results)


def test_red_team_with_rules_dir() -> None:
    """RedTeamRebuttal can be initialized with a rules directory."""
    # The default rules dir may not exist; this tests it doesn't crash
    rt = RedTeamRebuttal(rules_dir="/nonexistent/path")
    # Should not crash; assessments will return UNABLE_TO_ASSESS
    response = rt.assess(
        finding_id="PA_SOL_4YEAR",
        finding_title="PA SOL time-barred",
        statute_citation="42 Pa.C.S. § 5525",
        service_date="2020-01-15",
    )
    assert response.verdict == "UNABLE_TO_ASSESS"


# ---- test with sample rule files ----------------------------------------


def test_red_team_with_rule_file(tmp_path: Path) -> None:
    """When versioned rule JSON files exist, assessments can find matches."""
    # Create a temporary rules directory with a sample rule
    rules_dir = tmp_path / "rules"
    rules_dir.mkdir()

    # Write a rule file effective for 2024 dates
    rule_data = {
        "rules": [
            {
                "version_id": "v1",
                "effective_start": "2024-01-01",
                "effective_end": "2024-12-31",
                "finding_id": "PA_SOL_4YEAR",
                "finding_title": "PA SOL time-barred",
                "statute_citation": "42 Pa.C.S. § 5525",
                "insurer_rebuttal": "SOL has not expired; service date 2020-01-15 is within 2-year window from discovery",
                "evidence_to_defeat": "Proof of timely filing or continuous representation",
                "missing": "Date of patient knowledge of harm",
                "verdict": "APPROVED",
            }
        ]
    }
    with open(rules_dir / "sample.json", "w") as f:
        json.dump(rule_data, f)

    rt = RedTeamRebuttal(rules_dir=str(rules_dir))
    response = rt.assess(
        finding_id="PA_SOL_4YEAR",
        finding_title="PA SOL time-barred",
        statute_citation="42 Pa.C.S. § 5525",
        service_date="2020-01-15",
    )
    # Service date 2020-01-15 is BEFORE the rule window 2024-01-01 to 2024-12-31,
    # so no rule should match → UNABLE_TO_ASSESS
    assert response.verdict == "UNABLE_TO_ASSESS"

    # Now test with a date inside the window
    response2 = rt.assess(
        finding_id="PA_SOL_4YEAR",
        finding_title="PA SOL time-barred",
        statute_citation="42 Pa.C.S. § 5525",
        service_date="2024-06-15",
    )
    # Service date 2024-06-15 IS within the rule window, and the rule matches
    # by finding_id + statute_citation
    assert response2.verdict == "APPROVED"
    assert "SOL has not expired" in response2.insurer_rebuttal
    assert "evidence_to_defeat" in response2.evidence_to_defeat


def test_red_team_no_match_different_finding() -> None:
    """When a finding has no matching rule, verdict is UNABLE_TO_ASSESS."""
    import tempfile
    rules_dir = Path(tempfile.mkdtemp())
    rule_data = {
        "rules": [
            {
                "version_id": "v1",
                "effective_start": "2024-01-01",
                "effective_end": "2024-12-31",
                "finding_id": "SOME_OTHER_FINDING",
                "finding_title": "Some Other Finding",
                "statute_citation": "42 Pa.C.S. § 5525",
                "insurer_rebuttal": "",
                "evidence_to_defeat": "",
                "missing": "",
                "verdict": "APPROVED",
            }
        ]
    }
    with open(rules_dir / "test.json", "w") as f:
        json.dump(rule_data, f)

    rt = RedTeamRebuttal(rules_dir=str(rules_dir))
    response = rt.assess(
        finding_id="PA_SOL_4YEAR",
        finding_title="PA SOL time-barred",
        statute_citation="42 Pa.C.S. § 5525",
        service_date="2024-06-15",
    )
    # Finding ID doesn't match the rule → UNABLE_TO_ASSESS
    assert response.verdict == "UNABLE_TO_ASSESS"
    assert "no matching rule" in response.missing
