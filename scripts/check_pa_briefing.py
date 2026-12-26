#!/usr/bin/env python3
"""Fail-closed checks for PA health briefing markdown + snapshot JSON consistency.

Purpose:
  Prevent briefing drift: validate snapshot JSONs and ensure key 2027 thresholds/terms
  remain present in the human-readable briefing markdown.
Use case:
  python3 scripts/check_pa_briefing.py --as-of 2026-12-26
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BRIEF_DIR = ROOT / "briefings" / "pa-health-public"
MD_FILES = [BRIEF_DIR / "2026-12-26.md", BRIEF_DIR / "latest.md"]
SNAP_FILES = [BRIEF_DIR / "2026-12-26.snapshot.json", BRIEF_DIR / "latest.snapshot.json"]

# Minimal required markers (EN/ES + key mutable thresholds) to catch accidental deletions/drift.
REQUIRED_MARKERS = [
    "Aid Paid Pending",
    "Ayuda Pagada Pendiente",
    "Hold-Harmless Phase",
    "Período de Gracia / Sin Penalización",
    "January 1, 2027 through June 30, 2027",
    "80 hours/month",
    "1 month** for expansion adults",
    "2 months** for other Medicaid recipients",
    "90 days** post-termination",
    "60-day** Special Enrollment Period",
    "45 CFR § 147.136",
    "$2,000** for requests filed on/after **January 1, 2027**",
    "Sobre Rosado",
]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--as-of", default="2026-12-26")
    ap.add_argument("--max-age-days", type=int, default=365)
    args = ap.parse_args(argv)

    findings: list[dict] = []

    for p in MD_FILES + SNAP_FILES:
        if p.is_symlink():
            findings.append({"code": "SYMLINK_REFUSED", "severity": "ERROR", "file": str(p), "message": "symlink refused"})
        elif not p.exists():
            findings.append({"code": "MISSING_FILE", "severity": "ERROR", "file": str(p), "message": "required briefing file missing"})

    # Validate snapshots via the canonical validator.
    # Validate each file individually (latest is a copy; validating both together would trip duplicate-ID guard).
    dated_snap = BRIEF_DIR / "2026-12-26.snapshot.json"
    latest_snap = BRIEF_DIR / "latest.snapshot.json"
    for snap in [dated_snap, latest_snap]:
        if not snap.exists() or snap.is_symlink():
            continue
        cmd = [sys.executable, str(ROOT / "scripts" / "validate_pa_snapshots.py"), str(snap), "--as-of", args.as_of, "--max-age-days", str(args.max_age_days)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        try:
            payload = json.loads(proc.stdout or "{}")
        except json.JSONDecodeError:
            payload = {"valid": False, "error": "validator returned non-JSON", "stdout": (proc.stdout or "")[-500:], "stderr": (proc.stderr or "")[-500:]}
        if proc.returncode != 0 or not payload.get("valid", False):
            findings.append({"code": "SNAPSHOT_VALIDATION_FAILED", "severity": "ERROR", "file": str(snap.relative_to(ROOT)), "message": "validate_pa_snapshots.py failed", "detail": payload})
        else:
            for f in payload.get("findings", []):
                if f.get("severity") == "WARN":
                    findings.append(f)
    if dated_snap.exists() and latest_snap.exists() and not dated_snap.is_symlink() and not latest_snap.is_symlink():
        if dated_snap.read_bytes() != latest_snap.read_bytes():
            findings.append({"code": "LATEST_SNAPSHOT_DRIFT", "severity": "ERROR", "file": str(latest_snap.relative_to(ROOT)), "message": "latest.snapshot.json differs from 2026-12-26.snapshot.json"})

    # Markdown marker sync check.
    for md in MD_FILES:
        if not md.exists() or md.is_symlink():
            continue
        text = md.read_text(encoding="utf-8")
        for marker in REQUIRED_MARKERS:
            if marker not in text:
                findings.append({"code": "MISSING_MARKER", "severity": "ERROR", "file": str(md.relative_to(ROOT)), "message": f"missing required marker: {marker}"})
    # Dated/latest parity check (rolling latest must match dated snapshot).
    if (BRIEF_DIR / "2026-12-26.md").exists() and (BRIEF_DIR / "latest.md").exists():
        if (BRIEF_DIR / "2026-12-26.md").read_bytes() != (BRIEF_DIR / "latest.md").read_bytes():
            findings.append({"code": "LATEST_MD_DRIFT", "severity": "ERROR", "file": "briefings/pa-health-public/latest.md", "message": "latest.md differs from 2026-12-26.md"})

    ok = not any(f.get("severity") == "ERROR" for f in findings)
    out = {"valid": ok, "as_of": args.as_of, "files_checked": [str(p.relative_to(ROOT)) for p in MD_FILES + SNAP_FILES], "findings": findings}
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
