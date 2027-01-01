#!/usr/bin/env python3
"""Robust outlier detector (MAD/IQR) for amounts (stdlib-only)."""
from __future__ import annotations
import argparse, json, statistics
from pathlib import Path


def mad(values):
    med = statistics.median(values)
    dev = [abs(v-med) for v in values]
    return med, statistics.median(dev)


def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--input', required=True)
    ap.add_argument('--field', default='billed_amount')
    ap.add_argument('--threshold', type=float, default=3.5)
    ap.add_argument('--out', required=True)
    args=ap.parse_args(argv)
    rows=json.loads(Path(args.input).read_text())
    vals=[]
    for r in rows:
        try: vals.append(float(r.get(args.field,0)))
        except Exception: pass
    if not vals:
        report={"ok":True,"count":0,"outliers":[]}
    else:
        med, madv = mad(vals)
        denom = (madv*1.4826) or 1.0
        outliers=[]
        for i,r in enumerate(rows):
            try: v=float(r.get(args.field,0))
            except Exception: continue
            score=abs(v-med)/denom
            if score>args.threshold:
                outliers.append({"index":i,"value":v,"robust_z":round(score,4)})
        if len(vals) >= 2:
            qs = statistics.quantiles(vals, n=4)
            q1,q3 = qs[0], qs[2]
            iqr = q3-q1
        else:
            q1,q3 = vals[0], vals[0]
            iqr = 0.0
        report={"ok":True,"count":len(vals),"median":med,"mad":madv,"iqr":iqr,"outliers":outliers}
    Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False)+"\n", encoding='utf-8')
    print(json.dumps({"ok":True,"outliers":len(report.get('outliers',[]))}, ensure_ascii=False))
    return 0

if __name__=='__main__': raise SystemExit(main())
