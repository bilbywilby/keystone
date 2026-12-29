#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
from wildcards.mutation_fuzzer import run_mutation_smoke

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=1337)
    ap.add_argument('--cases-per-action', type=int, default=8)
    args = ap.parse_args(argv)
    out = run_mutation_smoke(seed=args.seed, cases_per_action=args.cases_per_action)
    print(json.dumps(out, sort_keys=True, ensure_ascii=False, indent=2))
    return 0 if out.get('ok') else 1

if __name__ == '__main__':
    raise SystemExit(main())
