#!/usr/bin/env python3
"""Export a CARC/RARC -> statute/reference precedent graph (stdlib-only)."""
from __future__ import annotations
import argparse, json
from pathlib import Path

DEFAULT_EDGES=[
  {"carc":"CO-45","authority":"Contractual allowance / payer contract","refs":["REF-EOB"],"confidence":"medium"},
  {"carc":"CO-16","authority":"Claim/service lacks information or has billing error","refs":["REF-EOB"],"confidence":"medium"},
  {"carc":"PR-1","authority":"Deductible amount (patient responsibility)","refs":["REF-EOB"],"confidence":"high"}
]

def main(argv=None):
    ap=argparse.ArgumentParser(); ap.add_argument('--out', required=True); args=ap.parse_args(argv)
    Path(args.out).write_text(json.dumps({"ok":True,"edges":DEFAULT_EDGES}, indent=2, ensure_ascii=False)+"\n", encoding='utf-8')
    print(json.dumps({"ok":True,"edges":len(DEFAULT_EDGES)}, ensure_ascii=False)); return 0
if __name__=='__main__': raise SystemExit(main())
