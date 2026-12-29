#!/usr/bin/env python3
"""Verify a kh.vault.selective_disclosure.v1 bundle (fail-closed)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wildcards.selective_disclosure import BundleValidationError, load_selective_disclosure_bundle  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Verify selective disclosure bundle")
    p.add_argument("bundle")
    p.add_argument("--max-bytes", type=int, default=4 * 1024 * 1024)
    p.add_argument("--require-consistency-proof", action="store_true")
    args = p.parse_args(argv)
    try:
        v = load_selective_disclosure_bundle(
            args.bundle,
            max_bytes=args.max_bytes,
            require_consistency_proof=args.require_consistency_proof,
        )
    except BundleValidationError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, sort_keys=True))
        return 2
    except Exception as exc:
        print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"}, sort_keys=True))
        return 1
    print(json.dumps({"ok": True, "vault_id": v.vault_id, "tree_size": v.tree_size, "checkpoint_seq": v.checkpoint_seq, "merkle_root": v.merkle_root.hex(), "disclosures": len(v.disclosures)}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
