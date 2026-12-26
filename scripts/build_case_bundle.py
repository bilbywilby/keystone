#!/usr/bin/env python3
"""Build a deterministic local case bundle (manifest + copies) (stdlib-only).

Purpose:
  Package case artifacts (report, unknowns gate receipt, VoB prompts, checklist) into one folder
  with a SHA-256 manifest for integrity. No PHI should be included by caller.

Exit codes: 0 ok, 1 validation, 2 I/O/usage.
"""
from __future__ import annotations
import argparse, hashlib, json, shutil, sys
from pathlib import Path

def sha256(p: Path) -> str:
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda: f.read(65536), b''): h.update(chunk)
    return h.hexdigest()

def refuse(p: Path, label: str):
    if not p.exists() or p.is_symlink() or not p.is_file():
        raise ValueError(f"{label} must be existing regular file: {p}")

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--out-dir', required=True, type=Path)
    ap.add_argument('--file', action='append', default=[], help='label=path (repeat)')
    ap.add_argument('--note', default='')
    args=ap.parse_args(argv)
    try:
        out=args.out_dir; out.mkdir(parents=True, exist_ok=True)
        entries=[]
        for spec in args.file:
            if '=' not in spec: raise ValueError(f"invalid --file spec (expected label=path): {spec}")
            label, path = spec.split('=',1)
            label=label.strip(); src=Path(path)
            if not label: raise ValueError('empty label')
            refuse(src, label)
            dest = out / f"{label}{src.suffix or '.bin'}"
            # prevent traversal by forcing basename-like label
            if '/' in label or '\\' in label or label in {'.','..'}:
                raise ValueError('label must be simple name')
            shutil.copy2(src, dest)
            entries.append({"label":label,"source":str(src),"bundle_name":dest.name,"sha256":sha256(dest),"bytes":dest.stat().st_size})
        entries=sorted(entries, key=lambda x: x['label'])
        manifest={"schema_version":"1.0.0","bundle":"case_bundle","note":args.note,"files":entries}
        man_path = out / 'bundle_manifest.json'
        tmp = man_path.with_suffix('.json.tmp')
        tmp.write_text(json.dumps(manifest, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
        tmp.replace(man_path)
        print(json.dumps({"status":"OK","out_dir":str(out),"files":len(entries),"manifest":str(man_path)}, sort_keys=True))
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2 if isinstance(exc,(OSError,IOError)) else 1

if __name__=='__main__': raise SystemExit(main())
