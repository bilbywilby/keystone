#!/usr/bin/env python3
"""Fail-closed bilingual dispute packet compiler (stdlib-only)."""
from __future__ import annotations
import argparse, json, re
from pathlib import Path

PLACEHOLDER = re.compile(r"\{\{([A-Z0-9_]+)\}\}")


def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--template', required=True)
    ap.add_argument('--context', required=True, help='JSON object with placeholder values')
    ap.add_argument('--out', required=True)
    ap.add_argument('--lang', choices=['en','es'], default='en')
    args=ap.parse_args(argv)
    tpl = Path(args.template).read_text(encoding='utf-8')
    ctx = json.loads(Path(args.context).read_text(encoding='utf-8'))
    missing = sorted({m.group(1) for m in PLACEHOLDER.finditer(tpl) if not str(ctx.get(m.group(1),'')).strip()})
    if missing:
        print(json.dumps({"ok":False,"missing":missing}, ensure_ascii=False))
        return 2
    out = PLACEHOLDER.sub(lambda m: str(ctx[m.group(1)]), tpl)
    Path(args.out).write_text(out, encoding='utf-8')
    print(json.dumps({"ok":True,"out":args.out,"lang":args.lang}, ensure_ascii=False))
    return 0

if __name__=='__main__': raise SystemExit(main())
