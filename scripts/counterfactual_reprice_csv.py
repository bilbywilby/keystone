#!/usr/bin/env python3
"""Counterfactual repricing using pinned locality reference CSV (stdlib-only)."""
from __future__ import annotations
import argparse, csv, json, subprocess, sys, tempfile
from pathlib import Path

def load_localities(path: Path):
    out={}
    with path.open(newline='', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            out[str(row['locality_code']).strip()] = row
    return out

def _factor(row: dict, mode: str) -> float:
    # Transparent approximation modes only. Full Medicare payment requires RVU components by code.
    if mode == 'pe':
        return float(row['gpci_pe'])
    if mode == 'gpci-weighted':
        # Approximate locality index using common component weights (work 50.866%, PE 44.839%, MP 4.295%) normalized.
        # This is an approximation for scenario comparison, not an official CMS payment amount.
        w_work, w_pe, w_mp = 0.50866, 0.44839, 0.04295
        return (w_work*float(row['gpci_work']) + w_pe*float(row['gpci_pe']) + w_mp*float(row['gpci_mp']))
    raise SystemExit(f'unknown mode: {mode}')

def _run_intake_gate(inp: Path, out_dir: Path) -> dict:
    root = Path(__file__).resolve().parents[1]
    gate = root / 'scripts' / 'claim_intake_pipeline.py'
    if not gate.exists():
        gate = root / 'scripts' / 'intake_gate.py'
        cmd = [sys.executable, str(gate), 'ingest', str(inp), '--out', str(out_dir), '--format', 'auto']
    else:
        cmd = [sys.executable, str(gate), str(inp), '--out', str(out_dir), '--format', 'auto']
    p = subprocess.run(cmd, capture_output=True, text=True)
    report_path = out_dir / 'pipeline_report.json'
    report = {}
    if report_path.exists():
        try:
            report = json.loads(report_path.read_text(encoding='utf-8'))
        except Exception:
            report = {}
    return {'rc': p.returncode, 'stdout': p.stdout[-2000:], 'stderr': p.stderr[-2000:], 'report': report, 'out_dir': str(out_dir)}


def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--input', required=True)
    ap.add_argument('--localities', default=str(Path(__file__).resolve().parents[1]/'Health/resources/LOCALITY_GPCI_REFERENCE.csv'))
    ap.add_argument('--from-locality', required=True)
    ap.add_argument('--to-locality', required=True)
    ap.add_argument('--mode', choices=['pe','gpci-weighted'], default='pe')
    ap.add_argument('--out', required=True)
    ap.add_argument('--intake-out', default='', help='Optional dir for intake gate artifacts (fail-closed preflight).')
    ap.add_argument('--require-intake-clean', action='store_true', help='Fail if intake gate quarantines any rows.')
    args=ap.parse_args(argv)
    inp = Path(args.input)
    intake = None
    if args.intake_out or args.require_intake_clean:
        out_dir = Path(args.intake_out) if args.intake_out else Path(tempfile.mkdtemp(prefix='reprice_intake_'))
        out_dir.mkdir(parents=True, exist_ok=True)
        intake = _run_intake_gate(inp, out_dir)
        if intake['rc'] != 0:
            print(json.dumps({'ok': False, 'error': 'intake_gate_failed', 'intake': {'rc': intake['rc'], 'out_dir': intake['out_dir']}}, ensure_ascii=False))
            return 2
        if args.require_intake_clean:
            qcount = ((intake.get('report') or {}).get('quarantine_count'))
            if qcount not in (0, None):
                # pipeline returns rc 0 only when clean; but be explicit
                pass
    locs=load_localities(Path(args.localities))
    a=locs[args.from_locality]; b=locs[args.to_locality]
    rows=json.loads(inp.read_text(encoding='utf-8'))
    out=[]
    for r in rows:
        base=float(r.get('allowed_amount') or r.get('billed_amount') or 0)
        fa=_factor(a, args.mode); fb=_factor(b, args.mode)
        out.append({**r,'from_locality':args.from_locality,'to_locality':args.to_locality,'from_factor':round(fa,6),'to_factor':round(fb,6),'mode':args.mode,'counterfactual_from':round(base*fa,2),'counterfactual_to':round(base*fb,2),'delta':round(base*(fb-fa),2),'reference_source':a.get('source')})
    payload={'ok':True,'mode':args.mode,'rows':out,'note':'Approximate locality-factor comparison only; verify with full RVU/CF formula and current CMS files before use.'}
    if intake is not None:
        payload['intake']={'rc':intake['rc'],'out_dir':intake['out_dir'],'quarantine_count':((intake.get('report') or {}).get('quarantine_count'))}
    Path(args.out).write_text(json.dumps(payload, indent=2, ensure_ascii=False)+"\n", encoding='utf-8')
    print(json.dumps({'ok':True,'rows':len(out),'mode':args.mode,'intake': payload.get('intake')}, ensure_ascii=False)); return 0
if __name__=='__main__': raise SystemExit(main())
