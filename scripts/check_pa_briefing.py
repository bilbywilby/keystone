#!/usr/bin/env python3
"""Fail-closed PA briefing parity and threshold marker gate (stdlib only).

Purpose:
  Prevent briefing drift: enforce dated/latest parity (bytes/SHA-256), validate the
  canonical dated snapshot JSON, and ensure key 2027 EN/ES/threshold markers remain.
Use case:
  python3 scripts/check_pa_briefing.py --as-of 2026-12-26
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import hmac
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BRIEF_DIR = ROOT / "briefings" / "pa-health-public"

REQUIRED_MARKERS = (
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
)


def _read_regular_nofollow(path: Path) -> bytes:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(str(path), flags)
    try:
        st = os.fstat(fd)
        if not os.path.samestat(st, os.lstat(str(path))):
            raise RuntimeError(f"path changed during open: {path}")
        if (st.st_mode & 0o170000) != 0o100000:
            raise RuntimeError(f"not a regular file: {path}")
        chunks: list[bytes] = []
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            chunks.append(chunk)
        return b"".join(chunks)
    finally:
        os.close(fd)


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _check_parity(dated: Path, latest: Path, label: str, findings: list[dict]) -> bytes:
    try:
        dated_bytes = _read_regular_nofollow(dated)
    except Exception as exc:
        findings.append({"code": "READ_FAILED", "severity": "ERROR", "file": str(dated), "message": f"{label} dated: {exc}"})
        return b""
    try:
        latest_bytes = _read_regular_nofollow(latest)
    except Exception as exc:
        findings.append({"code": "READ_FAILED", "severity": "ERROR", "file": str(latest), "message": f"{label} latest: {exc}"})
        return dated_bytes
    d_hash = _sha256_hex(dated_bytes)
    l_hash = _sha256_hex(latest_bytes)
    if not hmac.compare_digest(d_hash, l_hash):
        findings.append({"code": "PARITY_MISMATCH", "severity": "ERROR", "file": str(latest), "message": f"{label} parity mismatch (dated={d_hash[:12]} latest={l_hash[:12]})"})
    return dated_bytes


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--as-of", default="2026-12-26")
    ap.add_argument("--max-age-days", type=int, default=365)
    ap.add_argument("--briefing-dir", default=str(BRIEF_DIR.relative_to(ROOT)))
    args = ap.parse_args(argv)

    try:
        dt.date.fromisoformat(args.as_of)
    except ValueError:
        print(json.dumps({"valid": False, "error": f"invalid --as-of: {args.as_of}"}, indent=2))
        return 2

    bdir = (ROOT / args.briefing_dir).resolve()
    dated_md = bdir / f"{args.as_of}.md"
    latest_md = bdir / "latest.md"
    dated_snap = bdir / f"{args.as_of}.snapshot.json"
    latest_snap = bdir / "latest.snapshot.json"

    findings: list[dict] = []
    files_checked = [dated_md, latest_md, dated_snap, latest_snap]

    for p in files_checked:
        if not p.exists() and not p.is_symlink():
            findings.append({"code": "MISSING_FILE", "severity": "ERROR", "file": str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p), "message": "required briefing file missing"})

    # 1) Byte/SHA-256 parity + O_NOFOLLOW regular-file checks before validator call.
    md_bytes = _check_parity(dated_md, latest_md, "markdown", findings) if dated_md.exists() and latest_md.exists() else b""
    _check_parity(dated_snap, latest_snap, "snapshot", findings)

    # 2) Validate only the canonical dated snapshot so duplicate-ID detection stays intact.
    validator = ROOT / "scripts" / "validate_pa_snapshots.py"
    if validator.is_file() and dated_snap.exists() and not any(f["severity"] == "ERROR" and f["code"] in {"READ_FAILED", "PARITY_MISMATCH"} for f in findings):
        cmd = [sys.executable, str(validator), str(dated_snap), "--as-of", args.as_of, "--max-age-days", str(args.max_age_days)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        try:
            payload = json.loads(proc.stdout or "{}")
        except json.JSONDecodeError:
            payload = {"valid": False, "error": "validator returned non-JSON", "stdout": (proc.stdout or "")[-500:], "stderr": (proc.stderr or "")[-500:]}
        if proc.returncode != 0 or not payload.get("valid", False):
            findings.append({"code": "SNAPSHOT_VALIDATION_FAILED", "severity": "ERROR", "file": str(dated_snap.relative_to(ROOT)), "message": "validate_pa_snapshots.py failed", "detail": payload})
        else:
            for f in payload.get("findings", []):
                if f.get("severity") == "WARN":
                    findings.append(f)

    # 3) Required EN/ES + threshold markers in canonical markdown.
    if md_bytes:
        md_text = md_bytes.decode("utf-8", errors="replace")
        for marker in REQUIRED_MARKERS:
            if marker not in md_text:
                findings.append({"code": "MISSING_MARKER", "severity": "ERROR", "file": str(dated_md.relative_to(ROOT)), "message": f"missing required marker: {marker}"})

    valid = not any(f.get("severity") == "ERROR" for f in findings)
    out = {
        "valid": valid,
        "as_of": args.as_of,
        "files_checked": [str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p) for p in files_checked],
        "findings": findings,
    }
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if valid else 1


if __name__ == "__main__":
    raise SystemExit(main())
