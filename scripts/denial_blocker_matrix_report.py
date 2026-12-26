#!/usr/bin/env python3
"""Generate denial-code x blocker co-occurrence matrix (stdlib-only, no telemetry).

Exit codes: 0 ok, 1 validation, 2 I/O/usage.
"""
from __future__ import annotations
import argparse, csv, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "Health" / "src"
if str(SRC) not in sys.path: sys.path.insert(0, str(SRC))
from unknowns_ledger import load_jsonl  # noqa: E402
from denial_blocker_matrix import build_denial_blocker_matrix  # noqa: E402

def _refuse(p: Path):
    if p.exists() and (p.is_symlink() or not p.is_file()): raise ValueError(f"refusing non-regular/symlink path: {p}")

def load_denials(path: Path):
    _refuse(path); text = path.read_text(encoding='utf-8')
    try:
        obj=json.loads(text)
        if isinstance(obj,list): return obj
        if isinstance(obj,dict) and isinstance(obj.get('denials'),list): return obj['denials']
        raise ValueError('denials JSON must be list or {denials:[...]}')
    except json.JSONDecodeError:
        return [json.loads(l) for l in text.splitlines() if l.strip()]

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--ledger', required=True, type=Path)
    ap.add_argument('--denials', required=True, type=Path)
    ap.add_argument('--k', type=int, default=5)
    ap.add_argument('--out-json', type=Path)
    ap.add_argument('--out-csv', type=Path)
    args=ap.parse_args(argv)
    try:
        _refuse(args.ledger)
        report=build_denial_blocker_matrix(denials=load_denials(args.denials), blockers=load_jsonl(args.ledger), k=args.k)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2 if isinstance(exc,(OSError,IOError,json.JSONDecodeError)) else 1
    if args.out_json:
        args.out_json.parent.mkdir(parents=True, exist_ok=True); tmp=args.out_json.with_suffix(args.out_json.suffix+'.tmp')
        tmp.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8'); tmp.replace(args.out_json)
    if args.out_csv:
        args.out_csv.parent.mkdir(parents=True, exist_ok=True); tmp=args.out_csv.with_suffix(args.out_csv.suffix+'.tmp')
        with tmp.open('w',encoding='utf-8',newline='') as fh:
            w=csv.DictWriter(fh, fieldnames=['denial_code','artifact_type','term_domain','count','count_display','suppressed','k'])
            w.writeheader()
            for row in report['rows']: w.writerow(row)
        tmp.replace(args.out_csv)
    sys.stdout.write(json.dumps({'status':'OK','rows':report['row_count'],'k':report['k']}, sort_keys=True)+'\n')
    return 0

if __name__=='__main__': raise SystemExit(main())
