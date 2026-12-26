#!/usr/bin/env python3
"""Plan-type triage: route user to likely path before filing (stdlib-only, informational)."""
from __future__ import annotations
import argparse, json

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--coverage-type', choices=['medicaid','chip','medicare','marketplace','employer_fully_insured','employer_self_funded_erisa','unknown'], default='unknown')
    ap.add_argument('--state-regulated', choices=['yes','no','unknown'], default='unknown')
    args=ap.parse_args(argv)
    c=args.coverage_type
    route = {
        'medicaid': {'path':'State Medicaid/MA fair hearing / plan grievance per notice', 'agency':'PA DHS / plan'},
        'chip': {'path':'CHIP grievance/appeal per notice', 'agency':'PA DHS/CHIP plan'},
        'medicare': {'path':'Medicare appeal levels / plan appeal process', 'agency':'Medicare/plan'},
        'marketplace': {'path':'Insurer internal appeal then external review (PID/HHS as applicable)', 'agency':'Insurer/PA PID'},
        'employer_fully_insured': {'path':'Insurer internal appeal then state external review (if eligible)', 'agency':'Insurer/State DOI/PID'},
        'employer_self_funded_erisa': {'path':'ERISA plan appeal; federal/external review rules may differ (state PID often not applicable)', 'agency':'Plan/Employer (ERISA)'},
        'unknown': {'path':'STOP: confirm plan type first (card, SBC, HR/plan admin). Wrong path can miss deadlines.', 'agency':'Unknown'},
    }[c]
    print(json.dumps({'ok':True,'coverage_type':c,'state_regulated':args.state_regulated,'route':route,'disclaimer':'Informational routing only; verify with plan documents/notice.'}, ensure_ascii=False, indent=2))
    return 0
if __name__=='__main__': raise SystemExit(main())
