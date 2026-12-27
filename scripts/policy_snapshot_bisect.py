#!/usr/bin/env python3
"""Find when a policy/reference value changed across dated snapshots (stdlib-only)."""
from __future__ import annotations
import argparse, json
from pathlib import Path

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--snapshots', required=True, help='JSON list of {"effective_date":..., "value":...}')
    ap.add_argument('--target-date', required=True)
    args=ap.parse_args(argv)
    snaps=sorted(json.loads(Path(args.snapshots).read_text()), key=lambda x:x['effective_date'])
    target=args.target_date
    current=None
    for s in snaps:
        if s['effective_date'] <= target:
            current=s
        else:
            break
    print(json.dumps({"ok":True,"target_date":target,"effective_snapshot":current}, ensure_ascii=False, indent=2))
    return 0
if __name__=='__main__': raise SystemExit(main())
