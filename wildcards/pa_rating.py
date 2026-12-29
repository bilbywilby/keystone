"""PA PY2027 rating-area registry (RA1-RA9) with fail-closed lookup (stdlib-only).

Multipliers are configuration inputs. Do not treat defaults as verified PID
PY2027 GPCI/rating-area factors unless they are loaded from a verified pack.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Dict, Mapping

__all__ = [
    "RatingArea",
    "RatingAreaRegistry",
    "PA_RA_CODES",
    "default_registry",
]

PA_RA_CODES = ("RA1", "RA2", "RA3", "RA4", "RA5", "RA6", "RA7", "RA8", "RA9")

# Placeholder defaults only. Replace/load from verified PY2027 pack before use in audits.
_DEFAULT_MULTIPLIERS = {
    "RA1": "1.000",
    "RA2": "0.960",
    "RA3": "0.980",
    "RA4": "0.990",
    "RA5": "0.970",
    "RA6": "0.950",
    "RA7": "1.010",
    "RA8": "1.020",
    "RA9": "0.940",
}


def _to_decimal(value: object, field: str) -> Decimal:
    try:
        d = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{field} is not a valid decimal: {value!r}") from exc
    if not d.is_finite() or d <= 0:
        raise ValueError(f"{field} must be a positive finite decimal: {value!r}")
    return d


def _norm_code(code: object) -> str:
    if not isinstance(code, str):
        raise ValueError(f"rating area code must be a string, got {type(code)!r}")
    norm = code.strip().upper()
    if not norm:
        raise ValueError("rating area code must not be empty")
    return norm


@dataclass(frozen=True)
class RatingArea:
    code: str
    multiplier: Decimal
    provenance: str = "UNVERIFIED_PLACEHOLDER"


class RatingAreaRegistry:
    """Fail-closed PA rating-area multiplier lookup."""

    def __init__(self, areas: Mapping[str, RatingArea], *, source: str = "UNVERIFIED_PLACEHOLDER"):
        self._areas: Dict[str, RatingArea] = {}
        for code, area in areas.items():
            norm = _norm_code(code)
            if norm not in PA_RA_CODES:
                raise ValueError(f"unknown rating area: {norm}")
            if area.code != norm:
                raise ValueError(f"rating area code mismatch: key={norm} area.code={area.code}")
            self._areas[norm] = area
        missing = [c for c in PA_RA_CODES if c not in self._areas]
        if missing:
            raise ValueError(f"missing rating areas: {missing}")
        self.source = source

    @classmethod
    def from_multipliers(cls, multipliers: Mapping[str, object], *, source: str = "UNVERIFIED_PLACEHOLDER") -> "RatingAreaRegistry":
        areas = {}
        for raw_code, raw_mult in multipliers.items():
            code = _norm_code(raw_code)
            areas[code] = RatingArea(code=code, multiplier=_to_decimal(raw_mult, f"multiplier[{code}]"), provenance=source)
        return cls(areas, source=source)

    @classmethod
    def py2027_default(cls) -> "RatingAreaRegistry":
        """Default RA1-RA9 registry (placeholder values; replace with verified pack)."""
        return cls.from_multipliers(_DEFAULT_MULTIPLIERS, source="UNVERIFIED_PLACEHOLDER")

    def multiplier_for(self, code: object) -> Decimal:
        norm = _norm_code(code)
        area = self._areas.get(norm)
        if area is None:
            raise ValueError(f"unknown rating area: {norm}")
        return area.multiplier

    def area_for(self, code: object) -> RatingArea:
        norm = _norm_code(code)
        area = self._areas.get(norm)
        if area is None:
            raise ValueError(f"unknown rating area: {norm}")
        return area

    def as_dict(self) -> Dict[str, str]:
        return {code: str(self._areas[code].multiplier) for code in PA_RA_CODES}
