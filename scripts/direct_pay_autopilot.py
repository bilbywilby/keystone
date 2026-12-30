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
from wildcards.cash_price_benchmark_gate import evaluate_cash_price_benchmark_gate
from wildcards.charge_code_crosswalk import apply_charge_code_crosswalk
from wildcards.unbundling_stripper import strip_unbundling_and_duplicates
from wildcards.statute_packet_router import route_statute_packet
from wildcards.money import to_cents as _money_to_cents


def _load_json(path: str | Path):
    if str(path) == "-":
        return json.loads(sys.stdin.read())
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _as_list(v):
    if isinstance(v, list):
        return list(v)
    if isinstance(v, dict):
        for k in ("rows", "items", "rates", "data", "benchmark_rows", "reference_rows", "allowed_amounts", "gfe_lines", "gfe_items", "claim_lines"):
            vv = v.get(k)
            if isinstance(vv, list):
                return list(vv)
    return []


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Direct-pay dispute autopilot: bill + optional MRF/GFE/benchmark/crosswalk -> dispute packet + counter-offer letter.",
        epilog="Example: python3 scripts/direct_pay_autopilot.py --bill-json bill.json --mrf-json rates.json --out-dir out/case1",
    )
    ap.add_argument("--bill-json", required=True, help="Bill JSON (object with billed_lines/lines/items or array)")
    ap.add_argument("--mrf-json", help="Optional local MRF snapshot JSON/CSV")
    ap.add_argument("--mrf-format", default="auto", choices=["auto", "json", "csv"])
    ap.add_argument("--gfe-json", help="Optional GFE JSON (array or object with gfe_lines/gfe_items)")
    ap.add_argument("--benchmark-json", help="Optional benchmark/reference JSON array (cash/state rates)")
    ap.add_argument("--crosswalk-json", help="Optional charge-code crosswalk JSON array")
    ap.add_argument("--case-id", default="CASE-LOCAL")
    ap.add_argument("--account-ref", default="")
    ap.add_argument("--provider", default="")
    ap.add_argument("--billed-cents", type=int, default=None)
    ap.add_argument("--as-of", default=None)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--summary-format", choices=["json","text"], default="json", help="Stdout summary format (default: json)")
    args = ap.parse_args(argv)

    bill = _load_json(Path(args.bill_json))
    if isinstance(bill, list):
        billed_lines = bill
        bill_obj = {}
    elif isinstance(bill, dict):
        bill_obj = bill
        billed_lines = _as_list(bill.get("billed_lines") or bill.get("lines") or bill.get("line_items") or bill.get("items") or bill.get("claim_lines") or bill.get("charges") or bill.get("services"))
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

    crosswalk_rows = _as_list(_load_json(Path(args.crosswalk_json))) if args.crosswalk_json else []
    if crosswalk_rows:
        cw = apply_charge_code_crosswalk(lines=billed_lines, crosswalk=crosswalk_rows)
        billed_lines = list(cw.get("lines") or billed_lines)
        claim_lines = list(billed_lines)
    else:
        cw = None

    benchmark_rows = _as_list(_load_json(Path(args.benchmark_json))) if args.benchmark_json else []
    if not benchmark_rows and mrf_rows:
        # use raw MRF rows as benchmark reference when no explicit benchmark provided
        benchmark_rows = mrf_rows

    resolved_billed_cents = args.billed_cents
    if resolved_billed_cents is None and isinstance(bill_obj, dict):
        for key in ("billed_cents", "total_cents", "amount_due_cents", "balance_due_cents", "charged_cents", "total_due_cents", "amount_cents"):
            if key in bill_obj and bill_obj[key] is not None and str(bill_obj[key]).strip() != "":
                try:
                    resolved_billed_cents = _money_to_cents(bill_obj[key], key)
                    break
                except Exception:
                    pass
        if resolved_billed_cents is None:
            for key in ("total", "amount_due", "balance_due", "total_due", "amount", "patient_balance"):
                if key in bill_obj and bill_obj[key] is not None and str(bill_obj[key]).strip() != "":
                    try:
                        from decimal import Decimal, ROUND_HALF_UP
                        s = str(bill_obj[key]).strip().replace("$","").replace(",","")
                        resolved_billed_cents = int((Decimal(s) * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
                        break
                    except Exception:
                        pass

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
        billed_cents=resolved_billed_cents,
    )
    if mrf_meta:
        packet["mrf_source"] = mrf_meta
    if cw is not None:
        packet["charge_code_crosswalk"] = {"unmapped_count": cw.get("unmapped_count"), "line_count": cw.get("line_count")}
    benchmark_gate = evaluate_cash_price_benchmark_gate(billed_lines=billed_lines, benchmark_rows=benchmark_rows, threshold_pct="110") if (billed_lines) else None
    if benchmark_gate is not None:
        packet["benchmark_gate"] = benchmark_gate
        packet.setdefault("next_steps", [])
        # prepend gate next steps (deduped) to keep demand/over-benchmark visible
        seen=set(packet.get("next_steps") or [])
        merged=[]
        for step in (benchmark_gate.get("next_steps") or []) + (packet.get("next_steps") or []):
            if step not in seen: seen.add(step); merged.append(step)
        packet["next_steps"]=merged
    ncci = strip_unbundling_and_duplicates(payload={"lines": billed_lines})
    packet["coding_checks"] = {"ncci": ncci.get("ncci"), "duplicates": ncci.get("duplicates")}
    packet["statute_route"] = route_statute_packet(
        facility_type=str(bill_obj.get("facility_type") or ""),
        nonprofit_501c3=bill_obj.get("nonprofit_501c3") if isinstance(bill_obj.get("nonprofit_501c3"), bool) else None,
        has_gfe=bool(gfe_lines or gfe_items),
        has_collections=bool(bill_obj.get("collections") or bill_obj.get("collector_contacted")),
        state=str(bill_obj.get("state") or "PA"),
    )

    letter = plan_settlement_offer(
        account_ref=args.account_ref or args.case_id,
        provider_or_collector=args.provider or str((bill_obj.get("provider") or bill_obj.get("provider_name") or bill_obj.get("facility") or bill_obj.get("facility_name") or bill_obj.get("hospital") or "Provider") if isinstance(bill_obj, dict) else "Provider"),
        billed_cents=resolved_billed_cents if resolved_billed_cents is not None else 0,
        cash_cents=bill_obj.get("cash_cents") if isinstance(bill_obj, dict) else None,
        medicare_cents=bill_obj.get("medicare_cents") if isinstance(bill_obj, dict) else None,
    )

    out = Path(args.out_dir)
    _atomic_write(out / "dispute_packet.json", json.dumps(packet, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    _atomic_write(out / "settlement_letter_en.txt", (letter["letter"]["en"] or "") + "\n")
    _atomic_write(out / "settlement_letter_es.txt", (letter["letter"]["es"] or "") + "\n")
    _atomic_write(out / "summary.json", json.dumps({
        "case_id": args.case_id,
        "billed_cents": resolved_billed_cents,
        "packet_sha256": packet.get("packet_sha256"),
        "benchmark_gate": (packet.get("benchmark_gate") or {}).get("gate_status") or (packet.get("benchmark_gate") or {}).get("status"),
        "coding_checks_present": bool(packet.get("coding_checks")),
        "statute_ids": [i.get("id") for i in (packet.get("statute_route") or {}).get("includes", []) if isinstance(i, dict)],
        "next_steps": packet.get("next_steps", []),
        "recommended_counter_cents": letter.get("recommended_counter_cents"),
        "mrf_source": mrf_meta,
    }, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    payload = {
        "ok": True,
        "out_dir": str(out),
        "packet_json": str(out / "dispute_packet.json"),
        "letter_en_txt": str(out / "settlement_letter_en.txt"),
        "letter_es_txt": str(out / "settlement_letter_es.txt"),
        "summary_json": str(out / "summary.json"),
        "packet_sha256": packet.get("packet_sha256"),
        "billed_cents": resolved_billed_cents,
    }
    if args.summary_format == "text":
        lines = [
            f"ok: true",
            f"case_id: {args.case_id}",
            f"billed_cents: {resolved_billed_cents}",
            f"out_dir: {out}",
            f"packet_sha256: {packet.get('packet_sha256')}",
            f"packet_json: {out / 'dispute_packet.json'}",
            f"letter_en_txt: {out / 'settlement_letter_en.txt'}",
            f"letter_es_txt: {out / 'settlement_letter_es.txt'}",
            f"summary_json: {out / 'summary.json'}",
        ]
        gate = packet.get("benchmark_gate") or {}
        if gate.get("gate_status") or gate.get("status"):
            lines.append(f"benchmark_gate: {gate.get('gate_status') or gate.get('status')}")
        route = packet.get("statute_route") or {}
        if route.get("includes"):
            lines.append("statutes: " + ", ".join(i.get("id","") for i in route.get("includes", []) if isinstance(i, dict)))
        ns = packet.get("next_steps") or []
        if ns:
            lines.append("next_steps:")
            for step in ns[:8]:
                lines.append(f"- {step}")
        print("\n".join(lines))
    else:
        print(json.dumps(payload, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
