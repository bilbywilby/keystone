#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
from wildcards.wc_api import dispatch

def main(argv=None):
    ap = argparse.ArgumentParser(description="Direct-pay bill audit (informational, fail-closed).")
    ap.add_argument('--input', required=True, help='JSON file with claim_id/lines/benchmark_source/benchmark_date/threshold_pct/text/cohort_size/min_k/lang')
    ap.add_argument('--output', help='Write JSON result to file')
    args = ap.parse_args(argv)
    payload = json.loads(Path(args.input).read_text(encoding='utf-8'))
    res = dispatch('direct_pay_audit_pack', payload)
    out = json.dumps(res, sort_keys=True, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(out + '\n', encoding='utf-8')
    print(out)
    return 0 if res.get('result',{}).get('ok') else 2

if __name__ == '__main__':
    raise SystemExit(main())
