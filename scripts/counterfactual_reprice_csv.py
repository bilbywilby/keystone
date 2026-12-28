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

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--input', required=True)
    ap.add_argument('--localities', default=str(Path(__file__).resolve().parents[1]/'Health/resources/LOCALITY_GPCI_REFERENCE.csv'))
    ap.add_argument('--from-locality', required=True)
    ap.add_argument('--to-locality', required=True)
    ap.add_argument('--out', required=True)
    args=ap.parse_args(argv)
    locs=load_localities(Path(args.localities))
    a=locs[args.from_locality]; b=locs[args.to_locality]
    rows=json.loads(Path(args.input).read_text())
    out=[]
    for r in rows:
        base=float(r.get('allowed_amount') or r.get('billed_amount') or 0)
        # simplified: use PE GPCI as locality-sensitive factor for scaffold
        fa=float(a['gpci_pe']); fb=float(b['gpci_pe'])
        out.append({**r,'from_locality':args.from_locality,'to_locality':args.to_locality,'from_factor':fa,'to_factor':fb,'counterfactual_from':round(base*fa,2),'counterfactual_to':round(base*fb,2),'delta':round(base*(fb-fa),2),'reference_source':a.get('source')})
    Path(args.out).write_text(json.dumps({'ok':True,'rows':out,'note':'Simplified PE-GPCI factor scaffold; verify with full RVU/CF formula before use.'}, indent=2, ensure_ascii=False)+"\n", encoding='utf-8')
    print(json.dumps({'ok':True,'rows':len(out)}, ensure_ascii=False)); return 0
if __name__=='__main__': raise SystemExit(main())
