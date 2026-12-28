#!/usr/bin/env python3
"""Detect duplicate/overlapping rule windows in a rule file (stdlib-only)."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
from Health.src.rule_compiler import validate_rules

def main(argv=None):
    ap=argparse.ArgumentParser(); ap.add_argument('--rules', required=True); ap.add_argument('--out', required=True)
    args=ap.parse_args(argv)
    obj=json.loads(Path(args.rules).read_text(encoding='utf-8'))
    report=validate_rules(obj)
    overlaps=[e for e in report['errors'] if e.get('code') in ('OVERLAPPING_EFFECTIVE_WINDOW','DUPLICATE_RULE_ID')]
    out={'ok':len(overlaps)==0,'overlap_count':len(overlaps),'overlaps':overlaps,'validation_ok':report['ok']}
    Path(args.out).write_text(json.dumps(out, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    print(json.dumps({'ok':out['ok'],'overlap_count':len(overlaps)}, ensure_ascii=False)); return 0 if out['ok'] else 1
if __name__=='__main__': raise SystemExit(main())
