#!/usr/bin/env python3
"""Charity-care/501(r) first-pass checklist (stdlib-only, no eligibility determination)."""
from __future__ import annotations
import argparse, json
from pathlib import Path

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--hospital-type', choices=['nonprofit','forprofit','unknown'], default='unknown')
    ap.add_argument('--has-policy', choices=['yes','no','unknown'], default='unknown')
    ap.add_argument('--out', default='')
    args=ap.parse_args(argv)
    steps=[
        'Ask the hospital if it is nonprofit and whether it has a Financial Assistance Policy (FAP) under 501(r).',
        'Request the FAP, plain-language summary, and application form.',
        'Ask about deadlines and whether collections are paused while application is pending.',
        'Collect income/household proof the policy asks for (keep private).',
        'Do not guess eligibility; use the hospital\'s written policy.'
    ]
    status='MAY_APPLY' if args.hospital_type in ('nonprofit','unknown') else 'CHECK_POLICY'
    obj={'ok':True,'status':status,'hospital_type':args.hospital_type,'has_policy':args.has_policy,'next_steps':steps,'disclaimer':'Informational only; not legal/financial advice.'}
    txt=json.dumps(obj, ensure_ascii=False, indent=2)
    if args.out: Path(args.out).write_text(txt+'\n', encoding='utf-8')
    print(txt)
    return 0
if __name__=='__main__': raise SystemExit(main())
