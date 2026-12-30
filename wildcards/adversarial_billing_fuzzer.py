"""Seeded adversarial synthetic billing fuzzer (stdlib-only).

Uses PA PY2027 rating-area tables (RA1-RA9) and all 67 counties to emit
malformed / edge-case EOB-like claim dicts for CI hardening:
- duplicate lines
- split tax-ID / facility fee anomalies
- out-of-network emergency room surprise bills
- crossed deductibles / accumulator mismatches
- negative/zero/overflow amounts, bad dates, missing fields

Deterministic given (seed, count). No network, no real PHI.
"""
from __future__ import annotations

import random
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List

# PA PY2027 rating areas (RA1-RA9) -> counties (all 67)
RA_COUNTIES: Dict[str, List[str]] = {
    "RA1": ["Crawford", "Clarion", "Erie", "Forest", "McKean", "Mercer", "Venango", "Warren", "Elk"],
    "RA2": ["Cameron", "Potter"],
    "RA3": ["Bradford", "Carbon", "Clinton", "Lackawanna", "Luzerne", "Lycoming", "Monroe", "Pike", "Sullivan", "Susquehanna", "Tioga", "Wayne", "Wyoming"],
    "RA4": ["Allegheny", "Armstrong", "Beaver", "Butler", "Fayette", "Greene", "Indiana", "Lawrence", "Washington", "Westmoreland"],
    "RA5": ["Bedford", "Blair", "Cambria", "Clearfield", "Huntingdon", "Jefferson", "Somerset"],
    "RA6": ["Centre", "Columbia", "Lehigh", "Mifflin", "Montour", "Northampton", "Northumberland", "Schuylkill", "Snyder", "Union"],
    "RA7": ["Adams", "Berks", "Lancaster", "York"],
    "RA8": ["Bucks", "Chester", "Delaware", "Montgomery", "Philadelphia"],
    "RA9": ["Cumberland", "Dauphin", "Franklin", "Fulton", "Juniata", "Lebanon", "Perry"],
}
ALL_COUNTIES: List[str] = sorted([c for counties in RA_COUNTIES.values() for c in counties])
COUNTY_TO_RA: Dict[str, str] = {c: ra for ra, cs in RA_COUNTIES.items() for c in cs}

_CPT_CODES = ["99213", "99214", "99283", "99284", "97110", "73721", "80053", "85025", "93000", "J1885"]
_MODIFIERS = ["", "25", "59", "XE", "26", "TC"]
_CARC_CODES = ["45", "97", "1", "2", "242", "253"]


def _cents(rnd: random.Random, lo: int = 1000, hi: int = 500000) -> int:
    return rnd.randint(lo, hi)


def _money_str(cents: int) -> str:
    return str((Decimal(cents) / Decimal(100)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def generate_case(rnd: random.Random, idx: int) -> Dict[str, Any]:
    county = ALL_COUNTIES[idx % len(ALL_COUNTIES)]
    ra = COUNTY_TO_RA[county]
    billed = _cents(rnd, 5000, 300000)
    allowed = int(billed * rnd.choice([30, 50, 70, 90, 110])) // 100
    paid = int(allowed * rnd.choice([0, 50, 80, 100])) // 100
    patient = max(0, billed - paid)
    cpt = rnd.choice(_CPT_CODES)
    mod = rnd.choice(_MODIFIERS)
    return {
        "case_id": f"FUZZ-{ra}-{idx:05d}",
        "rating_area": ra,
        "county": county,
        "claim_id": f"CLM{idx:05d}",
        "member_id": f"MBR{100000+idx}",
        "lines": [{
            "line_id": "1",
            "cpt": cpt,
            "modifiers": [mod] if mod else [],
            "billed_cents": billed,
            "allowed_cents": allowed,
            "paid_cents": paid,
            "patient_responsibility_cents": patient,
            "units": 1,
            "revenue_code": "0450",
            "place_of_service": rnd.choice(["11", "22", "23"]),
            "tax_id": "123456789",
            "npi": "1234567890",
        }],
        "service_date": f"2026-{1 + (idx % 12):02d}-{1 + (idx % 28):02d}",
        "eob_date": f"2026-{1 + ((idx + 1) % 12):02d}-{1 + ((idx + 5) % 28):02d}",
    }


def mutate_case(rnd: random.Random, case: Dict[str, Any], kind: str) -> Dict[str, Any]:
    c = {**case, "lines": [dict(l) for l in case.get("lines", [])]}
    lines = c["lines"]
    if kind == "duplicate_line" and lines:
        dup = dict(lines[0])
        dup["line_id"] = str(len(lines) + 1)
        lines.append(dup)
        c["mutation"] = "duplicate_line"
    elif kind == "split_tax_id" and lines:
        a = dict(lines[0]); b = dict(lines[0])
        a["line_id"] = "1"; a["tax_id"] = "111111111"; a["billed_cents"] = lines[0]["billed_cents"] // 2
        a["revenue_code"] = "0450"
        b["line_id"] = "2"; b["tax_id"] = "222222222"; b["billed_cents"] = lines[0]["billed_cents"] - a["billed_cents"]
        b["revenue_code"] = "0981"  # prof fee split
        c["lines"] = [a, b]
        c["mutation"] = "split_tax_id_facility_fee"
    elif kind == "oon_emergency_surprise" and lines:
        lines[0]["place_of_service"] = "23"
        lines[0]["network_status"] = "out_of_network"
        lines[0]["billed_cents"] = max(lines[0]["billed_cents"], 250000)
        lines[0]["paid_cents"] = 0
        lines[0]["patient_responsibility_cents"] = lines[0]["billed_cents"]
        lines[0]["emergency"] = True
        c["mutation"] = "oon_emergency_surprise_bill"
    elif kind == "crossed_deductible" and lines:
        lines[0]["deductible_applied_cents"] = lines[0]["billed_cents"]
        lines[0]["paid_cents"] = 0
        lines[0]["patient_responsibility_cents"] = lines[0]["billed_cents"]
        # also apply deductible to a duplicate line (crossed)
        dup = dict(lines[0]); dup["line_id"] = "2"
        lines.append(dup)
        c["mutation"] = "crossed_deductible"
    elif kind == "negative_amount" and lines:
        lines[0]["billed_cents"] = -500
        c["mutation"] = "negative_amount"
    elif kind == "zero_billed_nonzero_paid" and lines:
        lines[0]["billed_cents"] = 0
        lines[0]["paid_cents"] = 5000
        c["mutation"] = "zero_billed_nonzero_paid"
    elif kind == "overflow_amount" and lines:
        lines[0]["billed_cents"] = 10**12
        c["mutation"] = "overflow_amount"
    elif kind == "missing_code" and lines:
        lines[0]["cpt"] = ""
        c["mutation"] = "missing_code"
    elif kind == "bad_date":
        c["service_date"] = "2026-13-40"
        c["mutation"] = "bad_date"
    elif kind == "modifier_dropped" and lines:
        lines[0]["modifiers"] = []  # dropped 25/59
        lines[0]["cpt"] = "99213"
        c["mutation"] = "modifier_dropped"
    c.setdefault("mutation", kind)
    return c


MUTATIONS = [
    "duplicate_line", "split_tax_id", "oon_emergency_surprise", "crossed_deductible",
    "negative_amount", "zero_billed_nonzero_paid", "overflow_amount", "missing_code",
    "bad_date", "modifier_dropped",
]


def generate_corpus(*, seed: int = 42, count: int = 200) -> List[Dict[str, Any]]:
    """Generate a deterministic corpus covering all 67 counties / 9 RAs."""
    if count < 0:
        raise ValueError("count must be >= 0")
    rnd = random.Random(seed)
    out: List[Dict[str, Any]] = []
    # ensure each county appears at least once
    for idx, county in enumerate(ALL_COUNTIES):
        base = generate_case(rnd, idx)
        # force county
        base["county"] = county
        base["rating_area"] = COUNTY_TO_RA[county]
        base["case_id"] = f"FUZZ-{base['rating_area']}-{idx:05d}"
        kind = MUTATIONS[idx % len(MUTATIONS)]
        out.append(mutate_case(rnd, base, kind))
        if len(out) >= count and count >= len(ALL_COUNTIES):
            # we'll fill rest below
            pass
    # fill remaining with random picks
    i = len(out)
    while len(out) < count:
        base = generate_case(rnd, i)
        kind = rnd.choice(MUTATIONS)
        out.append(mutate_case(rnd, base, kind))
        i += 1
    # if count < 67, trim but still deterministic
    return out[:count]


def summarize_corpus(cases: List[Dict[str, Any]]) -> Dict[str, Any]:
    ras = sorted({c.get("rating_area") for c in cases})
    counties = sorted({c.get("county") for c in cases})
    mutations: Dict[str, int] = {}
    for c in cases:
        m = str(c.get("mutation") or "none")
        mutations[m] = mutations.get(m, 0) + 1
    return {
        "count": len(cases),
        "rating_areas": ras,
        "rating_area_count": len(ras),
        "county_count": len(counties),
        "all_67_counties_covered": len(set(counties) & set(ALL_COUNTIES)) == 67,
        "mutation_counts": dict(sorted(mutations.items())),
    }
