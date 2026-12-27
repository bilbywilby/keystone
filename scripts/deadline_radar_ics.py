#!/usr/bin/env python3
"""Generate a simple .ics calendar from deadline JSON (stdlib-only, no network)."""
from __future__ import annotations
import argparse, json, hashlib
from pathlib import Path
from datetime import datetime, timezone

def esc(s):
    return str(s).replace('\\','\\\\').replace(';','\\;').replace(',','\\,').replace('\n','\\n')

def fold(line):
    out=[]
    while len(line.encode('utf-8')) > 72:
        # crude but safe
        out.append(line[:72])
        line = ' ' + line[72:]
    out.append(line)
    return '\r\n'.join(out)

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', required=True, help='JSON file: {"events":[{"summary","date","description"?}]} or pa_appeal_deadlines output with deadlines')
    ap.add_argument('--out', required=True)
    args = ap.parse_args(argv)
    obj = json.loads(Path(args.input).read_text(encoding='utf-8'))
    events = []
    if isinstance(obj, dict) and isinstance(obj.get('events'), list):
        events = obj['events']
    elif isinstance(obj, dict) and isinstance(obj.get('deadlines'), list):
        # adapt from a deadlines list
        for d in obj['deadlines']:
            if isinstance(d, dict):
                events.append({'summary': d.get('label') or d.get('name') or 'Deadline', 'date': d.get('deadline') or d.get('date'), 'description': d.get('note') or ''})
    elif isinstance(obj, dict) and ('due_date' in obj or 'date' in obj):
        # adapt a single deadline object (e.g. pa_appeal_deadlines.py output)
        events.append({'summary': obj.get('summary') or obj.get('label') or obj.get('name') or 'Deadline', 'date': obj.get('deadline') or obj.get('due_date') or obj.get('date'), 'description': obj.get('note') or obj.get('description') or ''})
    lines = ['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//Keystone Health//Deadline Radar//EN']
    for e in events:
        if not isinstance(e, dict): continue
        date = str(e.get('date','')).replace('-','')
        if len(date) != 8: continue
        summary = esc(e.get('summary','Deadline'))
        desc = esc(e.get('description',''))
        uid = hashlib.sha256((summary+date+desc).encode()).hexdigest()[:16] + '@keystone'
        lines += ['BEGIN:VEVENT', f'UID:{uid}', f'DTSTAMP:{datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")}', f'DTSTART;VALUE=DATE:{date}', f'SUMMARY:{summary}']
        if desc:
            lines.append(f'DESCRIPTION:{desc}')
        lines.append('END:VEVENT')
    lines.append('END:VCALENDAR')
    Path(args.out).write_text('\r\n'.join(lines) + '\r\n', encoding='utf-8')
    print(json.dumps({'ok':True,'out':args.out,'events':len([l for l in lines if l=='BEGIN:VEVENT'])}, ensure_ascii=False))
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
