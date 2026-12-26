#!/usr/bin/env python3
"""Basic bill-vs-EOB reconciliation (stdlib-only). Flags over-patient-responsibility and unmatched lines."""
from __future__ import annotations
import argparse, json
from pathlib import Path

def load_lines(p, key):
    obj=json.loads(Path(p).read_text(encoding='utf-8'))
    if isinstance(obj, list): return obj
    if isinstance(obj, dict):
        v=obj.get(key) or obj.get('lines') or []
        return v if isinstance(v,list) else []
    return []

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--bill', required=True)
    ap.add_argument('--eob', required=True)
    args=ap.parse_args(argv)
    bill=load_lines(args.bill,'bill_lines')
    eob=load_lines(args.eob,'eob_lines')
    findings=[]
    # index eob by (code,date)
    idx={}
    for e in eob:
        if not isinstance(e,dict): continue
        k=(str(e.get('code') or e.get('cpt') or ''), str(e.get('date') or e.get('date_of_service') or ''))
        idx.setdefault(k,[]).append(e)
    for b in bill:
        if not isinstance(b,dict): continue
        k=(str(b.get('code') or b.get('cpt') or ''), str(b.get('date') or b.get('date_of_service') or ''))
        matches=idx.get(k,[])
        if not matches:
            findings.append({'code':'BILL_LINE_NOT_IN_EOB','line':k}); continue
        e=matches[0]
        bpr=b.get('patient_responsibility_cents'); epr=e.get('patient_responsibility_cents')
        if isinstance(bpr,int) and isinstance(epr,int) and bpr > epr:
            findings.append({'code':'BILL_EXCEEDS_EOB_PATIENT_RESP','line':k,'bill_cents':bpr,'eob_cents':epr,'delta_cents':bpr-epr})
    print(json.dumps({'ok': not any(f['code']=='BILL_EXCEEDS_EOB_PATIENT_RESP' for f in findings), 'findings':findings, 'bill_lines':len(bill),'eob_lines':len(eob)}, ensure_ascii=False, indent=2))
    return 0
if __name__=='__main__': raise SystemExit(main())
