#!/usr/bin/env python3
"""Compare old vs new plan costs against past claims (stdlib-only)."""
from __future__ import annotations
import argparse, json
from pathlib import Path
def main(argv=None):
    ap=argparse.ArgumentParser(); ap.add_argument('--old',required=True); ap.add_argument('--new',required=True); args=ap.parse_args(argv)
    old=json.loads(Path(args.old).read_text(encoding='utf-8')); new=json.loads(Path(args.new).read_text(encoding='utf-8'))
    keys=['monthly_premium_cents','deductible_cents','out_of_pocket_max_cents']
    diff={k:{'old':old.get(k),'new':new.get(k),'delta': (new.get(k)-old.get(k)) if isinstance(old.get(k),int) and isinstance(new.get(k),int) else None} for k in keys}
    print(json.dumps({'ok':True,'diff':diff,'note':'Compare against actual past claims; informational only.'},ensure_ascii=False, indent=2))
    return 0
if __name__=='__main__': raise SystemExit(main())
