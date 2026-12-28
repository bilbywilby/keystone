#!/usr/bin/env python3
"""Build deterministic claim timeline JSON/MD from events (stdlib-only)."""
from __future__ import annotations
import argparse, json
from pathlib import Path

def main(argv=None):
    ap=argparse.ArgumentParser(); ap.add_argument('--input', required=True); ap.add_argument('--out-json', required=True); ap.add_argument('--out-md', required=True)
    args=ap.parse_args(argv)
    obj=json.loads(Path(args.input).read_text(encoding='utf-8'))
    events=obj.get('events') if isinstance(obj,dict) else obj
    if not isinstance(events,list): raise SystemExit('events list required')
    norm=[]
    for e in events:
        if not isinstance(e,dict): continue
        d=str(e.get('date') or e.get('service_date') or '')
        if not d: continue
        norm.append({'date':d,'label':str(e.get('label') or e.get('summary') or 'event'),'source':str(e.get('source') or '')})
    norm.sort(key=lambda x:(x['date'],x['label'],x['source']))
    report={'ok':True,'count':len(norm),'events':norm}
    Path(args.out_json).write_text(json.dumps(report, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    md=['# Claim Timeline',''] + [f"- {e['date']}: {e['label']}" + (f" ({e['source']})" if e['source'] else '') for e in norm]
    Path(args.out_md).write_text('\n'.join(md)+'\n', encoding='utf-8')
    print(json.dumps({'ok':True,'count':len(norm)}, ensure_ascii=False)); return 0
if __name__=='__main__': raise SystemExit(main())
