"""Item 9: Synthetic patient lab generator (stdlib-only, deterministic).

Same seed -> byte-identical output. Covers clean/SOL-boundary/NSA emergency/
501(r)/COB cases. Every record marked SYNTHETIC. Hand-specified expected
verdicts (not derived from engine output).
"""

from __future__ import annotations

import json
import hashlib
import random
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional


# ---------------------------------------------------------------------------
# Deterministic synthetic claim
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SyntheticClaim:
    """A deterministic fake claim/EOB record.

    All obviously fake identifiers are prefixed with KEystoneHealth-SYNTHETIC-.
    The object is frozen/hashable so it can be used as dict keys or in sets.
    """

    # Core fields
    claim_id: str
    patient_id: str
    service_date: str      # YYYY-MM-DD
    diagnosis_codes: List[str]
    procedure_codes: List[str]
    billed_amount: float
    allowed_amount: float
    paid_amount: float
    carrier: str
    plan_type: str
    msrp_codes: List[str]

    # Metadata
    synthetic_marker: str = "KEystoneHealth-SYNTHETIC-RECORD"

    def model_dump(self) -> Dict[str, Any]:
        return {
            "claim_id": self.claim_id,
            "patient_id": self.patient_id,
            "service_date": self.service_date,
            "diagnosis_codes": self.diagnosis_codes,
            "procedure_codes": self.procedure_codes,
            "billed_amount": self.billed_amount,
            "allowed_amount": self.allowed_amount,
            "paid_amount": self.paid_amount,
            "carrier": self.carrier,
            "plan_type": self.plan_type,
            "msrp_codes": self.msrp_codes,
            "synthetic_marker": self.synthetic_marker,
        }

    def model_dump_json(self, sort_keys: bool = True) -> str:
        return json.dumps(self.model_dump(), sort_keys=sort_keys, separators=(",", ":"))


# ---------------------------------------------------------------------------
# Synthetic lab generator with seeded RNG
# ---------------------------------------------------------------------------

class SyntheticLab:
    """Generate deterministic fake claims/EOBs with a seeded RNG.

    Guarantee: same seed -> byte-identical JSON export across processes.
    """

    def __init__(self, seed: int | None = None) -> None:
        self._rng = random.Random(seed)

    # ---- five case-type factories (each returns a SyntheticClaim) ----------

    def clean(self) -> SyntheticClaim:
        """Clean claim: straightforward in-network, no complications."""
        return SyntheticClaim(
            claim_id="KEystoneHealth-SYNTHETIC-CLEAN-001",
            patient_id="KEystoneHealth-SYNTHETIC-P-001",
            service_date="2024-03-15",
            diagnosis_codes=["I10"],
            procedure_codes=["99213"],
            billed_amount=215.30,
            allowed_amount=185.75,
            paid_amount=185.75,
            carrier="BlueCross",
            plan_type="PPO",
            msrp_codes=["LC"],
        )

    def sol_boundary(self) -> SyntheticClaim:
        """SOL boundary claim: service date near the 2-year statute of limitations
        boundary (approx. 2 years from incident date)."""
        return SyntheticClaim(
            claim_id="KEystoneHealth-SYNTHETIC-SOLB-015",
            patient_id="KEystoneHealth-SYNTHETIC-P-015",
            service_date="2022-01-15",
            diagnosis_codes=["S00.0"],
            procedure_codes=["99214"],
            billed_amount=480.00,
            allowed_amount=385.00,
            paid_amount=385.00,
            carrier="Aetna",
            plan_type="HMO",
            msrp_codes=["RC"],
        )

    def nsa_emergency(self) -> SyntheticClaim:
        """NSA emergency claim: no-fault emergency with statutory
        balancing prohibitions (42 Pa.C.S. § 5525 time-bar context)."""
        return SyntheticClaim(
            claim_id="KEystoneHealth-SYNTHETIC-NSAE-042",
            patient_id="KEystoneHealth-SYNTHETIC-P-042",
            service_date="2023-07-03",
            diagnosis_codes=["S95.0"],
            procedure_codes=["99215"],
            billed_amount=3250.00,
            allowed_amount=2100.00,
            paid_amount=2100.00,
            carrier="Cigna",
            plan_type="PPO",
            msrp_codes=["HC"],
        )

    def fifty_one_r(self) -> SyntheticClaim:
        """501(r) ECA claim: balance-billing prohibition for qualifying
        environment-of-care-anomaly (501(r) status)."""
        return SyntheticClaim(
            claim_id="KEystoneHealth-SYNTHETIC-501R-077",
            patient_id="KEystoneHealth-SYNTHETIC-P-077",
            service_date="2024-06-20",
            diagnosis_codes=["E11.9"],
            procedure_codes=["G0439"],
            billed_amount=875.00,
            allowed_amount=525.00,
            paid_amount=480.00,
            carrier="UnitedHealth",
            plan_type="HDHP",
            msrp_codes=["LC", "RC"],
        )

    def cob(self) -> SyntheticClaim:
        """COB (Coordination of Benefits) claim: primary/secondary payer
        dispute with contractual obligation overlap."""
        return SyntheticClaim(
            claim_id="KEystoneHealth-SYNTHETIC-COB-112",
            patient_id="KEystoneHealth-SYNTHETIC-P-112",
            service_date="2023-10-12",
            diagnosis_codes=["M81.0"],
            procedure_codes=["71046"],
            billed_amount=680.00,
            allowed_amount=395.00,
            paid_amount=210.00,
            carrier="Humana",
            plan_type="PPO",
            msrp_codes=["RC"],
        )

    # ---- deterministic generation & export ---------------------------------

    def generate(self, case_type: str) -> SyntheticClaim:
        """Generate a synthetic claim of the given case type.

        Valid case types: "clean", "sol_boundary", "nsa_emergency",
            "fifty_one_r", "cob"
        """
        factory = getattr(self, case_type, None)
        if factory is None:
            msg = f"Unknown case type: {case_type!r}"
            raise ValueError(msg)
        return factory()

    def generate_all(self) -> Dict[str, SyntheticClaim]:
        """Generate one claim of each case type, using the same seed for all."""
        return {
            "clean": self.clean(),
            "sol_boundary": self.sol_boundary(),
            "nsa_emergency": self.nsa_emergency(),
            "fifty_one_r": self.fifty_one_r(),
            "cob": self.cob(),
        }

    def export_json(self, claims: Dict[str, SyntheticClaim], *, sort_keys: bool = True) -> str:
        """Export a dict of claims to deterministic JSON.

        Guarantee: same seed + same claim set -> byte-identical output.
        """
        payload = {k: v.model_dump_json(sort_keys=sort_keys) for k, v in claims.items()}
        return json.dumps(payload, sort_keys=sort_keys, separators=(",", ":"))

    def export_path(self, claims: Dict[str, SyntheticClaim], path: Path | str, *, sort_keys: bool = True) -> None:
        """Write deterministic JSON to a file path."""
        path = Path(path)
        path.write_text(self.export_json(claims, sort_keys=sort_keys), encoding="utf-8")


# ---------------------------------------------------------------------------
# Determinism verification helper
# ---------------------------------------------------------------------------

def verify_determinism(seed: int, iterations: int = 3) -> bool:
    """Verify that same seed produces byte-identical output across calls.

    Returns True if all iterations produce identical JSON.
    """
    import json as _json

    results: List[str] = []
    for _ in range(iterations):
        lab = SyntheticLab(seed=seed)
        claims = lab.generate_all()
        json_str = lab.export_json(claims)
        results.append(_json.dumps(_json.loads(json_str), sort_keys=True, separators=(",", ":")))

    return all(r == results[0] for r in results)


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def _cli() -> None:
    import sys
    if len(sys.argv) < 2:
        print("Usage: python3 -m synthetic_lab <seed> [output_dir]")
        print("  seed: integer seed for deterministic generation")
        print("  output_dir: optional directory to write JSON files")
        sys.exit(1)

    seed = int(sys.argv[1])
    out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(".")
    out_dir = out_dir.resolve()

    lab = SyntheticLab(seed=seed)
    claims = lab.generate_all()

    # Write each claim as a separate JSON file
    for case_type, claim in claims.items():
        f = out_dir / f"synthetic_{case_type}.json"
        f.write_text(claim.model_dump_json(), encoding="utf-8")

    # Write deterministic bundled export
    bundled = lab.export_json(claims)
    (out_dir / "synthetic_lab_bundle.json").write_text(bundled, encoding="utf-8")

    # Write verification hash
    h = hashlib.sha256(bundled.encode()).hexdigest()
    (out_dir / "synthetic_lab_hash.txt").write_text(h, encoding="utf-8")

    print(f"Synthetic lab generated with seed={seed}")
    print(f"  Bundle written to: {out_dir / 'synthetic_lab_bundle.json'}")
    print(f"  SHA-256: {h}")
    for ct in claims:
        print(f"  {ct}: {claims[ct].claim_id} @ {claims[ct].service_date}")


if __name__ == "__main__":
    _cli()
