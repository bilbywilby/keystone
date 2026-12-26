#!/usr/bin/env python3
"""Render one case as 3 views from the same record: plain, phone script, technical (stdlib-only)."""
from __future__ import annotations
import argparse, json
from pathlib import Path

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--receipt', required=True)
    ap.add_argument('--report', default='')
    ap.add_argument('--vob-md', default='')
    ap.add_argument('--out', default='')
    args = ap.parse_args(argv)
    receipt = json.loads(Path(args.receipt).read_text(encoding='utf-8'))
    report = Path(args.report).read_text(encoding='utf-8', errors='replace') if args.report and Path(args.report).exists() else '(no report provided)'
    vob = Path(args.vob_md).read_text(encoding='utf-8', errors='replace') if args.vob_md and Path(args.vob_md).exists() else '(no phone-script/VOB prompts provided)'
    status = receipt.get('status','UNKNOWN')
    plain = f"Status: {status}. " + ("Things look OK to review, but double-check before taking action." if status=='OK' else "Something needs to be checked before you appeal or pay. Answer the questions first.")
    md = []
    md += ['# Explain It To Peepaw (3 Views)', '', '## 1) Plain English', plain, '']
    md += ['## 2) Phone / What to say', vob, '']
    md += ['## 3) Technical evidence', '```json', json.dumps(receipt, indent=2, ensure_ascii=False), '```', '', '### Report', report]
    out = '\n'.join(md) + '\n'
    if args.out:
        Path(args.out).write_text(out, encoding='utf-8')
    print(out[:2000])
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
