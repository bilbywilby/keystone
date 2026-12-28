#!/usr/bin/env python3
"""Attach plain-language glossary entries for codes found in text/JSON (stdlib-only)."""
from __future__ import annotations
import argparse, json, re
from pathlib import Path

DEFAULT = {
 'CARC':'Claim Adjustment Reason Code used on remittance/EOBs.',
 'RARC':'Remittance Advice Remark Code providing extra claim context.',
 'EOB':'Explanation of Benefits from the insurer.',
 'OON':'Out-of-network provider/facility.',
 'NSA':'No Surprises Act protections (verify applicability).',
 'FAP':'Financial Assistance Policy (hospital 501(r) context).',
 'ECA':'Extraordinary Collection Action (501(r) context).'
}

def main(argv=None):
    ap=argparse.ArgumentParser(); ap.add_argument('--input', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--glossary', default='', help='Optional JSON object {term:definition}')
    args=ap.parse_args(argv)
    text=Path(args.input).read_text(encoding='utf-8', errors='ignore')
    gl=dict(DEFAULT)
    if args.glossary:
        g=json.loads(Path(args.glossary).read_text(encoding='utf-8'))
        if isinstance(g,dict): gl.update({str(k):str(v) for k,v in g.items()})
    found=[]
    for term,defn in gl.items():
        if re.search(r'\b'+re.escape(term)+r'\b', text, re.IGNORECASE):
            found.append({'term':term,'definition':defn})
    found.sort(key=lambda x:x['term'])
    report={'ok':True,'count':len(found),'entries':found}
    Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    print(json.dumps({'ok':True,'count':len(found)}, ensure_ascii=False)); return 0
if __name__=='__main__': raise SystemExit(main())
