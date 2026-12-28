#!/usr/bin/env python3
"""Quarantine rows with missing/unknown critical codes instead of dropping silently (stdlib-only)."""
from __future__ import annotations
import argparse, json
from pathlib import Path

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--input', required=True)
    ap.add_argument('--out-good', required=True)
    ap.add_argument('--out-quarantine', required=True)
    ap.add_argument('--required-fields', default='carc_code,code')
    args=ap.parse_args(argv)
    rows=json.loads(Path(args.input).read_text(encoding='utf-8'))
    req=[x.strip() for x in args.required_fields.split(',') if x.strip()]
    good=[]; bad=[]
    for i,r in enumerate(rows if isinstance(rows,list) else []):
        if not isinstance(r,dict):
            bad.append({'index':i,'reason':'NOT_OBJECT','row':r}); continue
        missing=[k for k in req if r.get(k) in (None,'',[])]
        (bad if missing else good).append({**r,'_quarantine_reasons':missing,'_index':i} if missing else r)
    Path(args.out_good).write_text(json.dumps(good, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    Path(args.out_quarantine).write_text(json.dumps(bad, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    print(json.dumps({'ok':True,'input_rows':len(rows) if isinstance(rows,list) else 0,'good':len(good),'quarantined':len(bad)}, ensure_ascii=False))
    return 0
if __name__=='__main__': raise SystemExit(main())
