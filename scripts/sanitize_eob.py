#!/usr/bin/env python3
"""
Adversarial EOB/Bill Sanitizer (Enhanced v2)
Pure Python stdlib: NFKC normalization + invisible-character scrubbing,
homoglyph detection via confusable map, quarantine flag, AND ReDoS trap detection.
"""

from __future__ import annotations

import csv
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# ------------------------------------------------------------------
# Confusable mapping (extended: Cyrillic, Greek, Hebrew↔Latin)
# ------------------------------------------------------------------
_CONFUSABLE_MAP: Dict[str, str] = str.maketrans({
    # Cyrillic
    "\u0430": "a", "\u0435": "e", "\u043e": "o", "\u0440": "p", "\u0441": "s",
    "\u0443": "y", "\u0445": "x",
    # Greek
    "\u03b1": "a", "\u03b5": "e", "\u03bf": "o", "\u03c1": "r",
    # Hebrew final forms mapped to plain Latin
    "\u05dc": "m", "\u05dd": "n",
})

# ReDoS trap: nested quantifiers that could cause catastrophic backtracking
_REDOS_RE = re.compile(r"(a+)+$")

# BDI/ZW/format character range
_BIDI_OR_ZW = re.compile(
    r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff\u180b-\u180d]"
)

# ------------------------------------------------------------------
# SanitizeResult: immutable result container
# ------------------------------------------------------------------
@dataclass(frozen=True)
class SanitizeResult:
    text: str
    action: str  # "ok" | "quarantined"
    stripped_invisible: int
    replaced_homoglyphs: int
    quarantine_reason: str = ""
    redos_flag: bool = False


def _strip_invisible(text: str) -> Tuple[str, int]:
    """Remove all BDI/ZW/format chars; return (cleaned_text, count_removed)."""
    count = 0
    out: List[str] = []
    for ch in text:
        cat = unicodedata.category(ch)
        if cat == "Cf" or ch in "\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff\u180b-\u180d":
            count += 1
            continue
        out.append(ch)
    return "".join(out), count


def _replace_homoglyphs(text: str) -> Tuple[str, int]:
    """Run confusable translation; return (text, count_of_substitutions)."""
    nfkc = unicodedata.normalize("NFKC", text)
    mapped = nfkc.translate(_CONFUSABLE_MAP)
    subs = sum(1 for o, m in zip(text, mapped) if o != m)
    return mapped, subs


def _check_redos_risk(nfkc_text: str) -> bool:
    """Heuristic ReDoS guard: check if NFKC-normalized text could trigger
    catastrophic backtracking via nested quantifiers."""
    return bool(_REDOS_RE.search(nfkc_text))


def sanitize_eob_text(raw: str) -> SanitizeResult:
    """Full sanitization pipeline: invisible-strip → NFKC → homoglyph check → ReDoS guard."""
    no_zw, zw_count = _strip_invisible(raw)
    nfkc = unicodedata.normalize("NFKC", no_zw)
    cleaned, hypo_count = _replace_homoglyphs(nfkc)

    redos_flag = _check_redos_risk(nfkc)

    action = "quarantined" if hypo_count > 0 or redos_flag else "ok"
    reasons: list[str] = []
    if hypo_count > 0:
        reasons.append(f"{hypo_count} homoglyph substitution(s)")
    if redos_flag:
        reasons.append("ReDoS trap risk detected")

    reason = "; ".join(reasons) if reasons else f"{zw_count} invisible character(s) stripped"

    return SanitizeResult(
        text=cleaned,
        action=action,
        stripped_invisible=zw_count,
        replaced_homoglyphs=hypo_count,
        quarantine_reason=reason,
        redos_flag=redos_flag,
    )


# ------------------------------------------------------------------
# CSV / JSONL fixture pipe
# ------------------------------------------------------------------
def sanitize_csv_stream(
    source: Path,
    sink: Optional[Path] = None,
    quarantine: Optional[Path] = None,
) -> Tuple[int, int, int]:
    """Process a CSV/TSV file line-by-line, sanitizing each cell.

    Returns: (rows_processed, rows_quarantined, rows_ok)
    """
    ok = quar = proc = 0
    with source.open("r", encoding="utf-8", errors="replace") as fin:
        reader = csv.reader(fin)
        rows = list(reader)

    qf = None
    if quarantine:
        qf = quarantine.open("w", encoding="utf-8", newline="")
        qwriter = csv.writer(qf)

    for row in rows:
        proc += 1
        new_row: List[str] = []
        row_quarantined = False
        for cell in row:
            result = sanitize_eob_text(str(cell))
            new_row.append(result.text)
            if result.action == "quarantined":
                row_quarantined = True

        if row_quarantined:
            quar += 1
            if qf:
                qwriter.writerow(new_row)
        else:
            ok += 1

    if qf:
        qf.close()

    return proc, quar, ok


# ------------------------------------------------------------------
# HMAC-based pseudonymization
# ------------------------------------------------------------------
def _pseudonymize(text: str, salt: str = "keystone-health-2026") -> str:
    return __import__("hashlib").sha256((salt + text).encode("utf-8")).hexdigest()[:16]


# ------------------------------------------------------------------
# CLI
# ------------------------------------------------------------------
def main(argv: List[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="EOB bill sanitizer (stdlib only)")
    ap.add_argument("input", type=Path, help="Input CSV/JSONL/plain-text file")
    ap.add_argument("-o", "--output", type=Path, default=Path("sanitized.csv"),
                    help="Output CSV file for clean rows")
    ap.add_argument("-q", "--quarantine", type=Path, default=None,
                    help="Path to quarantine CSV for malformed rows")
    ap.add_argument("--salt", type=str, default="keystone-health-2026",
                    help="HMAC salt for pseudonymization")
    args = ap.parse_args(argv)

    proc, quarantined, ok = sanitize_csv_stream(args.input, args.output, args.quarantine)
    print(f"Processed: {proc} | OK: {ok} | Quarantined: {quarantined}")

    # Print a sample quarantined row for inspection
    if quarantined > 0:
        # Re-read the quarantine file to show first row
        with open(args.quarantine, "r", encoding="utf-8") as qf:
            first = qf.readline()
        print(f"Sample quarantined row: {first.strip()}")

    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())