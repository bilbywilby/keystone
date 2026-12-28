#!/usr/bin/env python3
"""Donate a dispute outcome as a signed offline bundle (Item 8).

Create an outcome donation bundle (no PII, no bills), sign it with HMAC-SHA256,
and append it to the local JSONL donation store.  Bundles can later be analyzed
by scripts/overturn_schema.py to find reversal patterns by issuer and CARC
without collecting any bills.

Use case:
  python3 scripts/donate_outcome.py \
      --bundle-id DON-001 --issuer PAYER-TOKEN-A --carc-code CO-16 \
      --outcome overturned --key my-donation-key \
      --store Health/resources/outcome_donations.jsonl

Exit codes:
  0 = bundle signed and appended
  1 = validation error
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
    InvalidBundleError,
    OutcomeBundle,
    append_donation,
    load_secret_key,
    make_bundle,
    sign_bundle,
    verify_bundle,
)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Donate a dispute outcome as a signed offline bundle (no PII, no bills)."
    )
    ap.add_argument("--bundle-id", required=True, help="Opaque bundle identifier.")
    ap.add_argument("--issuer", required=True, help="Pseudonymized issuer/payer token (not a raw name).")
    ap.add_argument("--carc-code", required=True, help="CARC code, e.g. CO-16.")
    ap.add_argument(
        "--outcome",
        required=True,
        choices=["reduced", "overturned", "denied", "ignored", "other"],
        help="Dispute outcome.",
    )
    ap.add_argument("--hcpcs-code", default=None, help="Optional HCPCS/CPT code.")
    ap.add_argument("--rating-area", default=None, help="Optional PA rating area (RA1-RA9).")
    ap.add_argument("--service-date", default=None, help="Optional date of service (YYYY-MM-DD).")
    ap.add_argument("--outcome-details", default=None, help="Optional short note (no PII).")
    ap.add_argument("--key-id", default="donation-v1", help="Signing key identifier.")
    ap.add_argument("--key", default=None, help="Signing secret (or set OVERTURN_DONATION_KEY).")
    ap.add_argument("--key-file", default=None, help="Path to a file containing the signing secret.")
    ap.add_argument(
        "--store",
        default=str(DEFAULT_DONATION_STORE),
        help="JSONL donation store path.",
    )
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="Build and verify the bundle without appending to the store.",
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

    try:
        bundle = make_bundle(
            bundle_id=args.bundle_id,
            issuer=args.issuer,
            carc_code=args.carc_code,
            outcome=args.outcome,
            hcpcs_code=args.hcpcs_code,
            rating_area=args.rating_area,
            service_date=args.service_date,
            outcome_details=args.outcome_details,
            key_id=args.key_id,
        )
        bundle = sign_bundle(bundle, key)
        verify_bundle(bundle, key)  # self-check before storing
    except (ValueError, InvalidBundleError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1

    if args.dry_run:
        print(json.dumps({"ok": True, "dry_run": True, "bundle": bundle.to_dict()}))
        return 0

    try:
        store = append_donation(bundle, Path(args.store))
    except OSError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 2

    print(
        json.dumps(
            {
                "ok": True,
                "bundle_id": bundle.bundle_id,
                "store": str(store),
                "signature": bundle.signature,
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
