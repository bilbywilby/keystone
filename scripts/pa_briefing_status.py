#!/usr/bin/env python3
"""Report PA snapshot lifecycle status relative to an as-of date (stdlib-only, no network).

Purpose: show which snapshot windows are upcoming/active/elapsed (hold-harmless, enforcement).
"""
from __future__ import annotations
import argparse, json
from datetime import date
from pathlib import Path

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--snapshot', default='briefings/pa-health-public/2026-12-26.snapshot.json')
    ap.add_argument('--as-of', default=date.today().isoformat())
    args=ap.parse_args(argv)
    as_of=date.fromisoformat(args.as_of)
    obj=json.loads(Path(args.snapshot).read_text(encoding='utf-8'))
    recs=obj if isinstance(obj,list) else [obj]
    out=[]
    for r in recs:
        item={'snapshot_id':r.get('snapshot_id'),'status':r.get('status'),'program':r.get('program')}
        for k in ('effective_date','enforcement_start_date','expiration_date','verified_date'):
            v=r.get(k)
            item[k]=v
            if isinstance(v,str):
                try:
                    d=date.fromisoformat(v)
                    item[f'{k}_days_from_as_of']=(d-as_of).days
                except ValueError:
                    pass
        notes=[]
        exp=r.get('expiration_date'); enf=r.get('enforcement_start_date')
        if r.get('status')=='HOLD_HARMLESS' and isinstance(exp,str):
            d=date.fromisoformat(exp); notes.append('hold_harmless_elapsed' if as_of>d else 'hold_harmless_active_or_upcoming')
        if isinstance(enf,str):
            d=date.fromisoformat(enf); notes.append('enforcement_reached' if as_of>=d else 'enforcement_not_reached')
        item['notes']=notes
        out.append(item)
    print(json.dumps({'as_of':as_of.isoformat(),'items':out}, indent=2, ensure_ascii=False))
    return 0

if __name__=='__main__':
    raise SystemExit(main())
