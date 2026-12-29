#!/usr/bin/env python3
"""AST stdlib-purity gate for wildcards (offline/Chaquopy-safe)."""
from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGETS = [ROOT / 'wildcards', ROOT / 'scripts' / 'check_wc_contract.py', ROOT / 'scripts' / 'audit_wildcards_gate.py', ROOT / 'scripts' / 'wc_replay_check.sh', ROOT / 'scripts' / 'verify_wc_ledger.py', ROOT / 'scripts' / 'check_wildcards_stdlib_purity.py']
ALLOW_LOCAL = {'wildcards'}

stdlib = set(getattr(sys, 'stdlib_module_names', set()))
# Fallback minimal allowlist when stdlib_module_names is unavailable.
stdlib |= {'__future__','argparse','ast','base64','csv','dataclasses','datetime','decimal','functools','hashlib','hmac','io','json','math','os','pathlib','re','shutil','sqlite3','statistics','subprocess','sys','tempfile','textwrap','typing','unittest','uuid','zipfile','collections','itertools','copy','enum','mimetypes','struct'}


def iter_py_files():
    for t in TARGETS:
        if t.is_file() and t.suffix == '.py':
            yield t
        elif t.is_dir():
            for p in sorted(t.rglob('*.py')):
                if '__pycache__' in p.parts:
                    continue
                yield p


def check_file(path: Path) -> list[str]:
    errs = []
    try:
        tree = ast.parse(path.read_text(encoding='utf-8'), filename=str(path))
    except Exception as e:
        return [f'{path}: parse error: {e}']
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split('.')[0]
                if top in ALLOW_LOCAL or top in stdlib:
                    continue
                errs.append(f'{path}: non-stdlib import {alias.name}')
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0:
                continue
            mod = (node.module or '').split('.')[0]
            if mod in ALLOW_LOCAL or mod in stdlib or mod == '':
                continue
            errs.append(f'{path}: non-stdlib import from {node.module}')
    return errs


def main() -> int:
    errs = []
    for p in iter_py_files():
        errs.extend(check_file(p))
    if errs:
        for e in errs:
            print(e)
        return 1
    print('wildcards_stdlib_purity: ok')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
