#!/usr/bin/env python3
"""Aggregate frontend gate status across local repo checkouts (stdlib-only)."""
from __future__ import annotations
import argparse, json, subprocess, sys
from pathlib import Path


def check_repo(repo: Path) -> dict:
    gate = repo / "docs/frontend_checklist_gate.json"
    validator = repo / "scripts/check_frontend_checklist_gate.py"
    waivers = repo / "config/waivers.json"
    if not gate.exists() or not validator.exists():
        return {"repo": str(repo), "ok": None, "skipped": True, "reason": "missing gate files"}
    cmd = [sys.executable, str(validator), "--gate", str(gate)]
    if waivers.exists():
        cmd += ["--waivers", str(waivers)]
    p = subprocess.run(cmd, capture_output=True, text=True)
    out = {}
    for line in (p.stdout or "").splitlines():
        line=line.strip()
        if line.startswith("{"):
            try: out = json.loads(line); break
            except Exception: pass
    return {"repo": str(repo), "ok": (p.returncode == 0), "exit_code": p.returncode, "summary": out or {"raw": (p.stdout or p.stderr)[-500:]}}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", action="append", default=[])
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    results = [check_repo(Path(r)) for r in args.repo]
    report = {"ok": all(r.get("ok") is True for r in results if not r.get("skipped")), "repos": results}
    Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"ok": report["ok"], "repos": len(results)}, ensure_ascii=False))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
