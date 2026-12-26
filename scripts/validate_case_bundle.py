#!/usr/bin/env python3
"""Verify a Keystone case bundle manifest (stdlib-only, fail-closed)."""
from __future__ import annotations
import argparse, hashlib, json
from pathlib import Path

def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--bundle-dir', required=True, help='Directory containing bundle_manifest.json and bundle files')
    args = ap.parse_args(argv)
    bdir = Path(args.bundle_dir)
    man = bdir / 'bundle_manifest.json'
    findings = []
    if not man.exists():
        print(json.dumps({'ok': False, 'findings':[{'code':'MISSING_MANIFEST'}]}, ensure_ascii=False))
        return 2
    try:
        obj = json.loads(man.read_text(encoding='utf-8'))
    except Exception as e:
        print(json.dumps({'ok': False, 'findings':[{'code':'BAD_JSON','message':str(e)}]}, ensure_ascii=False))
        return 2
    files = obj.get('files')
    if not isinstance(files, list):
        findings.append({'code':'BAD_SCHEMA','message':'files must be list'})
        files = []
    seen = set()
    for i, ent in enumerate(files):
        if not isinstance(ent, dict):
            findings.append({'code':'BAD_ENTRY','index':i}); continue
        name = ent.get('bundle_name') or ent.get('name')
        sha = ent.get('sha256')
        nbytes = ent.get('bytes')
        if not isinstance(name, str) or not name or '/' in name or '\\' in name or name in {'.','..'}:
            findings.append({'code':'BAD_NAME','index':i,'name':name}); continue
        if name in seen:
            findings.append({'code':'DUPLICATE_NAME','name':name})
        seen.add(name)
        p = bdir / name
        if not p.exists() or not p.is_file():
            findings.append({'code':'MISSING_FILE','name':name}); continue
        b = p.read_bytes()
        if not isinstance(nbytes, int) or nbytes != len(b):
            findings.append({'code':'BYTES_MISMATCH','name':name,'expected':nbytes,'actual':len(b)})
        ah = sha256_bytes(b)
        if not isinstance(sha, str) or sha.lower() != ah:
            findings.append({'code':'SHA256_MISMATCH','name':name,'expected':sha,'actual':ah})
    ok = len(findings) == 0
    print(json.dumps({'ok': ok, 'bundle_dir': str(bdir), 'files_checked': len(files), 'findings': findings}, ensure_ascii=False, indent=2))
    return 0 if ok else 1

if __name__ == '__main__':
    raise SystemExit(main())
