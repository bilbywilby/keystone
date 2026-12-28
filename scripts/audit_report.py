#!/usr/bin/env python3
"""One-command deterministic audit report (stdlib-only)."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path


def run(cmd: list[str]) -> dict:
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise SystemExit((p.stderr or p.stdout).strip())
    # last json line/object
    txt = (p.stdout or "").strip()
    for line in reversed(txt.splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            return json.loads(line)
    return json.loads(txt)


def _sha256_file(path: Path) -> str:
    import hashlib
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="Sanitized claims JSON")
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--out-md", required=True)
    ap.add_argument("--benchmarks", help="Optional benchmark CSV for rate overlay")
    ap.add_argument("--localities", help="Optional locality/GPCI reference CSV for counterfactual repricing")
    ap.add_argument("--from-locality", help="Source locality code (requires --localities)")
    ap.add_argument("--to-locality", help="Target locality code (requires --localities)")
    ap.add_argument("--reprice-mode", choices=["pe","gpci-weighted"], default="pe", help="Counterfactual locality factor mode")
    ap.add_argument("--k", type=int, default=11)
    ap.add_argument("--as-of", default="", help="Optional as-of date (YYYY-MM-DD) recorded in report metadata for reproducibility")
    ap.add_argument("--no-clobber", action="store_true", help="Fail if output files already exist")
    ap.add_argument("--dry-run", action="store_true", help="Show planned steps and input hashes without writing outputs")
    args = ap.parse_args(argv)

    root = Path(__file__).resolve().parents[1]
    input_hashes = {"input_sha256": _sha256_file(Path(args.input))}
    if args.benchmarks:
        input_hashes["benchmarks_sha256"] = _sha256_file(Path(args.benchmarks))
    if args.localities:
        input_hashes["localities_sha256"] = _sha256_file(Path(args.localities))

    planned = ["denial_pattern_radar", "variance_heatmap", "k_anonymity_aggregate", "outlier_detector", "claim_sanity_check"]
    if args.benchmarks:
        planned.append("rate_benchmark_overlay")
    if args.localities:
        planned.append("counterfactual_reprice_csv")
    if args.no_clobber:
        for pth in (Path(args.out_json), Path(args.out_md)):
            if pth.exists():
                raise SystemExit(f"output exists (no-clobber): {pth}")
    if args.dry_run:
        print(json.dumps({"ok": True, "dry_run": True, "planned_steps": planned, "input_hashes": input_hashes, "as_of": args.as_of or None, "out_json": args.out_json, "out_md": args.out_md}, indent=2, ensure_ascii=False))
        return 0

    tmp = Path(args.out_json).resolve().parent
    tmp.mkdir(parents=True, exist_ok=True)
    denial_out = tmp / ".denial_radar.tmp.json"
    var_out = tmp / ".variance.tmp.json"
    kanon_out = tmp / ".kanon.tmp.json"
    overlay_out = tmp / ".overlay.tmp.json"

    denial = run([sys.executable, str(root/"scripts/denial_pattern_radar.py"), "--input", args.input, "--out", str(denial_out)])
    variance = run([sys.executable, str(root/"scripts/variance_heatmap.py"), "--input", args.input, "--out", str(var_out)])
    kanon = run([sys.executable, str(root/"scripts/k_anonymity_aggregate.py"), "--input", args.input, "--out", str(kanon_out), "--k", str(args.k)])
    outlier_out = tmp / ".outlier.tmp.json"
    outliers = run([sys.executable, str(root/"scripts/outlier_detector.py"), "--input", args.input, "--out", str(outlier_out)])
    sanity_out = tmp / ".sanity.tmp.json"
    sanity = run([sys.executable, str(root/"scripts/claim_sanity_check.py"), "--input", args.input, "--out", str(sanity_out)])
    overlay = None
    if args.benchmarks:
        overlay = run([sys.executable, str(root/"scripts/rate_benchmark_overlay.py"), "--input", args.input, "--benchmarks", args.benchmarks, "--out", str(overlay_out)])
    reprice_out = tmp / ".reprice.tmp.json"
    reprice = None
    if args.localities:
        if not (args.from_locality and args.to_locality):
            raise SystemExit("--from-locality and --to-locality are required with --localities")
        reprice = run([sys.executable, str(root/"scripts/counterfactual_reprice_csv.py"), "--input", args.input, "--localities", args.localities, "--from-locality", args.from_locality, "--to-locality", args.to_locality, "--mode", args.reprice_mode, "--out", str(reprice_out)])

    report = {
        "ok": True,
        "tool": "keystone-audit-report",
        "as_of": args.as_of or None,
        "input": args.input,
        "input_hashes": input_hashes,
        "denial_radar": json.loads(denial_out.read_text()),
        "variance_heatmap": json.loads(var_out.read_text()),
        "k_anonymity": json.loads(kanon_out.read_text()),
        "outliers": json.loads(outlier_out.read_text()) if outlier_out.exists() else None,
        "sanity": json.loads(sanity_out.read_text()) if sanity_out.exists() else None,
        "rate_benchmark_overlay": json.loads(overlay_out.read_text()) if args.benchmarks and overlay_out.exists() else None,
        "counterfactual_reprice": json.loads(reprice_out.read_text()) if args.localities and reprice_out.exists() else None,
    }
    Path(args.out_json).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    md = []
    md.append("# Keystone Audit Report\n")
    if args.as_of:
        md.append(f"- As of: `{args.as_of}`")
    md.append(f"- Input: `{args.input}`")
    md.append(f"- Input SHA-256: `{input_hashes['input_sha256']}`")
    md.append(f"- Rows: {report['denial_radar'].get('input_rows')}")
    md.append(f"- Denied rows: {report['denial_radar'].get('denied_rows')}")
    md.append(f"- Denial rate: {report['denial_radar'].get('denial_rate')}")
    md.append(f"- Variance groups: {report['variance_heatmap'].get('groups')}")
    md.append(f"- k-anonymity groups: {report['k_anonymity'].get('groups')} (suppressed={report['k_anonymity'].get('suppressed_groups')}, k={report['k_anonymity'].get('k')})")
    if report.get('outliers'):
        md.append(f"- Outliers flagged: {len(report['outliers'].get('outliers',[]))}")
    if report.get('sanity'):
        md.append(f"- Sanity findings: {report['sanity'].get('finding_count')}")
    if report["rate_benchmark_overlay"]:
        md.append(f"- Benchmark matched rows: {report['rate_benchmark_overlay'].get('matched_rows')}/{report['rate_benchmark_overlay'].get('input_rows')}")
    if report.get("counterfactual_reprice"):
        rows = report["counterfactual_reprice"].get("rows", [])
        total_delta = round(sum(float(r.get("delta", 0) or 0) for r in rows), 2)
        md.append(f"- Counterfactual reprice rows: {len(rows)} (total delta={total_delta})")
    md.append("\n## Top CARC codes\n")
    for row in report["denial_radar"].get("top_carc", [])[:10]:
        md.append(f"- `{row['code']}` count={row['count']} denied={row['denied_count']} amount_sum={row['amount_sum']}")
    Path(args.out_md).write_text("\n".join(md) + "\n", encoding="utf-8")

    for p in [denial_out, var_out, kanon_out, overlay_out, outlier_out, reprice_out, sanity_out]:
        if p.exists():
            p.unlink()
    print(json.dumps({"ok": True, "out_json": args.out_json, "out_md": args.out_md}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
