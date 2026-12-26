#!/usr/bin/env python3
"""Generate deterministic VoB prompt sheets from an unknowns ledger (stdlib-only).

Purpose:
  Turn UNVERIFIED_CONTRACT_TERM blockers into PHI-free, bilingual-ready VoB call sheets.

Use case:
  After running audit and seeing blockers, generate the exact questions to ask the insurer.

Exit codes:
  0 = success
  1 = validation/gate failure
  2 = I/O/usage error

Examples:
  python3 scripts/generate_vob_prompts.py --ledger unknowns.jsonl --checklist Health/resources/vob_checklist_en_es.json --format md
  python3 scripts/generate_vob_prompts.py --ledger unknowns.jsonl --format json --out /tmp/vob.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "Health" / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from unknowns_ledger import load_jsonl  # noqa: E402
from vob_prompt_generator import build_vob_prompt_sheets  # noqa: E402


def _refuse_bad_path(p: Path) -> None:
    if p.exists() and (p.is_symlink() or not p.is_file()):
        raise ValueError(f"refusing non-regular/symlink path: {p}")


def render_md(sheets: list[dict]) -> str:
    out = ["# VoB Prompt Sheets (PHI-free)", ""]
    if not sheets:
        out += ["No unresolved blockers.", ""]
        return "\n".join(out)
    for s in sheets:
        out.append(f"## {s['prompt_id']} — {s['vob_prompt_key']}")
        out.append("")
        out.append(f"- Artifact/Domain: `{s['artifact_type']}` / `{s['term_domain']}`")
        out.append(f"- Rating area: `{s['rating_area']}` | Severity: `{s['blocking_severity']}` | Fallback: `{s['fallback_policy_used']}`")
        out.append(f"- Claim tokens: {', '.join('`'+t+'`' for t in s['claim_tokens'])}")
        out.append(f"- Blocker IDs: {', '.join('`'+b+'`' for b in s['blocker_ids'])}")
        lines = ', '.join(str(i) for i in s['impacted_line_indices']) or 'none'
        out.append(f"- Impacted lines: {lines}")
        usd = s['total_known_exposure_usd']
        if s["has_null_exposure"] and s["total_known_exposure_cents"] == 0:
            exp = "UNSPECIFIED"
        elif s["has_null_exposure"]:
            exp = f"${usd} + UNSPECIFIED"
        else:
            exp = f"${usd}"
        out.append(f"- Known exposure: {exp}")
        out.append("- Questions:")
        for q in s["questions"]:
            out.append(f"  - {q}")
        out.append(f"- Readback fields: {', '.join(s['readback_fields'])}")
        out.append("")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger", required=True, type=Path)
    ap.add_argument("--checklist", type=Path, help="Optional vob_checklist_en_es.json (reserved for future enrichment)")
    ap.add_argument("--format", choices=["json", "md"], default="json")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--include-non-open", action="store_true")
    args = ap.parse_args(argv)

    try:
        _refuse_bad_path(args.ledger)
        if args.checklist is not None:
            _refuse_bad_path(args.checklist)
            # validate JSON shape (no PII; just ensures file is readable/valid)
            json.loads(args.checklist.read_text(encoding="utf-8"))
        records = load_jsonl(args.ledger)
        sheets = [s.to_dict() for s in build_vob_prompt_sheets(records, include_non_open=args.include_non_open)]
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2 if isinstance(exc, (OSError, IOError, json.JSONDecodeError, ValueError)) and "invalid blocker" not in str(exc) else 1

    payload = {"status": "OK" if not sheets else "BLOCKED", "count": len(sheets), "sheets": sheets}
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n" if args.format == "json" else render_md(sheets)

    try:
        if args.out:
            if args.out.exists() and (args.out.is_symlink() or not args.out.is_file()):
                print(f"ERROR: refusing non-regular/symlink output: {args.out}", file=sys.stderr)
                return 2
            args.out.parent.mkdir(parents=True, exist_ok=True)
            tmp = args.out.with_suffix(args.out.suffix + ".tmp")
            tmp.write_text(text, encoding="utf-8")
            tmp.replace(args.out)
        else:
            sys.stdout.write(text)
    except Exception as exc:
        print(f"ERROR: failed to write output: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
