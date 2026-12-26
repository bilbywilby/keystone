#!/usr/bin/env python3
"""Print next steps from a case receipt (stdlib-only)."""
from __future__ import annotations
import argparse, json
from pathlib import Path

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--receipt', required=True)
    args = ap.parse_args(argv)
    obj = json.loads(Path(args.receipt).read_text(encoding='utf-8'))
    status = obj.get('status')
    steps = []
    if status == 'OK':
        steps = [
            'Review the report and packet for accuracy.',
            'Save/print case_packet.html for your records.',
            'If you need to appeal/call, use the Phone Script and keep a reference number.',
            'Do not send private info (SSN/full DOB) to public places.'
        ]
    else:
        steps = [
            'STOP: case is BLOCKED by unknowns/gate.',
            'Answer the unknowns/VOB questions (use vob_prompts.md).',
            'Do not export appeal/IDR math until unknowns are resolved.',
            'Rerun: sh scripts/start_here.sh <claim.json> --unknowns <ledger.jsonl>'
        ]
    print(json.dumps({'status': status, 'next_steps': steps}, ensure_ascii=False, indent=2))
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
