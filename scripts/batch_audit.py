#!/usr/bin/env python3
"""Run audit_report.py over a folder of claim JSON files (stdlib-only)."""
from __future__ import annotations
import argparse, json, subprocess, sys
from pathlib import Path

def main(argv=None):
    ap=argparse.ArgumentParser(); ap.add_argument('--input-dir', required=True); ap.add_argument('--out-dir', required=True)
    ap.add_argument('--k', type=int, default=11)
    ap.add_argument('--as-of', default='')
    ap.add_argument('--no-clobber', action='store_true')
    args=ap.parse_args(argv)
    root=Path(__file__).resolve().parents[1]
    inp=Path(args.input_dir); out=Path(args.out_dir); out.mkdir(parents=True, exist_ok=True)
    files=sorted([p for p in inp.iterdir() if p.is_file() and p.suffix.lower()=='.json'])
    results=[]
    for f in files:
        case_out=out/f.stem; case_out.mkdir(parents=True, exist_ok=True)
        out_json=case_out/'audit_report.json'; out_md=case_out/'audit_report.md'
        cmd=[sys.executable,str(root/'scripts/audit_report.py'),'--input',str(f),'--out-json',str(out_json),'--out-md',str(out_md),'--k',str(args.k)]
        if args.as_of: cmd += ['--as-of', args.as_of]
        if args.no_clobber: cmd.append('--no-clobber')
        r=subprocess.run(cmd,capture_output=True,text=True)
        results.append({'input':str(f),'ok':r.returncode==0,'returncode':r.returncode,'out_json':str(out_json)})
    index={'ok':all(r['ok'] for r in results),'count':len(results),'as_of':args.as_of or None,'results':results}
    (out/'index.json').write_text(json.dumps(index, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    print(json.dumps({'ok':index['ok'],'count':len(results)}, ensure_ascii=False)); return 0 if index['ok'] else 1
if __name__=='__main__': raise SystemExit(main())
