#!/usr/bin/env python3
"""Counterfactual repricing using pinned locality reference CSV (stdlib-only)."""
from __future__ import annotations
import argparse, csv, json
from pathlib import Path

def load_localities(path: Path):
    out={}
    with path.open(newline='', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            out[str(row['locality_code']).strip()] = row
    return out

def _factor(row: dict, mode: str) -> float:
    # Transparent approximation modes only. Full Medicare payment requires RVU components by code.
    if mode == 'pe':
        return float(row['gpci_pe'])
    if mode == 'gpci-weighted':
        # Approximate locality index using common component weights (work 50.866%, PE 44.839%, MP 4.295%) normalized.
        # This is an approximation for scenario comparison, not an official CMS payment amount.
        w_work, w_pe, w_mp = 0.50866, 0.44839, 0.04295
        return (w_work*float(row['gpci_work']) + w_pe*float(row['gpci_pe']) + w_mp*float(row['gpci_mp']))
    raise SystemExit(f'unknown mode: {mode}')

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--input', required=True)
    ap.add_argument('--localities', default=str(Path(__file__).resolve().parents[1]/'Health/resources/LOCALITY_GPCI_REFERENCE.csv'))
    ap.add_argument('--from-locality', required=True)
    ap.add_argument('--to-locality', required=True)
    ap.add_argument('--mode', choices=['pe','gpci-weighted'], default='pe')
    ap.add_argument('--out', required=True)
    args=ap.parse_args(argv)
    locs=load_localities(Path(args.localities))
    a=locs[args.from_locality]; b=locs[args.to_locality]
    rows=json.loads(Path(args.input).read_text())
    out=[]
    for r in rows:
        base=float(r.get('allowed_amount') or r.get('billed_amount') or 0)
        fa=_factor(a, args.mode); fb=_factor(b, args.mode)
        out.append({**r,'from_locality':args.from_locality,'to_locality':args.to_locality,'from_factor':round(fa,6),'to_factor':round(fb,6),'mode':args.mode,'counterfactual_from':round(base*fa,2),'counterfactual_to':round(base*fb,2),'delta':round(base*(fb-fa),2),'reference_source':a.get('source')})
    Path(args.out).write_text(json.dumps({'ok':True,'mode':args.mode,'rows':out,'note':'Approximate locality-factor comparison only; verify with full RVU/CF formula and current CMS files before use.'}, indent=2, ensure_ascii=False)+"\n", encoding='utf-8')
    print(json.dumps({'ok':True,'rows':len(out),'mode':args.mode}, ensure_ascii=False)); return 0
if __name__=='__main__': raise SystemExit(main())
