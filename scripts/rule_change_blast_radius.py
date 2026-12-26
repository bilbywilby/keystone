#!/usr/bin/env python3
"""Rule-change blast radius: show affected controls/tests/docs for changed reference files (stdlib-only)."""
from __future__ import annotations
import argparse, json, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAP = ROOT / 'Health/resources/rule_change_control_map.json'

def git_changed():
    try:
        r = subprocess.run(['git','diff','--name-only','HEAD'], capture_output=True, text=True, cwd=ROOT)
        if r.returncode != 0: return []
        return [x.strip() for x in r.stdout.splitlines() if x.strip()]
    except Exception:
        return []

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--changed', action='append', default=[], help='Changed file path (repeatable). If omitted, uses git diff --name-only HEAD.')
    ap.add_argument('--map', default=str(MAP))
    ap.add_argument('--format', choices=['json','md'], default='json')
    args = ap.parse_args(argv)
    changed = args.changed or git_changed()
    changed_set = set(changed)
    obj = json.loads(Path(args.map).read_text(encoding='utf-8'))
    hits = []
    for ent in obj.get('entries', []):
        src = ent.get('source')
        if src in changed_set:
            hits.append(ent)
    out = {'ok': True, 'changed_count': len(changed), 'hits': hits, 'unmapped_changed': [c for c in changed if not any(c == e.get('source') for e in obj.get('entries',[]))]}
    if args.format == 'md':
        lines=['# Rule Change Blast Radius','']
        if not hits:
            lines.append('No mapped rule/reference changes detected.')
        for h in hits:
            lines.append(f"## {h.get('source')}")
            lines.append('- Affects: ' + ', '.join(h.get('affects',[])))
            lines.append('- Tests: ' + ', '.join(h.get('tests',[])))
            lines.append('')
        print('\n'.join(lines))
    else:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
