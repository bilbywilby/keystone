#!/usr/bin/env python3
"""Build a deterministic appeal brief markdown from case JSON (stdlib-only)."""
from __future__ import annotations
import argparse, json
from pathlib import Path

REQ=['claim_number','service_date','billed_amount','denial_code']
def main(argv=None):
    ap=argparse.ArgumentParser(); ap.add_argument('--input', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--evidence-gaps', default='', help='Optional evidence gap matrix JSON')
    args=ap.parse_args(argv)
    obj=json.loads(Path(args.input).read_text(encoding='utf-8'))
    missing=[k for k in REQ if obj.get(k) in (None,'','[]')]
    if missing:
        print(json.dumps({'ok':False,'missing':missing}, ensure_ascii=False)); return 2
    lines=['# Appeal Brief','',f"- Claim: `{obj['claim_number']}`",f"- Service date: `{obj['service_date']}`",f"- Billed amount: `{obj['billed_amount']}`",f"- Denial code: `{obj['denial_code']}`"]
    if obj.get('as_of'): lines.append(f"- As of: `{obj['as_of']}`")
    if obj.get('summary'): lines += ['','## Summary','',str(obj['summary'])]
    refs=obj.get('references') or []
    if isinstance(refs,list) and refs:
        lines += ['','## References',''] + [f'- {r}' for r in refs]
    if args.evidence_gaps:
        gaps=json.loads(Path(args.evidence_gaps).read_text(encoding='utf-8'))
        missing_gaps=gaps.get('missing',[]) if isinstance(gaps,dict) else []
        lines += ['','## Evidence gaps',''] + ([f'- {m}' for m in missing_gaps] if missing_gaps else ['- None detected by matrix'])
    lines += ['','## Notes','', 'Generated deterministically. Verify all facts and citations before submission.']
    Path(args.out).write_text('\n'.join(lines)+'\n', encoding='utf-8')
    print(json.dumps({'ok':True,'out':args.out,'missing':[]}, ensure_ascii=False)); return 0
if __name__=='__main__': raise SystemExit(main())
