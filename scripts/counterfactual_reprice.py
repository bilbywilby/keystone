#!/usr/bin/env python3
"""Counterfactual repricing scaffold (stdlib-only, deterministic)."""
from __future__ import annotations
import argparse, json
from pathlib import Path

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--input', required=True)
    ap.add_argument('--from-multiplier', type=float, required=True)
    ap.add_argument('--to-multiplier', type=float, required=True)
    ap.add_argument('--out', required=True)
    args=ap.parse_args(argv)
    rows=json.loads(Path(args.input).read_text())
    out=[]
    for r in rows:
        base=float(r.get('allowed_amount') or r.get('billed_amount') or 0)
        from_amt=round(base*args.from_multiplier,2)
        to_amt=round(base*args.to_multiplier,2)
        out.append({**r,'counterfactual_from':from_amt,'counterfactual_to':to_amt,'delta':round(to_amt-from_amt,2)})
    Path(args.out).write_text(json.dumps({'ok':True,'rows':out}, indent=2, ensure_ascii=False)+"\n", encoding='utf-8')
    print(json.dumps({'ok':True,'rows':len(out)}, ensure_ascii=False)); return 0
if __name__=='__main__': raise SystemExit(main())
