#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
from wildcards.dispute_letter_composer import compose_from_jsonl

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--ledger', required=True)
    ap.add_argument('--out-letter', required=True)
    ap.add_argument('--out-receipt')
    ap.add_argument('--claim-id', required=True)
    ap.add_argument('--billed-cents', type=int, required=True)
    ap.add_argument('--strict-raise', action='store_true')
    args = ap.parse_args(argv)
    res = compose_from_jsonl(Path(args.ledger), Path(args.out_letter), claim_id=args.claim_id, billed_cents=args.billed_cents, strict_raise=args.strict_raise, output_receipt_path=Path(args.out_receipt) if args.out_receipt else None)
    print(json.dumps(res['receipt'], sort_keys=True, ensure_ascii=False))
    return 0 if not res.get('blocked') else 2

if __name__ == '__main__':
    raise SystemExit(main())
