# ==============================================================================
# Health/src/gpci_coverage.py
# GPCI/MPFS Coverage Map & UnverifiedGpciError (Item 3)
# ------------------------------------------------------------------------------
# Purpose:
#   Turn UnverifiedGpciError into a public coverage map: given the verified
#   MPFS/GPCI/NCCI pack data, the engine knows exactly which rating areas and
#   (rating_area, hcpcs_code) pairs it can assess, and which it must refuse to
#   guess.  The audit engine uses this to avoid fabricating FMV/GPCI estimates
#   for unverified areas or codes.
#
# Design (fail-closed, no guessing):
#   - A rating area is *assessable* only if the pack contains verified GPCI
#     data for it.
#   - A (rating_area, hcpcs_code) pair is *assessable* only if the pack
#     contains verified MPFS data for it (which also implies we can compute
#     an FMV).  GPCI alone is not enough to price a code.
#   - Everything else is *refused*: the engine raises UnverifiedGpciError (or
#     emits an MPFS_GPCI_UNVERIFIED finding) rather than guessing with fixed
#     factors.
#
# Zero-dependency stdlib-only.  No PII.  Rating areas and HCPCS codes are
# billing metadata, not patient data.
#
# Run / verify:
#   python3 -m compileall -q Health/src/gpci_coverage.py
#   python3 -m unittest Health.tests.test_gpci_coverage -v
# ==============================================================================
#!/usr/bin/env python3
"""Public GPCI/MPFS coverage map and UnverifiedGpciError (Item 3)."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

#: Valid PA rating areas (per audit engine output schema: ^RA[1-9]$)
VALID_RATING_AREAS: frozenset[str] = frozenset(
    {f"RA{i}" for i in range(1, 10)}
)

#: HCPCS/CPT code shape (5 alphanumeric chars, e.g. 99213)
HCPCS_RE = __import__("re").compile(r"^[A-Z0-9]{5}$")


class UnverifiedGpciError(ValueError):
    """Raised when the engine is asked to assess a rating area or code that
    lacks verified GPCI/MPFS pack data.

    The engine must never guess FMV/GPCI values for unverified areas or
    codes.  Carries the rating area, code (if any), and a human reason so
    callers can emit a refusal finding instead of fabricating an estimate.
    """

    def __init__(
        self,
        message: str,
        *,
        rating_area: Optional[str] = None,
        hcpcs_code: Optional[str] = None,
        reason: str = "no verified GPCI/MPFS pack data",
    ) -> None:
        super().__init__(message)
        self.rating_area = rating_area
        self.hcpcs_code = hcpcs_code
        self.reason = reason

    def to_dict(self) -> Dict[str, Any]:
        return {
            "error": "UnverifiedGpciError",
            "rating_area": self.rating_area,
            "hcpcs_code": self.hcpcs_code,
            "reason": self.reason,
            "message": str(self),
        }


def _normalize_ra(value: Any) -> str:
    ra = str(value).strip().upper()
    if ra not in VALID_RATING_AREAS:
        raise UnverifiedGpciError(
            f"Invalid rating area: {value!r} (must be one of {sorted(VALID_RATING_AREAS)})",
            rating_area=ra,
            reason="invalid rating area",
        )
    return ra


def _normalize_hcpcs(value: Any) -> str:
    code = str(value).strip().upper()
    if not HCPCS_RE.match(code):
        raise UnverifiedGpciError(
            f"Invalid HCPCS/CPT code: {value!r} (must match ^[A-Z0-9]{5}$)",
            hcpcs_code=code,
            reason="invalid HCPCS code",
        )
    return code


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    with open(path, "r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                obj = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_no}: invalid JSON: {exc}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"{path}:{line_no}: JSONL entry must be an object")
            rows.append(obj)
    return rows


def _parse_decimal(row: Dict[str, Any], field: str) -> Optional[Decimal]:
    val = row.get(field)
    if val is None or val == "":
        return None
    if isinstance(val, bool):
        return None
    try:
        return Decimal(str(val).strip())
    except (InvalidOperation, ValueError):
        return None


# ---------------------------------------------------------------------------
# Coverage map
# ---------------------------------------------------------------------------


@dataclass
class CoverageEntry:
    """Assessment status for a single rating area (and optionally code)."""

    rating_area: str
    hcpcs_code: Optional[str]  # None = rating-area-level entry
    assessable: bool
    reason: str
    gpci: Optional[Dict[str, str]] = None   # verified GPCI row, if any
    mpfs: Optional[Dict[str, Any]] = None   # verified MPFS row, if any


@dataclass
class CoverageMap:
    """Public map of assessable vs refused rating areas and codes.

    Built from a verified MPFS/GPCI/NCCI pack directory (or from in-memory
    rows).  The engine consults this before computing FMV/GPCI estimates so
    it never guesses for unverified areas or codes.
    """

    # rating_area -> verified GPCI row
    gpci_by_ra: Dict[str, Dict[str, str]] = field(default_factory=dict)
    # (rating_area, hcpcs_code) -> verified MPFS row
    mpfs_by_pair: Dict[Tuple[str, str], Dict[str, Any]] = field(default_factory=dict)
    # set of (col1, col2) NCCI pairs (informational only)
    ncci_pairs: Set[Tuple[str, str]] = field(default_factory=set)

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------
    @classmethod
    def from_pack_dir(cls, pack_dir: Path | str) -> CoverageMap:
        """Build a coverage map from a verified pack directory.

        Expects gpci.jsonl, mpfs.jsonl, ncci_ptp.jsonl (mirroring
        Health/fixtures/packs_mpfs/<current|prev>/).  Missing files are
        treated as empty (everything refused for that table).
        """
        directory = Path(pack_dir)
        gpci_rows: List[Dict[str, Any]] = []
        mpfs_rows: List[Dict[str, Any]] = []
        ncci_rows: List[Dict[str, Any]] = []

        gpci_path = directory / "gpci.jsonl"
        mpfs_path = directory / "mpfs.jsonl"
        ncci_path = directory / "ncci_ptp.jsonl"

        if gpci_path.is_file():
            gpci_rows = _read_jsonl(gpci_path)
        if mpfs_path.is_file():
            mpfs_rows = _read_jsonl(mpfs_path)
        if ncci_path.is_file():
            ncci_rows = _read_jsonl(ncci_path)

        gpci_by_ra: Dict[str, Dict[str, str]] = {}
        for row in gpci_rows:
            ra = _normalize_ra(row.get("rating_area_or_locality", row.get("locality_or_ra")))
            gpci_by_ra[ra] = {
                "work_gpci": str(row.get("work_gpci", "")),
                "pe_gpci": str(row.get("pe_gpci", "")),
                "mp_gpci": str(row.get("mp_gpci", "")),
                "effective_year": str(row.get("effective_year", "")),
            }

        mpfs_by_pair: Dict[Tuple[str, str], Dict[str, Any]] = {}
        for row in mpfs_rows:
            ra = _normalize_ra(row.get("locality_or_ra", row.get("rating_area_or_locality")))
            code = _normalize_hcpcs(row.get("hcpcs_code", row.get("col1_hcpcs")))
            mpfs_by_pair[(ra, code)] = {
                "conversion_factor": str(row.get("conversion_factor", "")),
                "work_rvu": str(row.get("work_rvu", "")),
                "pe_rvu_fac": str(row.get("pe_rvu_fac", "")),
                "pe_rvu_nonfac": str(row.get("pe_rvu_nonfac", "")),
                "mp_rvu": str(row.get("mp_rvu", "")),
                "status_indicator": str(row.get("status_indicator", "")),
                "modifier": str(row.get("modifier", "")),
            }

        ncci_pairs: Set[Tuple[str, str]] = set()
        for row in ncci_rows:
            c1 = str(row.get("col1_hcpcs", "")).strip().upper()
            c2 = str(row.get("col2_hcpcs", "")).strip().upper()
            if HCPCS_RE.match(c1) and HCPCS_RE.match(c2):
                ncci_pairs.add((c1, c2))

        return cls(
            gpci_by_ra=gpci_by_ra,
            mpfs_by_pair=mpfs_by_pair,
            ncci_pairs=ncci_pairs,
        )

    @classmethod
    def empty(cls) -> CoverageMap:
        """Empty coverage map: every rating area and code is refused."""
        return cls()

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------
    def has_gpci(self, rating_area: str) -> bool:
        return _normalize_ra(rating_area) in self.gpci_by_ra

    def has_mpfs(self, rating_area: str, hcpcs_code: str) -> bool:
        return (_normalize_ra(rating_area), _normalize_hcpcs(hcpcs_code)) in self.mpfs_by_pair

    def is_rating_area_assessable(self, rating_area: str) -> bool:
        """A rating area is assessable only if it has verified GPCI data."""
        return self.has_gpci(rating_area)

    def is_code_assessable(self, rating_area: str, hcpcs_code: str) -> bool:
        """A (rating_area, code) pair is assessable only if it has verified
        MPFS data (GPCI alone is not enough to price a code)."""
        return self.has_mpfs(rating_area, hcpcs_code)

    def gpci_for(self, rating_area: str) -> Optional[Dict[str, str]]:
        return self.gpci_by_ra.get(_normalize_ra(rating_area))

    def mpfs_for(self, rating_area: str, hcpcs_code: str) -> Optional[Dict[str, Any]]:
        return self.mpfs_by_pair.get((_normalize_ra(rating_area), _normalize_hcpcs(hcpcs_code)))

    def assessable_rating_areas(self) -> List[str]:
        return sorted(self.gpci_by_ra.keys())

    def refused_rating_areas(self) -> List[str]:
        """Valid rating areas that have no verified GPCI data (refused to guess)."""
        return sorted(
            ra for ra in VALID_RATING_AREAS if ra not in self.gpci_by_ra
        )

    def assessable_codes(self, rating_area: str) -> List[str]:
        ra = _normalize_ra(rating_area)
        return sorted(code for (r, code) in self.mpfs_by_pair if r == ra)

    def refused_codes(self, rating_area: str) -> List[str]:
        """Codes that are valid HCPCS but have no verified MPFS data for this
        rating area (refused to guess).  Returns codes seen in the MPFS table
        for other areas plus a note; callers typically pass a candidate code
        to is_code_assessable() instead."""
        ra = _normalize_ra(rating_area)
        other_codes = {code for (r, code) in self.mpfs_by_pair if r != ra}
        return sorted(other_codes)

    # ------------------------------------------------------------------
    # Enforcement: raise or return a refusal entry
    # ------------------------------------------------------------------
    def require_rating_area(self, rating_area: str) -> CoverageEntry:
        """Return a CoverageEntry for the rating area, or raise
        UnverifiedGpciError if it is not assessable."""
        ra = _normalize_ra(rating_area)
        if self.has_gpci(ra):
            return CoverageEntry(
                rating_area=ra,
                hcpcs_code=None,
                assessable=True,
                reason="verified GPCI data present",
                gpci=self.gpci_by_ra[ra],
            )
        raise UnverifiedGpciError(
            f"Rating area {ra} is not assessable: no verified GPCI data in pack",
            rating_area=ra,
            reason="no verified GPCI data",
        )

    def require_code(self, rating_area: str, hcpcs_code: str) -> CoverageEntry:
        """Return a CoverageEntry for the (rating_area, code) pair, or raise
        UnverifiedGpciError if it is not assessable."""
        ra = _normalize_ra(rating_area)
        code = _normalize_hcpcs(hcpcs_code)
        if self.has_mpfs(ra, code):
            return CoverageEntry(
                rating_area=ra,
                hcpcs_code=code,
                assessable=True,
                reason="verified MPFS data present",
                gpci=self.gpci_by_ra.get(ra),
                mpfs=self.mpfs_by_pair[(ra, code)],
            )
        # Distinguish: area assessed but code not priced vs area itself refused.
        if self.has_gpci(ra):
            reason = f"no verified MPFS data for code {code} in rating area {ra}"
        else:
            reason = f"no verified GPCI data for rating area {ra} (and no MPFS data for {code})"
        raise UnverifiedGpciError(
            f"Code {code} in rating area {ra} is not assessable: {reason}",
            rating_area=ra,
            hcpcs_code=code,
            reason=reason,
        )

    def entry_for(self, rating_area: str, hcpcs_code: Optional[str] = None) -> CoverageEntry:
        """Return a CoverageEntry (assessable or refused) without raising.

        Use this when you want to render a refusal in a report rather than
        aborting.
        """
        ra = _normalize_ra(rating_area)
        if hcpcs_code is None:
            if self.has_gpci(ra):
                return CoverageEntry(
                    rating_area=ra,
                    hcpcs_code=None,
                    assessable=True,
                    reason="verified GPCI data present",
                    gpci=self.gpci_by_ra[ra],
                )
            return CoverageEntry(
                rating_area=ra,
                hcpcs_code=None,
                assessable=False,
                reason="no verified GPCI data — refused to guess",
            )
        code = _normalize_hcpcs(hcpcs_code)
        if self.has_mpfs(ra, code):
            return CoverageEntry(
                rating_area=ra,
                hcpcs_code=code,
                assessable=True,
                reason="verified MPFS data present",
                gpci=self.gpci_by_ra.get(ra),
                mpfs=self.mpfs_by_pair[(ra, code)],
            )
        if self.has_gpci(ra):
            reason = f"no verified MPFS data for code {code} — refused to guess"
        else:
            reason = "no verified GPCI data for rating area — refused to guess"
        return CoverageEntry(
            rating_area=ra,
            hcpcs_code=code,
            assessable=False,
            reason=reason,
            gpci=self.gpci_by_ra.get(ra),
        )

    # ------------------------------------------------------------------
    # Public coverage report
    # ------------------------------------------------------------------
    def coverage_report(self) -> Dict[str, Any]:
        """Machine-readable public coverage map.

        Returns:
          dict with assessable/refused rating areas and per-area code
          coverage, plus summary counts.
        """
        areas: Dict[str, Any] = {}
        for ra in sorted(VALID_RATING_AREAS):
            gpci = self.gpci_by_ra.get(ra)
            codes_assessable = self.assessable_codes(ra)
            areas[ra] = {
                "rating_area": ra,
                "assessable": self.is_rating_area_assessable(ra),
                "has_gpci": gpci is not None,
                "gpci": gpci,
                "assessable_codes": codes_assessable,
                "assessable_code_count": len(codes_assessable),
                "refused": not self.is_rating_area_assessable(ra),
                "reason": (
                    "verified GPCI data present"
                    if gpci is not None
                    else "no verified GPCI data — refused to guess"
                ),
            }

        assessable_count = sum(1 for a in areas.values() if a["assessable"])
        refused_count = len(areas) - assessable_count
        total_code_pairs = len(self.mpfs_by_pair)

        return {
            "schema_version": "1.0.0",
            "kind": "gpci_coverage_map",
            "valid_rating_areas": sorted(VALID_RATING_AREAS),
            "assessable_rating_areas": self.assessable_rating_areas(),
            "refused_rating_areas": self.refused_rating_areas(),
            "assessable_count": assessable_count,
            "refused_count": refused_count,
            "total_verified_code_pairs": total_code_pairs,
            "areas": areas,
            "policy": "refuse_to_guess",
            "note": "Areas/codes not listed as assessable are refused: the engine will not fabricate GPCI/MPFS estimates for them.",
        }

    def to_markdown(self) -> str:
        report = self.coverage_report()
        lines: List[str] = []
        lines.append("# GPCI/MPFS Coverage Map (Public)")
        lines.append("")
        lines.append(f"- **Policy:** {report['policy']} — refuse to guess; never fabricate estimates.")
        lines.append(f"- **Assessable rating areas:** {report['assessable_count']} of {len(report['valid_rating_areas'])}")
        lines.append(f"- **Refused rating areas:** {report['refused_count']}")
        lines.append(f"- **Verified (rating_area, code) pairs:** {report['total_verified_code_pairs']}")
        lines.append("")
        lines.append("## Assessable Rating Areas (verified GPCI data)")
        lines.append("")
        if report["assessable_rating_areas"]:
            for ra in report["assessable_rating_areas"]:
                area = report["areas"][ra]
                lines.append(f"- **{ra}** — assessable")
                lines.append(f"  - GPCI: work={area['gpci']['work_gpci']} pe={area['gpci']['pe_gpci']} mp={area['gpci']['mp_gpci']} (year {area['gpci']['effective_year']})")
                if area["assessable_codes"]:
                    lines.append(f"  - Assessable codes: {', '.join(area['assessable_codes'])}")
                else:
                    lines.append(f"  - Assessable codes: none (GPCI only, no MPFS pricing — refused to price codes)")
        else:
            lines.append("- None")
        lines.append("")
        lines.append("## Refused Rating Areas (no verified GPCI data — refused to guess)")
        lines.append("")
        if report["refused_rating_areas"]:
            for ra in report["refused_rating_areas"]:
                lines.append(f"- **{ra}** — refused (no verified GPCI data)")
        else:
            lines.append("- None")
        lines.append("")
        lines.append("> Any (rating_area, hcpcs_code) pair not listed as assessable is refused: ")
        lines.append("> the audit engine will emit an MPFS_GPCI_UNVERIFIED finding rather than guess.")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Integration helper: audit-engine MPFS gate
# ---------------------------------------------------------------------------


def mpfs_assessment_or_refusal(
    coverage_map: CoverageMap,
    rating_area: Optional[str],
    hcpcs_code: Optional[str],
) -> Tuple[Optional[CoverageEntry], Optional[UnverifiedGpciError]]:
    """Convenience for the audit engine: assess or refuse.

    Returns (coverage_entry, None) if assessable, or (None, UnverifiedGpciError)
    if refused.  The caller decides whether to raise or emit a refusal finding.
    """
    if rating_area is None or hcpcs_code is None:
        return None, UnverifiedGpciError(
            "rating_area and hcpcs_code are required for MPFS/GPCI assessment",
            rating_area=rating_area,
            hcpcs_code=hcpcs_code,
            reason="missing rating_area or hcpcs_code",
        )
    try:
        entry = coverage_map.require_code(rating_area, hcpcs_code)
        return entry, None
    except UnverifiedGpciError as exc:
        return None, exc


# ---------------------------------------------------------------------------
# CLI smoke test
# ---------------------------------------------------------------------------


def _cli_main() -> None:
    import sys

    pack_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
        "Health/fixtures/packs_mpfs/current"
    )
    cmap = CoverageMap.from_pack_dir(pack_dir)
    print(cmap.to_markdown())


if __name__ == "__main__":
    _cli_main()
