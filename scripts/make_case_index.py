#!/usr/bin/env python3
"""Create a plain INDEX.md for a case folder (stdlib-only)."""
from __future__ import annotations
import argparse, json
from pathlib import Path

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--case-dir', required=True)
    ap.add_argument('--out', default='')
    args = ap.parse_args(argv)
    cdir = Path(args.case_dir)
    files = sorted([p for p in cdir.rglob('*') if p.is_file()])
    lines = ['# Case Folder Index','',f'Folder: `{cdir}`','', '## Files']
    for p in files:
        rel = p.relative_to(cdir)
        size = p.stat().st_size
        lines.append(f'- `{rel}` ({size} bytes)')
    if not files:
        lines.append('- (no files found)')
    lines += ['','## Next steps','- [ ] Confirm names/dates on letters match','- [ ] Save envelope/postmark photos','- [ ] Run audit and review case_packet.html','- [ ] Call using Phone Script and record reference number','']
    out = Path(args.out) if args.out else (cdir / 'INDEX.md')
    out.write_text('\n'.join(lines), encoding='utf-8')
    print(json.dumps({'ok':True,'out':str(out),'files_indexed':len(files)}, ensure_ascii=False))
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
