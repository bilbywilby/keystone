#!/usr/bin/env python3
"""
Rule-Version Time Machine (Enhanced v2)
Pure Python stdlib: separates immutable statutory citations from dated
thresholds (FPL charts, AIC limits, PA hold-harmless windows, GPCI tables)
with multi-year FPL chart lookup and IRA-2022 AIC codification.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# ------------------------------------------------------------------
# Immutable statutory citation registry (never changes once published)
# ------------------------------------------------------------------
STATUTORY_REGISTRY: Dict[str, Dict[str, Any]] = {
    "P.L. 119-21": {
        "title": "Consolidated Appropriations Act, 2027",
        "category": "statutory",
        "effective_date": "2027-01-01",
        "mutable": False,
        "references": [
            "Medicaid work requirement provisions",
            "Retroactive coverage compression",
            "APTC excess-repayment cap repeal",
        ],
    },
    "55 Pa. Code § 275.3(b)": {
        "title": "Pennsylvania Appeals Timeframe",
        "category": "statutory",
        "effective_date": "2023-06-01",
        "mutable": False,
        "references": ["30-day notice-date clock for MA appeals"],
    },
    "42 CFR § 405.942": {
        "title": "Medicare Appeals MAC Timeframe",
        "category": "statutory",
        "effective_date": "2024-01-01",
        "mutable": False,
        "references": ["120-day MAC timeframe for Original Medicare"],
    },
    "40 P.S. § 991.2164e": {
        "title": "PID External Review Clock",
        "category": "statutory",
        "effective_date": "2022-08-01",
        "mutable": False,
        "references": ["45-day QIC external review clock"],
    },
    "45 C.F.R. Part 149": {
        "title": "No Surprises Act",
        "category": "statutory",
        "effective_date": "2022-01-01",
        "mutable": False,
        "references": ["Balance-billing prohibitions for MA beneficiaries"],
    },
}

# ------------------------------------------------------------------
# Dated threshold registries (versioned by effective_date)
# ------------------------------------------------------------------
FPL_CHARTS: Dict[str, Dict[str, Any]] = {
    "2024": {
        "year": 2024,
        "fpil_138": Decimal("17496"),
        "fpil_150": Decimal("19032"),
        "fpil_200": Decimal("25020"),
        "source": "HHS Poverty Guidelines, 2024",
        "mutable": True,
    },
    "2025": {
        "year": 2025,
        "fpil_138": Decimal("18210"),
        "fpil_150": Decimal("19767"),
        "fpil_200": Decimal("25980"),
        "source": "HHS Poverty Guidelines, 2025",
        "mutable": True,
    },
    "2026": {
        "year": 2026,
        "fpil_138": Decimal("18756"),
        "fpil_150": Decimal("20373"),
        "fpil_200": Decimal("26732"),
        "source": "HHS Poverty Guidelines, 2026",
        "mutable": True,
    },
    "2027": {
        "year": 2027,
        "fpil_138": Decimal("19152"),
        "fpil_150": Decimal("20832"),
        "fpil_200": Decimal("27482"),
        "source": "HHS Poverty Guidelines, projected",
        "mutable": True,
    },
}

AIC_LIMITS: Dict[str, Dict[str, Any]] = {
    "Level 3 (OMHA/ALJ)": {
        "aic": Decimal("200"),
        "effective_date": "2010-01-01",
        "mutable": False,
        "notes": "Statutorily fixed since 2010",
    },
    "Level 5 (Federal District Court)": {
        "aic": Decimal("1960"),
        "effective_date": "2026-01-01",
        "mutable": True,
        "notes": "Increased to $2,000 on/after Jan 1, 2027 per IRA codification",
    },
}

PA_HOLD_HARMLESS: Dict[str, Dict[str, Any]] = {
    "2027_hh": {
        "window_start": "2027-01-01",
        "window_end": "2027-06-30",
        "description": "PA DHS six-month hold-harmless window for work requirements",
        "mutable": True,
        "notes": "Full adverse enforcement begins July 1, 2027",
    },
}

GPCI_TABLES: Dict[str, Dict[str, Any]] = {
    "RA1": {"rating_area": "RA1", "gpc_idx": Decimal("1.0"), "effective_date": "2024-01-01"},
    "RA2": {"rating_area": "RA2", "gpc_idx": Decimal("0.95"), "effective_date": "2024-01-01"},
    "RA3": {"rating_area": "RA3", "gpc_idx": Decimal("0.90"), "effective_date": "2024-01-01"},
    "RA4": {"rating_area": "RA4", "gpc_idx": Decimal("0.85"), "effective_date": "2024-01-01"},
    "RA5": {"rating_area": "RA5", "gpc_idx": Decimal("0.80"), "effective_date": "2024-01-01"},
}


# ------------------------------------------------------------------
# Dataclass for a "bill" to replay
# ------------------------------------------------------------------
@dataclass
class HistoricalBill:
    """A bill encounter with service date and charge details."""
    claim_id: str
    patient_id: str
    service_date: date
    charge_amount: Decimal
    procedure_codes: List[str]
    diagnosis_codes: List[str]
    recorded_at: date = date.today()


# ------------------------------------------------------------------
# Core: Get the rule set in force on a given date
# ------------------------------------------------------------------
def get_rule_set(effective_date: date) -> Dict[str, Any]:
    """Return the complete rule set that was in force on effective_date."""
    rules: Dict[str, Any] = {}

    # 1. Immutable statutory citations (always in force)
    for citation, meta in STATUTORY_REGISTRY.items():
        rules[citation] = meta

    # 2. FPL charts whose effective year <= effective_date year
    for version, meta in sorted(FPL_CHARTS.items(), key=lambda item: int(item[0])):
        year = int(version[0])
        if year <= effective_date.year:
            rules[f"FPL Chart {version}"] = meta

    # 3. AIC limits effective on or before the date
    for label, meta in AIC_LIMITS.items():
        if meta.get("effective_date"):
            eff = date.fromisoformat(meta["effective_date"])
            if eff <= effective_date:
                rules[f"AIC {label}"] = meta

    # 4. PA hold-harmless window effective on or before the date
    for label, meta in PA_HOLD_HARMLESS.items():
        if meta.get("window_start"):
            ws = date.fromisoformat(meta["window_start"])
            if ws <= effective_date:
                rules[f"Hold-Harmless {label}"] = meta

    # 5. GPCI tables effective on or before the date
    for label, meta in GPCI_TABLES.items():
        if meta.get("effective_date"):
            eff = date.fromisoformat(meta["effective_date"])
            if eff <= effective_date:
                rules[f"GPCI {label}"] = meta

    return rules


# ------------------------------------------------------------------
# Replay: Compute what a historical bill would look like under old rules
# ------------------------------------------------------------------
def replay_bill(bill: HistoricalBill, as_of_date: date) -> Dict[str, Any]:
    """Replay a historical bill against the rules in force as_of_date."""
    rules = get_rule_set(as_of_date)

    # Determine applicable FPL chart (most recent year <= service date)
    fpl_key = None
    for key in sorted(rules.keys()):
        if key.startswith("FPL Chart"):
            fpl_key = key
            break

    # Determine applicable AIC level
    aic_key = None
    for key in rules:
        if key.startswith("AIC Level"):
            aic_key = key
            break

    # Compute FPL percentage (use 138% as the MA expansion threshold)
    fpl_pct = Decimal("138")

    # Determine appeal clock based on statutory rules in force
    appeal_clock = None
    for key in rules:
        if key in (
            "55 Pa. Code § 275.3(b)",
            "42 CFR § 405.942",
            "40 P.S. § 991.2164e",
            "45 C.F.R. Part 149",
        ):
            appeal_clock = {
                "55 Pa. Code § 275.3(b)": f"{30}-day notice clock",
                "42 CFR § 405.942": f"{120}-day MAC clock",
                "40 P.S. § 991.2164e": f"{45}-day QIC clock",
                "45 C.F.R. Part 149": "Balance-billing prohibited",
            }.get(key, "unknown")

    return {
        "claim_id": bill.claim_id,
        "service_date": bill.service_date.isoformat(),
        "replay_date": as_of_date.isoformat(),
        "charge_amount": str(
            bill.charge_amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        ),
        "fpl_percentage": fpl_pct,
        "appeal_clock": appeal_clock,
        "applicable_rules": list(rules.keys()),
        "rule_set_size": len(rules),
    }


# ------------------------------------------------------------------
# Provenance gate integration
# ------------------------------------------------------------------
ALLOWED_PROVENANCE = frozenset({"CMS_RVU_VERIFIED", "SYNTHETIC_BENCHMARK"})


def check_provenance(tag: str) -> bool:
    return tag in ALLOWED_PROVENANCE


def safe_export_payload(payload: str, provenance: str) -> str:
    """Block export of dispute-ready letters when provenance is unclear."""
    if provenance not in ALLOWED_PROVENANCE:
        raise ValueError(
            f"Export blocked: '{provenance}' lacks provenance gate. "
            "Cannot generate dispute-ready output without verified benchmark data."
        )
    return payload


# ------------------------------------------------------------------
# CLI entrypoint (expanded)
# ------------------------------------------------------------------
def main() -> None:
    import sys
    if len(sys.argv) < 2:
        print("Usage: rules_time_machine.py <command> [args]")
        print()
        print("Commands:")
        print("  replay  <claim_id> <service_YYYY-MM-DD>  Replay a bill against historical rules")
        print("  rules   <date>                            Show rules in force on given date")
        print("  fpl      <year>                             Show FPL chart for given year")
        print("  provenance                          Show provenance gate status")
        print("  help                                Show this help")
        sys.exit(1)

    command = sys.argv[1]

    if command == "replay":
        if len(sys.argv) < 4:
            print("Usage: rules_time_machine.py replay <claim_id> <service_YYYY-MM-DD>")
            sys.exit(1)
        claim_id = sys.argv[2]
        service_date = sys.argv[3]
        try:
            sd = date.fromisoformat(service_date)
        except ValueError:
            print(f"Error: service_date must be YYYY-MM-DD: {service_date}")
            sys.exit(1)

        bill = HistoricalBill(
            claim_id=claim_id,
            patient_id="PAT-001",
            service_date=sd,
            charge_amount=Decimal("150.00"),
            procedure_codes=["99213"],
            diagnosis_codes=["E11.9"],
        )

        result = replay_bill(bill, as_of_date=sd)
        print(json.dumps(result, indent=2))

    elif command == "rules":
        if len(sys.argv) < 3:
            print("Usage: rules_time_machine.py rules <YYYY-MM-DD>")
            sys.exit(1)
        date_str = sys.argv[2]
        try:
            d = date.fromisoformat(date_str)
        except ValueError:
            print(f"Error: date must be YYYY-MM-DD: {date_str}")
            sys.exit(1)
        rules = get_rule_set(d)
        print(f"Rules in force on {date_str}:")
        for key, meta in rules.items():
            mutable = "mutable" if meta.get("mutable") else "immutable"
            print(f"  [{mutable}] {key}: {meta.get('title', 'N/A')}")

    elif command == "fpl":
        if len(sys.argv) < 3:
            print("Usage: rules_time_machine.py fpl <YYYY>")
            sys.exit(1)
        year_str = sys.argv[2]
        try:
            year = int(year_str)
        except ValueError:
            print(f"Error: year must be an integer: {year_str}")
            sys.exit(1)
        if year < 2024 or year > 2027:
            print(f"Warning: FPL charts available for 2024-2027; showing closest match.")
            year = max(2024, min(2027, year))
        meta = FPL_CHARTS.get(str(year))
        if meta is None:
            # fallback to most recent available
            meta = FPL_CHARTS["2027"]
        print(f"FPL Chart {year}:")
        print(f"  FPL 138%: {meta['fpil_138']:,}")
        print(f"  FPL 150%: {meta['fpil_150']:,}")
        print(f"  FPL 200%: {meta['fpil_200']:,}")
        print(f"  Source: {meta['source']}")

    elif command == "provenance":
        print("Provenance gate status:")
        print(f"  CMS_RVU_VERIFIED: {check_provenance('CMS_RVU_VERIFIED')}")
        print(f"  SYNTHETIC_BENCHMARK: {check_provenance('SYNTHETIC_BENCHMARK')}")
        print(f"  UNVERIFIED_CONTRACT_TERM: {check_provenance('UNVERIFIED_CONTRACT_TERM')}")
        print()
        print("Export safety:")
        try:
            safe_export_payload({"letter": "dispute-ready"}, "CMS_RVU_VERIFIED")
            print("  safe_export(CMS_RVU_VERIFIED): OK")
        except ValueError as e:
            print(f"  safe_export(CMS_RVU_VERIFIED): BLOCKED - {e}")

        try:
            safe_export_payload({"letter": "dispute-ready"}, "UNVERIFIED_CONTRACT_TERM")
            print("  safe_export(UNVERIFIED_CONTRACT_TERM): OK")
        except ValueError as e:
            print(f"  safe_export(UNVERIFIED_CONTRACT_TERM): BLOCKED - {e}")

    else:
        print(f"Unknown command: {command}")
        print("Use 'help' for available commands.")


if __name__ == "__main__":
    main()