#!/usr/bin/env python3
"""Export a print-friendly case packet (HTML + markdown copy) from audit outputs.

Purpose: make Keystone results easy for Peepaw/Meemaw to review or print/save as PDF.
No network, no deps.
"""
from __future__ import annotations
import argparse, html, json
from pathlib import Path

TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Keystone Case Packet</title>
<style>
  body{{font-family:Arial,sans-serif;max-width:900px;margin:0 auto;padding:20px;line-height:1.5;color:#111;background:#fff}}
  h1{{font-size:28px;margin:0 0 8px}} h2{{font-size:22px;margin-top:24px}}
  .card{{border:2px solid #333;border-radius:10px;padding:16px;margin:12px 0}}
  .warn{{border-color:#8a4b00;background:#fff8ef}}
  .ok{{border-color:#1f6a3a;background:#f3fbf6}}
  .big{{font-size:20px}}
  button{{font-size:20px;padding:14px 18px;border-radius:10px;border:2px solid #333;background:#f5f5f5;margin:6px 8px 6px 0}}
  pre{{white-space:pre-wrap;word-break:break-word;font-size:15px}}
  .small{{color:#444;font-size:14px}}
  @media print{{ .no-print{{display:none}} body{{padding:0}} }}
</style>
</head>
<body>
  <div class="no-print">
    <button onclick="window.print()">🖨️ Print / Save as PDF</button>
  </div>
  <h1>Keystone Case Packet</h1>
  <p class="small">Generated locally. No data uploaded. Review before taking action.</p>
  <div class="card {status_class}">
    <h2>Status</h2>
    <p class="big"><strong>{status}</strong></p>
    <p>{status_note}</p>
  </div>
  <div class="card">
    <h2>What to do next / Qué hacer ahora</h2>
    <ul class="big">
      <li>Read the report below. Circle anything that does not match your papers. / Lea el reporte. Marque lo que no coincide.</li>
      <li>If status is BLOCKED, answer the verification questions before sending appeals. / Si dice BLOCKED, responda las preguntas antes de apelar.</li>
      <li>Keep this packet with your EOB/denial letter/envelope. / Guarde este paquete con su EOB/carta/sobre.</li>
      <li>Use “Print / Save as PDF” to keep a copy. / Use “Print / Save as PDF” para guardar una copia.</li>
    </ul>
  </div>
  <div class="card">
    <h2>Case receipt</h2>
    <pre>{receipt}</pre>
  </div>
  <div class="card">
    <h2>Report</h2>
    <pre>{report}</pre>
  </div>
  {extra}
  <div class="card">
    <h2>Official help (verified links)</h2>
    <ul>
      <li>PA Medicaid/COMPASS: <a href="https://www.compass.dhs.pa.gov/">compass.dhs.pa.gov</a> (DHS Consumer Service Center: 1-866-550-4355)</li>
      <li>PA DHS Medicaid info: <a href="https://www.pa.gov/agencies/dhs/resources/medicaid">pa.gov/agencies/dhs/resources/medicaid</a></li>
      <li>PA Insurance Dept: <a href="https://www.pa.gov/agencies/insurance">pa.gov/agencies/insurance</a></li>
      <li>No Surprises Help Desk (CMS): 1-800-985-3059 · <a href="https://www.cms.gov/medical-bill-rights/help">cms.gov/medical-bill-rights/help</a></li>
      <li>Pennie: <a href="https://www.pennie.com/connect/">pennie.com/connect</a></li>
    </ul>
    <p class="small">Links checked 2026-12-26. Confirm hours/details on official pages.</p>
  </div>
  <p class="small">Keystone Health — local/offline packet. Not legal advice.</p>
</body>
</html>
"""


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--report', required=True)
    ap.add_argument('--receipt', required=True)
    ap.add_argument('--out-html', required=True)
    ap.add_argument('--out-md', default='')
    ap.add_argument('--extra-md', action='append', default=[])
    args = ap.parse_args(argv)
    report = Path(args.report).read_text(encoding='utf-8', errors='replace') if Path(args.report).exists() else '(report missing)'
    receipt_txt = Path(args.receipt).read_text(encoding='utf-8', errors='replace') if Path(args.receipt).exists() else '{}'
    status = 'UNKNOWN'
    note = 'Review the report.'
    try:
        robj = json.loads(receipt_txt)
        status = str(robj.get('status', 'UNKNOWN'))
        note = 'No unknowns hard-block gate failure detected. Still review before external action.' if status == 'OK' else 'Blocked by unresolved unknowns/HARD_BLOCKs. Do not export appeal/IDR math yet.'
    except Exception:
        pass
    extras = []
    for p in args.extra_md:
        pp = Path(p)
        if pp.exists():
            txt = pp.read_text(encoding='utf-8', errors='replace')
            extras.append(f'<div class="card"><h2>{html.escape(pp.name)}</h2><pre>{html.escape(txt)}</pre></div>')
    extra = '\n'.join(extras)
    doc = TEMPLATE.format(
        status_class='ok' if status == 'OK' else 'warn',
        status=html.escape(status),
        status_note=html.escape(note),
        receipt=html.escape(receipt_txt),
        report=html.escape(report),
        extra=extra,
    )
    out = Path(args.out_html)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding='utf-8')
    if args.out_md:
        md = f"# Keystone Case Packet\n\n## Status\n{status}\n\n{note}\n\n## Receipt\n```json\n{receipt_txt}\n```\n\n## Report\n\n{report}\n"
        for p in args.extra_md:
            pp = Path(p)
            if pp.exists():
                md += f"\n\n## {pp.name}\n\n{pp.read_text(encoding='utf-8', errors='replace')}\n"
        md += "\n\n## Official help (verified links)\n- PA Medicaid/COMPASS: https://www.compass.dhs.pa.gov/ (DHS Consumer Service Center: 1-866-550-4355)\n- PA DHS Medicaid info: https://www.pa.gov/agencies/dhs/resources/medicaid\n- PA Insurance Dept: https://www.pa.gov/agencies/insurance\n- No Surprises Help Desk (CMS): 1-800-985-3059 https://www.cms.gov/medical-bill-rights/help\n- Pennie: https://www.pennie.com/connect/\n\nLinks checked 2026-12-26. Confirm hours/details on official pages.\n"
        Path(args.out_md).write_text(md, encoding='utf-8')
    print(json.dumps({'ok': True, 'out_html': str(out), 'out_md': args.out_md or None, 'status': status}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
