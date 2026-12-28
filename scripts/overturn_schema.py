#!/usr/bin/env python3
"""Validate signed outcome bundles and find reversal patterns (Item 8).

Reads a JSONL donation store of signed outcome bundles, verifies each
signature, and aggregates reversal patterns (overturn/reduction rates) by
issuer and CARC code.  Results are only reported when the group meets the
minimum sample size (default 30); smaller groups are flagged as below
threshold so they can be suppressed before publishing.

No PII, no bills, no network.  Stdlib-only.

Use case:
  python3 scripts/overturn_schema.py \
      --store Health/resources/outcome_donations.jsonl \
      --key my-donation-key \
      --find-patterns --min-sample 30

  python3 scripts/overturn_schema.py \
      --store Health/resources/outcome_donations.jsonl \
      --key my-donation-key \
      --issuer PAYER-TOKEN-A --carc-code CO-16

Exit codes:
  0 = success
  1 = verification / validation error
  2 = usage / I/O error
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Health"))
sys.path.insert(0, str(ROOT / "Health" / "src"))

from src.overturn_schema import (  # noqa: E402
    DEFAULT_DONATION_STORE,
    DEFAULT_MIN_SAMPLE,
    InvalidBundleError,
    OutcomeBundle,
    UnsignedBundleError,
    find_reversal_patterns,
    load_donations,
    load_secret_key,
    verify_bundle,
)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Verify signed outcome bundles and find reversal patterns by issuer/CARC."
    )
    ap.add_argument(
        "--store",
        default=str(DEFAULT_DONATION_STORE),
        help="JSONL donation store path.",
    )
    ap.add_argument("--key", default=None, help="Signing secret (or set OVERTURN_DONATION_KEY).")
    ap.add_argument("--key-file", default=None, help="Path to a file containing the signing secret.")
    ap.add_argument(
        "--find-patterns",
        action="store_true",
        help="Aggregate reversal patterns by (issuer, carc_code).",
    )
    ap.add_argument(
        "--issuer", default=None, help="Filter patterns to this issuer token."
    )
    ap.add_argument(
        "--carc-code", default=None, help="Filter patterns to this CARC code."
    )
    ap.add_argument(
        "--min-sample",
        type=int,
        default=DEFAULT_MIN_SAMPLE,
        help="Minimum sample size before reporting rates (default 30).",
    )
    ap.add_argument(
        "--format",
        choices=["json", "text"],
        default="text",
        help="Output format for --find-patterns.",
    )
    return ap


def main(argv=None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)

    try:
        key = load_secret_key(args.key, Path(args.key_file) if args.key_file else None)
    except ValueError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 2

    store = Path(args.store)
    if not store.is_file():
        print(json.dumps({"ok": False, "error": f"donation store not found: {store}"}))
        return 2

    bundles = load_donations(store)
    verification_errors = []
    for b in bundles:
        try:
            verify_bundle(b, key)
        except (UnsignedBundleError, InvalidBundleError) as exc:
            verification_errors.append({"bundle_id": b.bundle_id, "error": str(exc)})

    if verification_errors:
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": f"{len(verification_errors)} bundle(s) failed verification",
                    "errors": verification_errors,
                },
                ensure_ascii=False,
            )
        )
        return 1

    if args.find_patterns:
        patterns = find_reversal_patterns(
            bundles, issuer=args.issuer, carc_code=args.carc_code, min_sample=args.min_sample
        )
        if args.format == "json":
            print(
                json.dumps(
                    {
                        "ok": True,
                        "bundles_verified": len(bundles),
                        "min_sample": args.min_sample,
                        "patterns": [p.to_dict() for p in patterns],
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
        else:
            print(f"Verified bundles: {len(bundles)}  (min sample: {args.min_sample})")
            print()
            if not patterns:
                print("No patterns found.")
            for p in patterns:
                status = "OK" if p.meets_threshold else "BELOW_THRESHOLD"
                print(
                    f"[{status}] {p.issuer} / {p.carc_code}  n={p.total}"
                )
                print(f"      outcomes: {dict(sorted(p.outcomes.items()))}")
                if p.meets_threshold:
                    print(
                        f"      overturn_rate={p.overturn_rate}  "
                        f"reduction_rate={p.reduction_rate}"
                    )
                else:
                    print("      (rates withheld: below minimum sample size)")
                print()
    else:
        print(
            json.dumps(
                {"ok": True, "bundles_verified": len(bundles)},
                ensure_ascii=False,
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
