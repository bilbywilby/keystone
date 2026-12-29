#!/usr/bin/env python3
"""Build deterministic wildcard proof/attestation bundle JSON."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from wildcards.proof_bundle import build_proof_bundle
from wildcards.common import atomic_write_bytes


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--manifest-path", default="MANIFEST.sha256")
    ap.add_argument("--no-snapshot", action="store_true")
    ap.add_argument("--output", default="-")
    args = ap.parse_args(argv)
    out = build_proof_bundle(repo_root=args.repo_root, manifest_path=args.manifest_path, include_snapshot=not args.no_snapshot)
    text = json.dumps(out, sort_keys=True, ensure_ascii=False, indent=2) + "\n"
    if args.output and args.output != "-":
        atomic_write_bytes(Path(args.output), text.encode("utf-8"))
    else:
        sys.stdout.write(text)
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
