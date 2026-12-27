#!/usr/bin/env python3
"""Validate benchmark provenance metadata (stdlib-only)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in __import__('sys').path:
    __import__('sys').path.insert(0, str(ROOT))
from Health.src.benchmark_guard import BenchmarkFactors


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="JSON file with {in_network,out_network,metadata{source,effective_year,sha256}}")
    args = ap.parse_args(argv)
    obj = json.loads(Path(args.input).read_text(encoding="utf-8"))
    try:
        b = BenchmarkFactors.from_dict(obj)
    except Exception as e:
        print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False))
        return 1
    print(json.dumps({"ok": True, "verified": b.is_verified(), "source": b.metadata.source.value, "effective_year": b.metadata.effective_year}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
