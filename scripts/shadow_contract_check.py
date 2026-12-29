#!/usr/bin/env python3
"""Cross-repo shadow runner for wildcard contract checks (stdlib-only)."""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path


def run_one(repo: Path, require_reason_key: bool) -> int:
    script = repo / 'scripts' / 'check_wc_contract.py'
    if not script.exists():
        print(f"shadow_contract_check: SKIP missing {script}")
        return 0
    cmd = [sys.executable, str(script)]
    if require_reason_key:
        cmd.append('--require-reason-key')
    env = os.environ.copy()
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    env['PYTHONPATH'] = str(repo) + (os.pathsep + env['PYTHONPATH'] if env.get('PYTHONPATH') else '')
    proc = subprocess.run(cmd, cwd=str(repo), env=env, text=True)
    return proc.returncode


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', action='append', default=[], help='Repo root to check (repeatable). Defaults to current repo.')
    ap.add_argument('--require-reason-key', action='store_true')
    args = ap.parse_args(argv)
    repos = [Path(r).resolve() for r in args.repo] or [Path(__file__).resolve().parent.parent]
    rc = 0
    for repo in repos:
        print(f"shadow_contract_check: repo={repo}")
        r = run_one(repo, args.require_reason_key)
        if r != 0:
            rc = r
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
