#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
from wildcards.pack_diff_oracle import diff_packs

def _load(path: str):
    return json.loads(Path(path).read_text(encoding='utf-8'))

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--old', required=True, help='JSON file with old rows list')
    ap.add_argument('--new', required=True, help='JSON file with new rows list')
    ap.add_argument('--key-field', action='append', required=True)
    ap.add_argument('--amount-field', action='append', default=[])
    args = ap.parse_args(argv)
    out = diff_packs(_load(args.old), _load(args.new), key_fields=args.key_field, amount_fields=args.amount_field)
    print(json.dumps(out, sort_keys=True, ensure_ascii=False, indent=2))
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
