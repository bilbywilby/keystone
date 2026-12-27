#!/usr/bin/env python3
"""Deterministic structural diff of two audit_report JSON outputs (stdlib-only)."""
from __future__ import annotations
import argparse, json, hashlib
from pathlib import Path
from typing import Any

IGNORE_KEYS = {"generated_at", "timestamp", "dtstamp"}


def normalize(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: normalize(v) for k, v in sorted(obj.items()) if k not in IGNORE_KEYS}
    if isinstance(obj, list):
        return [normalize(v) for v in obj]
    return obj


def sha(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",",":")).encode()).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    a = normalize(json.loads(Path(args.a).read_text()))
    b = normalize(json.loads(Path(args.b).read_text()))
    changed = []
    keys = sorted(set(a.keys()) | set(b.keys())) if isinstance(a, dict) and isinstance(b, dict) else []
    for k in keys:
        av = a.get(k) if isinstance(a, dict) else None
        bv = b.get(k) if isinstance(b, dict) else None
        if av != bv:
            changed.append({"key": k, "a_sha256": sha(av), "b_sha256": sha(bv)})
    report = {"ok": True, "equal": a == b, "a": args.a, "b": args.b, "a_sha256": sha(a), "b_sha256": sha(b), "changed_keys": changed}
    Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "equal": report["equal"], "changed_keys": len(changed)}, ensure_ascii=False))
    return 0 if report["equal"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
