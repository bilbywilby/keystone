#!/usr/bin/env python3
"""Compare two aggregate denial/reversal summaries and flag shifts (stdlib-only, no PHI)."""
from __future__ import annotations
import argparse, json
from pathlib import Path

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--baseline', required=True)
    ap.add_argument('--current', required=True)
    args=ap.parse_args(argv)
    b=json.loads(Path(args.baseline).read_text(encoding='utf-8'))
    c=json.loads(Path(args.current).read_text(encoding='utf-8'))
    # expects {"rates":[{"key":..., "denial_rate_pct": number, "n": int}]}
    bmap={r['key']:r for r in b.get('rates',[]) if isinstance(r,dict) and 'key' in r}
    cmap={r['key']:r for r in c.get('rates',[]) if isinstance(r,dict) and 'key' in r}
    alerts=[]
    for k in sorted(set(bmap)|set(cmap)):
        br=bmap.get(k,{}); cr=cmap.get(k,{})
        bn=br.get('n',0); cn=cr.get('n',0)
        if bn < 30 or cn < 30:
            alerts.append({'key':k,'status':'NOT_ENOUGH_DATA','baseline_n':bn,'current_n':cn}); continue
        bd=br.get('denial_rate_pct'); cd=cr.get('denial_rate_pct')
        if isinstance(bd,(int,float)) and isinstance(cd,(int,float)):
            delta=round(cd-bd,2)
            if abs(delta) >= 10:
                alerts.append({'key':k,'status':'SHIFT','delta_pct_points':delta,'baseline':bd,'current':cd,'baseline_n':bn,'current_n':cn})
    print(json.dumps({'ok':True,'alerts':alerts,'note':'Aggregate-only signal; not proof of wrongdoing.'}, ensure_ascii=False, indent=2))
    return 0
if __name__=='__main__': raise SystemExit(main())
