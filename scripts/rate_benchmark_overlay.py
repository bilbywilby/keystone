#!/usr/bin/env python3
"""Join rating-area benchmark/GPCI multipliers onto claim rows (stdlib-only).

Inputs:
- claims JSON (list or {rows:[...]})
- benchmark CSV with columns like rating_area,multiplier (or gpci_multiplier)
Output: JSON rows with benchmark_multiplier and benchmark_allowed_estimate when possible.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any


def load_rows(path: Path) -> list[dict[str, Any]]:
    obj = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(obj, list):
        return obj
    if isinstance(obj, dict) and isinstance(obj.get("rows"), list):
        return obj["rows"]
    if isinstance(obj, dict):
        return [obj]
    raise ValueError("unsupported input")


def load_benchmarks(path: Path) -> dict[str, float]:
    out: dict[str, float] = {}
    with path.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            ra = str(row.get("rating_area") or row.get("area") or "").strip()
            mult = row.get("multiplier") or row.get("gpci_multiplier") or row.get("benchmark_multiplier")
            if not ra or mult is None or str(mult).strip() == "":
                continue
            out[ra] = float(mult)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--benchmarks", required=True, help="CSV with rating_area,multiplier")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)

    rows = load_rows(Path(args.input))
    bench = load_benchmarks(Path(args.benchmarks))
    out_rows = []
    matched = 0
    for row in rows:
        if not isinstance(row, dict):
            continue
        r = dict(row)
        ra = str(r.get("rating_area") or "").strip()
        mult = bench.get(ra)
        if mult is not None:
            r["benchmark_multiplier"] = mult
            matched += 1
            try:
                base = float(r.get("allowed_amount") or r.get("billed_amount") or 0)
                r["benchmark_allowed_estimate"] = round(base * mult, 2)
            except Exception:
                pass
        else:
            r["benchmark_multiplier"] = None
            r["benchmark_allowed_estimate"] = None
        out_rows.append(r)
    report = {"input_rows": len(out_rows), "matched_rows": matched, "benchmark_areas": len(bench), "rows": out_rows}
    Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "out": args.out, "rows": len(out_rows), "matched_rows": matched}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
