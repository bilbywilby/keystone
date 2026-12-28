#!/usr/bin/env python3
"""Emit evidence gap checklist from a case JSON (stdlib-only)."""
from __future__ import annotations
import argparse, json
from pathlib import Path

DEFAULT_REQUIRED=['REF-EOB','REF-BILL','REF-DENIAL']
def main(argv=None):
    ap=argparse.ArgumentParser(); ap.add_argument('--input', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--requirements', default='', help='Optional evidence_gap_requirements.json')
    args=ap.parse_args(argv)
    case=json.loads(Path(args.input).read_text(encoding='utf-8'))
    present=set()
    for k in ('references','evidence','docs'):
        v=case.get(k)
        if isinstance(v,list): present.update(str(x).strip().upper() for x in v if str(x).strip())
        elif isinstance(v,dict): present.update(str(x).strip().upper() for x in v.keys())
    required=list(DEFAULT_REQUIRED)
    if args.requirements:
        req=json.loads(Path(args.requirements).read_text(encoding='utf-8'))
        if isinstance(req,dict) and isinstance(req.get('required'), list): required=[str(x) for x in req['required']]
    missing=[r for r in required if r.upper() not in present]
    report={'ok':True,'required':required,'present':sorted(present),'missing':missing,'missing_count':len(missing)}
    Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    print(json.dumps({'ok':True,'missing':len(missing)}, ensure_ascii=False)); return 0
if __name__=='__main__': raise SystemExit(main())
