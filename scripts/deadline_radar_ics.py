#!/usr/bin/env python3
"""Generate a simple .ics calendar from deadline JSON (stdlib-only, no network)."""
from __future__ import annotations
import argparse, json, hashlib
from pathlib import Path
from datetime import datetime, timezone, timedelta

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
    ap.add_argument('--reminder-days', default='7,3,1', help='Comma-separated days before due date for VALARM reminders (practical reminders, not legal advice). Use empty to disable.')
    ap.add_argument('--mail-days', type=int, default=0, help='Optional practical mail-by reminder N days before due date (0 disables).')
    ap.add_argument('--dtstamp', default='', help='Optional fixed DTSTAMP UTC (YYYYMMDDTHHMMSSZ) for deterministic output.')
    args = ap.parse_args(argv)

    reminder_days = []
    for part in str(args.reminder_days).split(','):
        part = part.strip()
        if not part:
            continue
        d = int(part)
        if d < 0:
            raise SystemExit('reminder-days must be >= 0')
        reminder_days.append(d)
    reminder_days = sorted(set(reminder_days), reverse=True)
    if args.mail_days < 0:
        raise SystemExit('mail-days must be >= 0')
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
        desc_full = desc
        if args.mail_days:
            try:
                due_dt = datetime.strptime(date, '%Y%m%d').date()
                mail_by = (due_dt - timedelta(days=args.mail_days)).isoformat()
                mail_note = f'Practical mail-by reminder: {mail_by} ({args.mail_days} day(s) before due date; verify carrier rules).'
                desc_full = (desc_full + '\n' + mail_note).strip() if desc_full else mail_note
            except Exception:
                pass
        dtstamp = args.dtstamp.strip() or datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        lines += ['BEGIN:VEVENT', f'UID:{uid}', f'DTSTAMP:{dtstamp}', f'DTSTART;VALUE=DATE:{date}', f'SUMMARY:{summary}']
        if desc_full:
            lines.append(f'DESCRIPTION:{esc(desc_full)}')
        for d in reminder_days:
            lines += ['BEGIN:VALARM', f'TRIGGER:-P{d}D', 'ACTION:DISPLAY', f'DESCRIPTION:Reminder: {summary}', 'END:VALARM']
        if args.mail_days and args.mail_days not in reminder_days:
            lines += ['BEGIN:VALARM', f'TRIGGER:-P{args.mail_days}D', 'ACTION:DISPLAY', f'DESCRIPTION:Mail-by reminder: {summary}', 'END:VALARM']
        lines.append('END:VEVENT')
    lines.append('END:VCALENDAR')
    Path(args.out).write_text('\r\n'.join(lines) + '\r\n', encoding='utf-8')
    print(json.dumps({'ok':True,'out':args.out,'events':len([l for l in lines if l=='BEGIN:VEVENT'])}, ensure_ascii=False))
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
