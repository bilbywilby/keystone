#!/usr/bin/env python3
"""Generate a plain-English case evidence checklist from unknowns ledger (stdlib-only).

Exit codes: 0 ok, 1 validation, 2 I/O/usage.
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "Health" / "src"
if str(SRC) not in sys.path: sys.path.insert(0, str(SRC))
from unknowns_ledger import load_jsonl, unresolved_hard_blocks  # noqa: E402
from vob_prompt_generator import build_vob_prompt_sheets  # noqa: E402

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--ledger', required=True, type=Path)
    ap.add_argument('--out', type=Path)
    args=ap.parse_args(argv)
    try:
        recs = load_jsonl(args.ledger)
        hard = unresolved_hard_blocks(recs)
        sheets = build_vob_prompt_sheets(recs)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2 if isinstance(exc,(OSError,IOError,json.JSONDecodeError)) else 1
    lines=["# Case Evidence Checklist (PHI-free)","",
           f"- Unresolved HARD_BLOCKs: **{len(hard)}** (export blocked until resolved)" if hard else "- Unresolved HARD_BLOCKs: **0**",
           "- Rule: do not guess missing contract terms; verify via VoB/EOC/SBC/accumulator evidence.","",
           "## What to collect / verify",""]
    if not sheets:
        lines.append("- No open blockers. Keep EOB, claim, and any denial letters in the case folder.")
    for s in sheets:
        d=s.to_dict()
        lines.append(f"### {d['vob_prompt_key']} ({d['artifact_type']} / {d['term_domain']})")
        lines.append(f"- Severity: {d['blocking_severity']}")
        lines.append(f"- Claim tokens: {', '.join(d['claim_tokens'])}")
        lines.append(f"- Ask: {d['questions'][0]}")
        lines.append(f"- Readback fields: {', '.join(d['readback_fields'])}")
        lines.append("- Evidence to save: call reference #, date/time, written confirmation/screenshot (no PHI in notes).")
        lines.append("")
    lines += ["## Safety notes","- Do not send SSN/full DOB/member ID in chat or files.","- If carrier refuses/conflicts, keep blocker open and log the discrepancy.",""]
    text='\n'.join(lines)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True); tmp=args.out.with_suffix(args.out.suffix+'.tmp'); tmp.write_text(text,encoding='utf-8'); tmp.replace(args.out)
    else:
        sys.stdout.write(text)
    return 0

if __name__=='__main__': raise SystemExit(main())
