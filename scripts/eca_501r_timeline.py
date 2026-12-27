#!/usr/bin/env python3
"""501(r)/ECA timeline sentinel (stdlib-only, informational checks)."""
from __future__ import annotations
import argparse, json
from datetime import date
from pathlib import Path


def days(a,b):
    return (date.fromisoformat(b)-date.fromisoformat(a)).days


def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--first-post-discharge-bill-date', required=True)
    ap.add_argument('--fap-application-date')
    ap.add_argument('--eca-date')
    ap.add_argument('--out', required=True)
    args=ap.parse_args(argv)
    flags=[]
    bill=args.first_post_discharge_bill_date
    # 120 day FAP application window after first post-discharge bill (plain language check)
    fap_deadline = date.fromisoformat(bill).toordinal()+120
    fap_deadline_iso = date.fromordinal(fap_deadline).isoformat()
    if args.fap_application_date:
        d=days(bill,args.fap_application_date)
        flags.append({"code":"FAP_APPLICATION_WINDOW","ok":d<=120,"days_since_bill":d,"deadline":fap_deadline_iso,"note":"Informational: 501(r) includes a 120-day FAP application window after first post-discharge billing; verify facts/counsel."})
    if args.eca_date:
        d=days(bill,args.eca_date)
        flags.append({"code":"ECA_240_DAY_GUARD","ok":d>=240,"days_since_bill":d,"note":"Informational: 501(r)(6) restricts ECA within 120 days and generally allows after 240-day process period conditions; verify all notice/FAP requirements."})
    report={"ok":all(f.get("ok",True) for f in flags),"bill_date":bill,"fap_deadline_informational":fap_deadline_iso,"flags":flags}
    Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False)+"\n", encoding='utf-8')
    print(json.dumps({"ok":report['ok'],"flags":len(flags)}, ensure_ascii=False))
    return 0 if report['ok'] else 2

if __name__=='__main__': raise SystemExit(main())
