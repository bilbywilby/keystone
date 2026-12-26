#!/usr/bin/env python3
"""Generate deterministic blocker action queue from unknowns ledger (stdlib-only)."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; SRC = ROOT / 'Health' / 'src'
if str(SRC) not in sys.path: sys.path.insert(0, str(SRC))
from unknowns_ledger import load_jsonl  # noqa: E402
from action_queue import build_action_queue  # noqa: E402

def main(argv=None):
    ap=argparse.ArgumentParser(); ap.add_argument('--ledger', required=True, type=Path); ap.add_argument('--out', type=Path)
    args=ap.parse_args(argv)
    try:
        report=build_action_queue(load_jsonl(args.ledger))
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr); return 2 if isinstance(exc,(OSError,IOError,json.JSONDecodeError)) else 1
    text=json.dumps(report, indent=2, ensure_ascii=False)+'\n'
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True); tmp=args.out.with_suffix(args.out.suffix+'.tmp'); tmp.write_text(text,encoding='utf-8'); tmp.replace(args.out)
    else: sys.stdout.write(text)
    return 0

if __name__=='__main__': raise SystemExit(main())
