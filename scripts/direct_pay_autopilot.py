#!/usr/bin/env python3
"""One-command direct-pay autopilot (stdlib-only).

Inputs: bill.json (+ optional --mrf-json/--gfe-json). Outputs: dispute packet JSON
and a bilingual counter-offer/validation letter text.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import date
import os
import stat
import sys
import re
from datetime import date
from decimal import Decimal, InvalidOperation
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
from wildcards.bill_intake import normalize_bill_lines
from wildcards.duplicate_line_detector import detect_duplicate_lines
from wildcards.coverage_charity_router import route_coverage_charity
from wildcards.dispute_timeline_ledger import build_dispute_timeline_ledger
from wildcards.ocr_handoff_queue import build_handoff_queue
from wildcards.money import to_cents as _money_to_cents


def _canonical_fingerprint(payload: Any) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _claim_line_fingerprint(line: Mapping[str, Any]) -> str:
    key = {
        "date_of_service": str(line.get("date_of_service") or line.get("dos") or line.get("service_date") or ""),
        "code": str(line.get("code") or line.get("cpt") or line.get("hcpcs") or line.get("cpt_hcpcs") or "").strip().upper(),
        "modifier": str(line.get("modifier") or line.get("modifiers") or "").strip().upper(),
        "units": str(line.get("units", "1")),
        "billed_cents": str(line.get("billed_cents") or line.get("charged_cents") or line.get("amount_cents") or "0"),
    }
    return _canonical_fingerprint(key)


def _reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _read_regular_text(path: str | Path) -> str:
    if str(path) == "-":
        return sys.stdin.read()
    target = Path(path)
    if target.is_symlink():
        raise ValueError(f"Refusing symlinked input: {target}")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(target, flags)
    try:
        mode = os.fstat(fd).st_mode
        if not stat.S_ISREG(mode):
            raise ValueError(f"Not a regular input file: {target}")
        chunks = []
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            chunks.append(chunk)
    finally:
        os.close(fd)
    raw = b"".join(chunks)
    if raw.startswith(b"\xef\xbb\xbf"):
        raise ValueError(f"UTF-8 BOM is not accepted: {target}")
    return raw.decode("utf-8")


def _load_json(path: str | Path):
    text = _read_regular_text(path)
    return json.loads(text, object_pairs_hook=_reject_duplicate_keys)


def _validate_iso_date(value: Any, field: str, *, required: bool = False) -> str:
    if value is None or str(value).strip() == "":
        if required:
            raise ValueError(f"{field} is required")
        return ""
    text = str(value).strip()
    try:
        date.fromisoformat(text)
    except ValueError as exc:
        raise ValueError(f"{field} must be an ISO-8601 date") from exc
    return text


def _validate_cents(value: Any, field: str) -> int:
    if isinstance(value, bool) or isinstance(value, float):
        raise ValueError(f"{field} must be integer cents or a decimal-dollar string")
    if isinstance(value, int):
        if value < 0:
            raise ValueError(f"{field} cannot be negative")
        return value
    if isinstance(value, str):
        text = value.strip().replace("$", "").replace(",", "")
        if not text:
            raise ValueError(f"{field} cannot be empty")
        try:
            amount = Decimal(text)
        except InvalidOperation as exc:
            raise ValueError(f"{field} must be integer cents or a decimal-dollar string") from exc
        if amount < 0:
            raise ValueError(f"{field} cannot be negative")
        if "." in text:
            cents = amount * Decimal("100")
            if cents != cents.to_integral_value():
                raise ValueError(f"{field} may have at most two decimal places")
            return int(cents)
        return int(amount)
    raise ValueError(f"{field} must be integer cents or a decimal-dollar string")


def _validate_direct_pay_schema(payload: Any) -> None:
    if not isinstance(payload, dict):
        raise ValueError("bill-json must be a JSON object or array")
    if "lines" not in payload and "billed_lines" not in payload and "line_items" not in payload and "items" not in payload and "charges" not in payload and "services" not in payload:
        raise ValueError("bill-json must contain a supported line/items collection")
    bill_date = payload.get("bill_date") or payload.get("initial_bill_date") or payload.get("service_date")
    _validate_iso_date(bill_date, "bill_date")

    line_key = None
    for key in ("billed_lines", "lines", "line_items", "items", "charges", "services"):
        if isinstance(payload.get(key), list):
            line_key = key
            break
    if line_key:
        for index, line in enumerate(payload[line_key]):
            if not isinstance(line, dict):
                raise ValueError(f"lines[{index}] must be a JSON object")
            code = line.get("code") or line.get("cpt") or line.get("hcpcs") or line.get("cpt_hcpcs") or line.get("procedure_code") or line.get("charge_code")
            if code is None or not str(code).strip():
                raise ValueError(f"lines[{index}.code] is required")
            code_text = str(code).strip().upper()
            if not re.fullmatch(r"[A-Z0-9][A-Z0-9.-]{1,19}", code_text):
                raise ValueError(f"lines[{index}.code] has unsupported characters")
            billed = None
            billed_field = None
            for key in ("billed_cents", "charged_cents", "amount_cents", "charge_cents", "billed", "charge", "amount"):
                if key in line:
                    billed = line[key]
                    billed_field = key
                    break
            if billed is None:
                raise ValueError(f"lines[{index}.billed_cents] is required")
            _validate_cents(billed, f"lines[{index}.{billed_field}]")
            dos = line.get("date_of_service") or line.get("dos") or line.get("service_date")
            if dos is not None:
                _validate_iso_date(dos, f"lines[{index}.date_of_service]")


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


def _validate_bill_payload(bill_obj: dict) -> dict:
    source = bill_obj.get("source_document")
    if source is None:
        return {"status": "NO_SOURCE_METADATA", "manual_review_required": False}
    if not isinstance(source, dict):
        raise ValueError("source_document must be an object")
    kind = str(source.get("kind") or source.get("type") or "").strip().lower()
    ocr = source.get("ocr") if isinstance(source.get("ocr"), dict) else {}
    scanned = kind in {"scan", "scanned", "pdf_scan", "image", "photo", "ocr"} or bool(ocr)
    if not scanned:
        return {"status": "STRUCTURED_SOURCE", "manual_review_required": bool(source.get("manual_review_required", False)), "kind": kind}
    confidence = ocr.get("confidence", source.get("ocr_confidence"))
    engine = ocr.get("engine", source.get("ocr_engine"))
    version = ocr.get("engine_version", source.get("ocr_engine_version"))
    manual = ocr.get("manual_review_required", source.get("manual_review_required"))
    if confidence is None or engine in (None, "") or version in (None, "") or manual is None:
        raise ValueError("scanned/OCR inputs require ocr.confidence, ocr.engine, ocr.engine_version, and ocr.manual_review_required")
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not (0.0 <= float(confidence) <= 1.0):
        raise ValueError("ocr.confidence must be a number between 0 and 1")
    if not isinstance(engine, str) or not engine.strip() or not isinstance(version, str) or not version.strip():
        raise ValueError("ocr engine metadata must be non-empty strings")
    if not isinstance(manual, bool):
        raise ValueError("ocr.manual_review_required must be boolean")
    if float(confidence) < 0.95 and manual is not True:
        raise ValueError("low-confidence OCR requires manual_review_required=true")
    return {
        "status": "OCR_METADATA_PRESENT",
        "kind": kind or "ocr",
        "confidence": float(confidence),
        "engine": engine.strip(),
        "engine_version": version.strip(),
        "manual_review_required": manual,
    }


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

    for input_arg in (args.bill_json, args.mrf_json, args.gfe_json, args.benchmark_json, args.crosswalk_json):
        if input_arg and str(input_arg) != "-":
            target = Path(input_arg)
            if target.is_symlink():
                raise ValueError(f"Refusing symlinked input: {target}")

    bill = _load_json(Path(args.bill_json))
    if isinstance(bill, list):
        _validate_direct_pay_schema({"lines": bill})
        billed_lines = bill
        bill_obj = {}
    elif isinstance(bill, dict):
        _validate_direct_pay_schema(bill)
        bill_obj = bill
        billed_lines = _as_list(bill.get("billed_lines") or bill.get("lines") or bill.get("line_items") or bill.get("items") or bill.get("claim_lines") or bill.get("charges") or bill.get("services"))
    else:
        raise ValueError("bill-json must be a JSON object or array")

    source_document_review = _validate_bill_payload(bill_obj) if isinstance(bill_obj, dict) else {"status": "NO_SOURCE_METADATA", "manual_review_required": False}

    mrf_rows = []
    mrf_meta = None
    if args.mrf_json:
        loaded = load_mrf_rows(args.mrf_json, fmt=args.mrf_format)
        mrf_rows = _as_list(loaded.get("rows"))
        mrf_meta = {"source_path": loaded.get("source_path"), "source_format": loaded.get("format"), "snapshot_sha256": loaded.get("snapshot_sha256")}

    gfe_lines = []
    gfe_items = []
    actual_lines = []

    normalized = normalize_bill_lines(list(billed_lines))
    packet_errors = normalized.get("errors") or []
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

    normalized = normalize_bill_lines(list(billed_lines))
    packet_errors = normalized.get("errors") or []
    if not packet_errors:
        billed_lines = list(normalized.get("lines") or [])
    claim_lines = list(billed_lines)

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

    packet["bill_intake"] = normalized
    packet["duplicate_line_review"] = detect_duplicate_lines(lines=billed_lines)

    line_fingerprints = []
    seen_line_fingerprints = set()
    duplicate_line_fingerprints = []
    for index, line in enumerate(billed_lines):
        fingerprint = _claim_line_fingerprint(line)
        row = {"index": index, "line_fingerprint_sha256": fingerprint}
        if fingerprint in seen_line_fingerprints:
            duplicate_line_fingerprints.append(fingerprint)
        else:
            seen_line_fingerprints.add(fingerprint)
        line_fingerprints.append(row)
    packet["source_document_review"] = source_document_review
    packet["claim_fingerprints"] = {
        "claim_fingerprint_sha256": _canonical_fingerprint({
            "case_id": args.case_id,
            "bill_sha256": packet.get("input_provenance", {}).get("bill_sha256"),
            "line_fingerprints": [row["line_fingerprint_sha256"] for row in line_fingerprints],
        }),
        "line_count": len(line_fingerprints),
        "lines": line_fingerprints,
        "duplicate_fingerprint_count": len(set(duplicate_line_fingerprints)),
    }
    if duplicate_line_fingerprints:
        packet.setdefault("next_steps", [])
        msg = "Review duplicate line fingerprints before dispute; same service/code/modifier/amount appears more than once."
        if msg not in packet["next_steps"]:
            packet["next_steps"].append(msg)
    if source_document_review.get("manual_review_required"):
        packet.setdefault("next_steps", [])
        msg = "Manual OCR/document review required before sending any dispute."
        if msg not in packet["next_steps"]:
            packet["next_steps"].insert(0, msg)

    ocr_items = bill_obj.get("ocr_items") if isinstance(bill_obj.get("ocr_items"), list) else []
    if ocr_items:
        salt = hashlib.sha256((packet.get("claim_fingerprint_sha256") or str(args.case_id)).encode("utf-8")).digest()
        ocr_handoff = build_handoff_queue(ocr_items, salt)
        ocr_manual_review = ocr_handoff["needs_review"] > 0
        packet["ocr_handoff"] = {
            "engine": ocr_handoff["schema_version"],
            "total": ocr_handoff["total"],
            "needs_review": ocr_handoff["needs_review"],
            "ready_for_audit": ocr_handoff["ready_for_audit"],
            "manual_review_required": ocr_manual_review,
            "queue": ocr_handoff["queue"],
        }
    else:
        ocr_manual_review = False
        packet["ocr_handoff"] = {
            "engine": "none",
            "total": 0,
            "needs_review": 0,
            "ready_for_audit": 0,
            "manual_review_required": False,
            "queue": [],
        }
    source_manual_review = bool(source_document_review.get("manual_review_required"))
    packet["manual_review_required"] = bool(source_manual_review or ocr_manual_review)

    charity_profile = None
    if isinstance(bill_obj.get("section_501r"), dict) or isinstance(bill_obj.get("fap_profile"), dict):
        raw_fap = bill_obj.get("fap_profile") if isinstance(bill_obj.get("fap_profile"), dict) else {}
        allowed_fap_keys = {
            "is_nonprofit", "fap_policy_seen", "fap_application_submitted",
            "income_docs_ready", "bill_in_collections", "financial_assistance_screened",
        }
        fap_profile = {key: value for key, value in raw_fap.items() if key in allowed_fap_keys}
        unsupported_fap_fields = sorted(set(raw_fap) - allowed_fap_keys)
        charity_profile = route_coverage_charity(
            section_501r=bill_obj.get("section_501r") if isinstance(bill_obj.get("section_501r"), dict) else None,
            fap_profile=fap_profile or None,
        )
        if unsupported_fap_fields:
            charity_profile["unsupported_profile_fields"] = unsupported_fap_fields
            charity_profile["next_steps"] = list(charity_profile.get("next_steps") or []) + [
                "Review unsupported FAP profile fields manually; they were not used to determine eligibility."]
    packet["charity_coverage_route"] = charity_profile or {
        "engine": "coverage_charity_router",
        "route": "UNKNOWN_PENDING_REVIEW",
        "next_steps": ["Ask the hospital for financial-assistance/FAP and 501(r) policy information; do not infer eligibility."],
        "disclaimer": "Informational routing only. Verify hospital policy, eligibility, and coverage options before action.",
    }

    events = bill_obj.get("timeline_events") if isinstance(bill_obj.get("timeline_events"), list) else []
    packet["dispute_timeline"] = build_dispute_timeline_ledger(
        case_id=args.case_id,
        events=events,
    )

    for block in (packet["charity_coverage_route"],):
        packet.setdefault("next_steps", [])
        for step in block.get("next_steps") or []:
            if step not in packet["next_steps"]:
                packet["next_steps"].append(step)

    letter = plan_settlement_offer(
        account_ref=args.account_ref or args.case_id,
        provider_or_collector=args.provider or str((bill_obj.get("provider") or bill_obj.get("provider_name") or bill_obj.get("facility") or bill_obj.get("facility_name") or bill_obj.get("hospital") or "Provider") if isinstance(bill_obj, dict) else "Provider"),
        billed_cents=resolved_billed_cents if resolved_billed_cents is not None else 0,
        cash_cents=bill_obj.get("cash_cents") if isinstance(bill_obj, dict) else None,
        medicare_cents=bill_obj.get("medicare_cents") if isinstance(bill_obj, dict) else None,
    )

    out = Path(args.out_dir)
    if out.is_symlink():
        raise ValueError(f"Refusing symlinked output directory: {out}")

    def _path_sha(path: str | None) -> str | None:
        if not path or str(path) == "-":
            return None
        target = Path(path)
        if target.is_symlink():
            raise ValueError(f"Refusing symlinked provenance input: {target}")
        return hashlib.sha256(target.read_bytes()).hexdigest()

    packet["input_provenance"] = {
        "bill_sha256": _path_sha(args.bill_json),
        "mrf_sha256": _path_sha(args.mrf_json),
        "gfe_sha256": _path_sha(args.gfe_json),
        "benchmark_sha256": _path_sha(args.benchmark_json),
        "crosswalk_sha256": _path_sha(args.crosswalk_json),
    }
    packet["claim_fingerprints"] = {
        "claim_fingerprint_sha256": _canonical_fingerprint({
            "case_id": args.case_id,
            "bill_sha256": packet["input_provenance"].get("bill_sha256"),
            "line_fingerprints": [row["line_fingerprint_sha256"] for row in line_fingerprints],
        }),
        "line_count": len(line_fingerprints),
        "lines": line_fingerprints,
        "duplicate_fingerprint_count": len(set(duplicate_line_fingerprints)),
    }
    packet["packet_sha256"] = hashlib.sha256(
        json.dumps({k: v for k, v in packet.items() if k != "packet_sha256"}, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()

    _atomic_write(out / "dispute_packet.json", json.dumps(packet, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    _atomic_write(out / "settlement_letter_en.txt", (letter["letter"]["en"] or "") + "\n")
    _atomic_write(out / "settlement_letter_es.txt", (letter["letter"]["es"] or "") + "\n")
    _atomic_write(out / "summary.json", json.dumps({
        "case_id": args.case_id,
        "billed_cents": resolved_billed_cents,
        "packet_sha256": packet.get("packet_sha256"),
        "manual_review_required": bool(packet.get("manual_review_required")),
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
        "manual_review_required": bool(packet.get("manual_review_required")),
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
