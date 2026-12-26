#!/usr/bin/env python3
"""Convert an unknowns JSONL ledger into plain-English questions (stdlib-only)."""
from __future__ import annotations
import argparse, json
from pathlib import Path

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--unknowns', required=True)
    ap.add_argument('--format', choices=['md','json'], default='md')
    args = ap.parse_args(argv)
    p = Path(args.unknowns)
    rows = []
    for i, line in enumerate(p.read_text(encoding='utf-8').splitlines(), 1):
        line=line.strip()
        if not line: continue
        try:
            obj=json.loads(line)
        except Exception as e:
            rows.append({'line':i,'error':str(e)}); continue
        if isinstance(obj, dict):
            rows.append(obj)
    qs=[]
    for r in rows:
        if 'error' in r:
            qs.append({'question': f"Line {r['line']} could not be read. Please fix the unknowns file.", 'priority':'HIGH'})
            continue
        q = r.get('question') or r.get('prompt') or r.get('field') or r.get('name') or 'Unknown item needs clarification.'
        why = r.get('why') or r.get('reason') or r.get('note') or ''
        pr = r.get('severity') or r.get('priority') or ''
        qs.append({'question': q, 'why': why, 'priority': pr, 'source_field': r.get('field') or r.get('path')})
    if args.format == 'json':
        print(json.dumps({'ok': True, 'count': len(qs), 'questions': qs}, ensure_ascii=False, indent=2))
    else:
        print('# Questions to Answer (Unknowns)')
        print()
        print('Answer these before taking action on blocked items.')
        print()
        for i,q in enumerate(qs,1):
            pri = f" ({q['priority']})" if q.get('priority') else ''
            print(f"{i}. {q['question']}{pri}")
            if q.get('why'):
                print(f"   - Why: {q['why']}")
        if not qs:
            print('- No unknowns found.')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
