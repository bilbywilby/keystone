#!/usr/bin/env python3
"""One-command reviewer packet builder (stdlib-only).

Runs fail-closed gates via bundle_reviewer_packet.py:
- letter citation lint (REFERENCES.csv required for .md)
- JSON PII redaction (or --write-redacted-json)
- optional deadline ICS export
- deterministic MANIFEST.sha256
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--references", required=True)
    ap.add_argument("--letter", required=True)
    ap.add_argument("--deadline-json")
    ap.add_argument("--claim-json")
    ap.add_argument("--radar-json")
    ap.add_argument("--write-redacted-json", action="store_true")
    ap.add_argument("--attest", action="store_true")
    args = ap.parse_args(argv)

    root = Path(__file__).resolve().parents[1]
    cmd = [sys.executable, str(root / "scripts/bundle_reviewer_packet.py"), "--out-dir", args.out_dir, "--references", args.references]
    if args.deadline_json:
        cmd += ["--deadline-json", args.deadline_json]
    if args.radar_json:
        cmd += ["--radar-json", args.radar_json]
    if args.write_redacted_json:
        cmd += ["--write-redacted-json"]
    if args.attest:
        cmd += ["--attest"]
    cmd += [args.letter]
    if args.claim_json:
        cmd += [args.claim_json]
    p = subprocess.run(cmd, text=True)
    return p.returncode


if __name__ == "__main__":
    raise SystemExit(main())
