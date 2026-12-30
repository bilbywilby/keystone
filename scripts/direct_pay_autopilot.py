#!/usr/bin/env python3
"""One-command direct-pay autopilot (stdlib-only).

Inputs: bill.json (+ optional --mrf-json/--gfe-json). Outputs: dispute packet JSON
and a bilingual counter-offer/validation letter text.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from wildcards.mrf_file_loader import load_mrf_rows
from wildcards.dispute_packet_autobuilder import autobuild_dispute_packet
from wildcards.settlement_offer_planner import plan_settlement_offer


def _load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _as_list(v):
    return list(v) if isinstance(v, list) else []


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Direct-pay dispute autopilot (bill + optional MRF/GFE -> packet + letter)")
    ap.add_argument("--bill-json", required=True, help="Bill JSON (object with billed_lines/lines/items or array)")
    ap.add_argument("--mrf-json", help="Optional local MRF snapshot JSON/CSV")
    ap.add_argument("--mrf-format", default="auto", choices=["auto", "json", "csv"])
    ap.add_argument("--gfe-json", help="Optional GFE JSON (array or object with gfe_lines/gfe_items)")
    ap.add_argument("--case-id", default="CASE-LOCAL")
    ap.add_argument("--account-ref", default="")
    ap.add_argument("--provider", default="")
    ap.add_argument("--billed-cents", type=int, default=None)
    ap.add_argument("--as-of", default=None)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args(argv)

    bill = _load_json(Path(args.bill_json))
    if isinstance(bill, list):
        billed_lines = bill
        bill_obj = {}
    elif isinstance(bill, dict):
        bill_obj = bill
        billed_lines = _as_list(bill.get("billed_lines") or bill.get("lines") or bill.get("items") or bill.get("claim_lines"))
    else:
        raise ValueError("bill-json must be a JSON object or array")

    mrf_rows = []
    mrf_meta = None
    if args.mrf_json:
        loaded = load_mrf_rows(args.mrf_json, fmt=args.mrf_format)
        mrf_rows = _as_list(loaded.get("rows"))
        mrf_meta = {"source_path": loaded.get("source_path"), "source_format": loaded.get("format"), "snapshot_sha256": loaded.get("snapshot_sha256")}

    gfe_lines = []
    gfe_items = []
    actual_lines = []
    claim_lines = list(billed_lines)
    bill_date = (bill_obj.get("bill_date") or bill_obj.get("initial_bill_date") or bill_obj.get("service_date"))
    if args.gfe_json:
        gfe = _load_json(Path(args.gfe_json))
        if isinstance(gfe, list):
            gfe_lines = gfe
            gfe_items = gfe
        elif isinstance(gfe, dict):
            gfe_lines = _as_list(gfe.get("gfe_lines") or gfe.get("lines") or gfe.get("items"))
            gfe_items = _as_list(gfe.get("gfe_items") or gfe_lines)
            actual_lines = _as_list(gfe.get("actual_lines"))
            bill_date = bill_date or gfe.get("bill_date") or gfe.get("initial_bill_date")
        else:
            raise ValueError("gfe-json must be a JSON object or array")

    packet = autobuild_dispute_packet(
        case_id=args.case_id,
        billed_lines=billed_lines,
        mrf_rows=mrf_rows,
        gfe_lines=gfe_lines,
        actual_lines=actual_lines or billed_lines,
        gfe_items=gfe_items,
        claim_lines=claim_lines,
        as_of=args.as_of,
        bill_date=bill_date,
        billed_cents=args.billed_cents,
    )
    if mrf_meta:
        packet["mrf_source"] = mrf_meta

    letter = plan_settlement_offer(
        account_ref=args.account_ref or args.case_id,
        provider_or_collector=args.provider or str(bill_obj.get("provider") or "Provider"),
        billed_cents=args.billed_cents if args.billed_cents is not None else int(bill_obj.get("billed_cents") or 0),
        cash_cents=bill_obj.get("cash_cents"),
        medicare_cents=bill_obj.get("medicare_cents"),
    )

    out = Path(args.out_dir)
    _atomic_write(out / "dispute_packet.json", json.dumps(packet, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    _atomic_write(out / "settlement_letter_en.txt", (letter["letter"]["en"] or "") + "\n")
    _atomic_write(out / "settlement_letter_es.txt", (letter["letter"]["es"] or "") + "\n")
    _atomic_write(out / "summary.json", json.dumps({
        "case_id": args.case_id,
        "packet_sha256": packet.get("packet_sha256"),
        "next_steps": packet.get("next_steps", []),
        "recommended_counter_cents": letter.get("recommended_counter_cents"),
        "mrf_source": mrf_meta,
    }, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    print(json.dumps({"ok": True, "out_dir": str(out), "packet_sha256": packet.get("packet_sha256")}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
