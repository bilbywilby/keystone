#!/usr/bin/env python3
"""Fail-closed contradiction check for claim/ledger/packet artifacts (stdlib-only)."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; SRC = ROOT / 'Health' / 'src'
if str(SRC) not in sys.path: sys.path.insert(0, str(SRC))
from unknowns_ledger import load_jsonl  # noqa: E402
from contradiction_detector import detect_contradictions  # noqa: E402

def _load_json(p: Path):
    return json.loads(p.read_text(encoding='utf-8'))

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--claim', type=Path, help='claim audit JSON (uses claim_summary)')
    ap.add_argument('--ledger', type=Path, help='unknowns ledger JSONL')
    ap.add_argument('--packet', type=Path, help='IDR/appeal packet JSON')
    ap.add_argument('--out', type=Path)
    args=ap.parse_args(argv)
    try:
        claim_summary=None
        if args.claim:
            obj=_load_json(args.claim)
            claim_summary=obj.get('claim_summary') if isinstance(obj, dict) else None
        blockers=load_jsonl(args.ledger) if args.ledger else []
        packet=_load_json(args.packet) if args.packet else None
        report=detect_contradictions(claim_summary=claim_summary, blockers=blockers, packet=packet)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr); return 2 if isinstance(exc,(OSError,IOError,json.JSONDecodeError)) else 1
    text=json.dumps(report, indent=2, ensure_ascii=False)+'\n'
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True); tmp=args.out.with_suffix(args.out.suffix+'.tmp'); tmp.write_text(text,encoding='utf-8'); tmp.replace(args.out)
    else: sys.stdout.write(text)
    return 0 if report['status'] == 'OK' else 1

if __name__=='__main__': raise SystemExit(main())
