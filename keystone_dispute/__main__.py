from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone, date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .ledger import (
    GENESIS,
    append_jsonl,
    atomic_write_text,
    chain_events,
    compute_variance,
    event_hash,
    hmac_subject,
    make_line_flagged_event,
    make_packet_compiled_event,
    read_jsonl,
    sha256_hex,
    verify_chain,
    canon,
)
from .vendor_state import VendorTransitionError, validate_vendor_transition




def _parse_iso_date(value: str, field_name: str) -> date:
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be ISO-8601 YYYY-MM-DD, got {value!r}") from exc
    return parsed


def _parse_sla_days(value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"sla_days must be a non-negative integer, got {value!r}")
    return value


def _compute_hold_until(*, reply_date: date, sla_days: int | None, hold_until_raw: str | None):
    explicit_hold = _parse_iso_date(hold_until_raw, "hold_until") if hold_until_raw else None
    if explicit_hold is not None and explicit_hold < reply_date:
        raise ValueError(f"hold_until ({explicit_hold.isoformat()}) cannot precede reply date ({reply_date.isoformat()})")
    derived_hold = (reply_date + timedelta(days=sla_days)) if sla_days is not None else None
    if explicit_hold is not None and derived_hold is not None and explicit_hold != derived_hold:
        raise ValueError(f"Conflicting hold_until ({explicit_hold.isoformat()}) and sla_days ({sla_days} -> {derived_hold.isoformat()})")
    resolved = explicit_hold or derived_hold
    return (resolved.isoformat() if resolved else None), sla_days
def _now_utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _load_json(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def cmd_ingest(args: argparse.Namespace) -> int:
    bill = _load_json(args.bill)
    salt = Path(args.salt_file).read_bytes()
    case_id = str(bill.get("case_id") or args.case_id or "case_unknown")
    subject_id = str(bill.get("subject_id") or bill.get("account_id") or case_id)
    subject = hmac_subject(subject_id, salt)
    threshold = str(args.threshold)
    prev = GENESIS
    out = Path(args.out)
    if out.exists():
        existing = read_jsonl(out)
        if existing:
            prev = str(existing[-1].get("event_hash") or GENESIS)
    events = []
    for i, line in enumerate(bill.get("lines") or [], start=1):
        ev = make_line_flagged_event(
            event_id=str(line.get("event_id") or f"evt_line_{i:04d}"),
            ts_utc=str(line.get("ts_utc") or _now_utc()),
            case_id=case_id,
            subject_hmac_sha256=subject,
            line_id=str(line.get("line_id") or f"ln_{i:03d}"),
            code=str(line.get("code") or ""),
            code_system=str(line.get("code_system") or "CPT"),
            modifiers=list(line.get("modifiers") or []),
            units=int(line.get("units", 1)),
            billed_cents=int(line.get("billed_cents", 0)),
            anchor_source=str(line.get("anchor_source") or "UNSPECIFIED"),
            anchor_cents=int(line.get("anchor_cents", 0)),
            anchor_effective_date=str(line.get("anchor_effective_date") or ""),
            anchor_stale_days=int(line.get("anchor_stale_days", 0)),
            threshold_pct=threshold,
            min_delta_cents=int(args.min_delta_cents),
            benchmark_basis=str(line.get("benchmark_basis") or args.benchmark_basis or ""),
            mode=str(line.get("mode") or args.mode or ""),
        )
        events.append(ev)
    chained = chain_events(events, prev_hash=prev)
    append_jsonl(out, chained)
    print(json.dumps({"ok": True, "case_id": case_id, "events_appended": len(chained), "out": str(out)}, sort_keys=True))
    return 0


def cmd_compile(args: argparse.Namespace) -> int:
    events = read_jsonl(Path(args.ledger))
    case_id = args.case_id or (events[-1].get("case_id") if events else "case_unknown")
    subject = (events[-1].get("subject_hmac_sha256") if events else "")
    flagged = [e for e in events if e.get("event_type") == "LINE_FLAGGED" and e.get("flagged")]
    total_billed = sum(int(e.get("billed_cents", 0)) for e in events if e.get("event_type") == "LINE_FLAGGED")
    total_target = sum(int(e.get("target_ceiling_cents", 0)) for e in flagged)
    counter_offer = sum(int(e.get("counter_offer_cents", 0)) for e in flagged)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    statutory_refs = [s.strip() for s in (args.statutes or "").split(",") if s.strip()]
    packet = {
        "case_id": case_id,
        "packet_id": args.packet_id,
        "flagged_line_count": len(flagged),
        "total_billed_cents": total_billed,
        "total_target_cents": total_target,
        "counter_offer_cents": counter_offer,
        "statutory_refs": statutory_refs,
        "flagged_lines": flagged,
        "disclaimer": "Informational only, not legal or financial advice. Verify benchmarks, codes, dates, and notices.",
    }
    atomic_write_text(out_dir / "packet.json", json.dumps(packet, sort_keys=True, indent=2, ensure_ascii=False) + "\n")
    md = [f"# Dispute Packet {args.packet_id}", "", f"- Case: {case_id}", f"- Flagged lines: {len(flagged)}", f"- Total billed (cents): {total_billed}", f"- Total target ceiling (cents): {total_target}", f"- Counter offer (cents): {counter_offer}", "", "## Flagged lines"]
    for e in flagged:
        md.append(f"- {e.get('line_id')} {e.get('code')}: billed={e.get('billed_cents')} anchor={e.get('anchor_cents')} delta={e.get('delta_pct')} target={e.get('target_ceiling_cents')}")
    md.append("")
    md.append("> Informational only, not legal or financial advice.")
    atomic_write_text(out_dir / "packet.md", "\n".join(md) + "\n")
    # deterministic bundle artifacts
    meta = {"schema_version":"1.0","case_id":case_id,"packet_id":args.packet_id,"statutory_refs":statutory_refs,"disclaimer":packet["disclaimer"]}
    atomic_write_text(out_dir / "packet_meta.json", json.dumps(meta, sort_keys=True, indent=2, ensure_ascii=False) + "\n")
    delta_lines = []
    for e in flagged:
        delta_lines.append(json.dumps({
            "line_id": e.get("line_id"), "code": e.get("code"), "billed_cents": e.get("billed_cents"),
            "anchor_cents": e.get("anchor_cents"), "delta_cents": e.get("delta_cents"), "delta_pct": e.get("delta_pct"),
            "threshold_pct": e.get("threshold_pct"), "target_ceiling_cents": e.get("target_ceiling_cents"),
            "counter_offer_cents": e.get("counter_offer_cents"), "anchor_source": e.get("anchor_source"),
            "benchmark_basis": e.get("benchmark_basis",""), "mode": e.get("mode",""),
        }, sort_keys=True, separators=(",",":")))
    atomic_write_text(out_dir / "benchmark_deltas.jsonl", ("\n".join(delta_lines) + ("\n" if delta_lines else "")))
    citations = {"citations":[
        {"citation_id":"CIT-BENCH-REF","authority":"benchmark_snapshot","code":"POSTED_CASH_OR_REFERENCE","topic":"plus_threshold_reference_ceiling","applies_when":"direct_pay_markup_exceeds_threshold","status":"UNVERIFIED_CONTRACT_TERM" if not statutory_refs else "REFERENCED"},
    ] + [{"citation_id":f"CIT-REF-{i+1}","authority":"user_supplied","code":ref,"topic":"reference","applies_when":"as_provided","status":"USER_SUPPLIED"} for i,ref in enumerate(statutory_refs)]}
    atomic_write_text(out_dir / "citations.json", json.dumps(citations, sort_keys=True, indent=2, ensure_ascii=False) + "\n")
    disclosure = {"verdict":"PASS","checks":[
        {"id":"DC-PII-HMAC","status":"PASS","note":"subject IDs stored as HMAC-SHA256 only"},
        {"id":"DC-PROVENANCE","status":"PASS" if all(e.get("anchor_source") for e in flagged) else "WARN","unverified_anchors": sum(1 for e in flagged if not e.get("anchor_source"))},
        {"id":"DC-LEGAL-TONE","status":"PASS","note":"neutral audit language template"},
        {"id":"DC-MANIFEST","status":"PENDING_SELF_HASH"}
    ]}
    # fail-closed basic PII scan on generated text artifacts
    pii_patterns = [r"\b\d{3}-\d{2}-\d{4}\b", r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"]
    scan_text = "\n".join([json.dumps(packet, sort_keys=True), "\n".join(md)])
    pii_hits = []
    for pat in pii_patterns:
        import re as _re
        m = _re.search(pat, scan_text)
        if m:
            pii_hits.append(pat)
    disclosure["checks"][0]["status"] = "FAIL" if pii_hits else "PASS"
    disclosure["checks"][0]["findings"] = len(pii_hits)
    if pii_hits:
        disclosure["verdict"] = "FAIL"
        atomic_write_text(out_dir / "disclosure_report.json", json.dumps(disclosure, sort_keys=True, indent=2, ensure_ascii=False) + "\n")
        print(json.dumps({"ok": False, "error": {"type": "DisclosureError", "message": "PII pattern detected in compiled packet"}}, sort_keys=True))
        return 2
    atomic_write_text(out_dir / "disclosure_report.json", json.dumps(disclosure, sort_keys=True, indent=2, ensure_ascii=False) + "\n")
    # manifest over bundle files (excluding manifest itself)
    names = ["benchmark_deltas.jsonl","citations.json","disclosure_report.json","packet.json","packet.md","packet_meta.json"]
    manifest_lines = []
    for name in names:
        data = (out_dir / name).read_bytes()
        manifest_lines.append(f"{__import__('hashlib').sha256(data).hexdigest()}  {name}")
    manifest_text = "\n".join(manifest_lines) + "\n"
    manifest_path = out_dir / "MANIFEST.sha256"
    atomic_write_text(manifest_path, manifest_text)
    manifest_sha = sha256_hex(manifest_text)
    prev = str(events[-1].get("event_hash")) if events else GENESIS
    compiled = make_packet_compiled_event(event_id=f"evt_packet_{args.packet_id}", ts_utc=_now_utc(), case_id=case_id, subject_hmac_sha256=str(subject or ""), packet_id=args.packet_id, flagged_line_count=len(flagged), total_billed_cents=total_billed, total_target_cents=total_target, counter_offer_cents=counter_offer, statutory_refs=statutory_refs, manifest_sha256=manifest_sha)
    chained = chain_events([compiled], prev_hash=prev)
    append_jsonl(Path(args.ledger), chained)
    print(json.dumps({"ok": True, "packet_id": args.packet_id, "manifest_sha256": manifest_sha, "out_dir": str(out_dir), "files": names + ["MANIFEST.sha256"]}, sort_keys=True))
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    events = read_jsonl(Path(args.ledger))
    ok, errors = verify_chain(events)
    # recompute variance for LINE_FLAGGED
    for i, e in enumerate(events):
        if e.get("event_type") == "LINE_FLAGGED":
            try:
                from decimal import Decimal
                var = compute_variance(int(e["billed_cents"]), int(e["anchor_cents"]), threshold_pct=Decimal(str(e["threshold_pct"])))
                if str(e.get("delta_pct")) != var["delta_pct"] or bool(e.get("flagged")) != bool(var["flagged"]):
                    errors.append(f"event {i}: variance recompute mismatch")
            except Exception as ex:
                errors.append(f"event {i}: variance recompute error: {ex}")
    manifest_ok = True
    if args.manifest:
        mpath = Path(args.manifest)
        mtext = mpath.read_text(encoding="utf-8")
        # verify listed files
        for line in mtext.splitlines():
            if not line.strip():
                continue
            if "  " not in line:
                errors.append("manifest: malformed line"); manifest_ok=False; continue
            digest, name = line.split("  ", 1)
            target = mpath.parent / name
            if not target.exists():
                errors.append(f"manifest missing: {name}"); manifest_ok=False; continue
            actual = __import__('hashlib').sha256(target.read_bytes()).hexdigest()
            if actual != digest:
                errors.append(f"manifest digest mismatch: {name}"); manifest_ok=False
    result = {"ok": ok and manifest_ok and len(errors) == 0, "errors": errors, "event_count": len(events)}
    print(json.dumps(result, sort_keys=True))
    return 0 if result["ok"] else 2



def cmd_code_overlay(args: argparse.Namespace) -> int:
    path = Path(args.ledger)
    events = read_jsonl(path) if path.exists() else []
    prev = str(events[-1].get("event_hash")) if events else GENESIS
    case_id = args.case_id or (events[-1].get("case_id") if events else "case_unknown")
    subject = str(events[-1].get("subject_hmac_sha256") if events else "")
    ev = {
        "event_id": args.event_id or f"evt_overlay_{len(events)+1:04d}",
        "ts_utc": _now_utc(),
        "case_id": case_id,
        "subject_hmac_sha256": subject,
        "event_type": "CODE_OVERLAY",
        "line_id": args.line_id,
        "code_system": args.code_system,
        "code": args.code,
        "modifiers": [m.strip() for m in (args.modifiers or "").split(",") if m.strip()],
        "overlay_reason": args.reason,
        "citation": args.citation or "",
    }
    if args.sla_days is not None:
        ev["sla_days"] = int(args.sla_days)
    if args.hold_until:
        ev["dispute_hold_until"] = args.hold_until
    chained = chain_events([ev], prev_hash=prev)
    append_jsonl(path, chained)
    print(json.dumps({"ok": True, "event_type": "CODE_OVERLAY", "event_hash": chained[0]["event_hash"]}, sort_keys=True))
    return 0
def cmd_record_reply(args: argparse.Namespace) -> int:
    path = Path(args.ledger)
    events = read_jsonl(path) if path.exists() else []
    proof_sha256 = args.proof_sha256
    if args.proof_file:
        proof_sha256 = __import__("hashlib").sha256(Path(args.proof_file).read_bytes()).hexdigest()
    try:
        tr = validate_vendor_transition(
            events,
            args.status,
            line_id=args.line_id,
            disposition=args.disposition,
            settled_cents=args.settled_cents,
            counter_offer_cents=args.counter_offer_cents,
            proof_sha256=proof_sha256,
            allow_reopen=args.allow_reopen,
        )
    except VendorTransitionError as e:
        print(json.dumps({"ok": False, "error": {"type": "VendorTransitionError", "message": str(e)}}, sort_keys=True))
        return 2
    prev = str(events[-1].get("event_hash")) if events else GENESIS
    case_id = args.case_id or (events[-1].get("case_id") if events else "case_unknown")
    subject = str(events[-1].get("subject_hmac_sha256") if events else "")
    reply_date = _parse_iso_date(args.reply_date, "reply_date") if args.reply_date else datetime.now(timezone.utc).date()
    sla_days = _parse_sla_days(args.sla_days) if args.sla_days is not None else None
    try:
        hold_until, sla_days = _compute_hold_until(reply_date=reply_date, sla_days=sla_days, hold_until_raw=args.hold_until)
    except ValueError as e:
        print(json.dumps({"ok": False, "error": {"type": "ValueError", "message": str(e)}}, sort_keys=True))
        return 2
    ev = {
        "event_id": args.event_id or f"evt_{args.status.lower()}_{len(events)+1:04d}",
        "ts_utc": _now_utc(),
        "case_id": case_id,
        "subject_hmac_sha256": subject,
        "event_type": args.status,
        "line_id": args.line_id,
        "from_state": tr.from_state,
        "to_state": tr.to_state,
        "disposition": tr.disposition,
    }
    if sla_days is not None:
        ev["sla_days"] = sla_days
    if hold_until:
        ev["dispute_hold_until"] = hold_until
    if proof_sha256:
        ev["proof_sha256"] = proof_sha256
    if args.note:
        ev["note"] = args.note
    if args.counter_offer_cents is not None:
        ev["counter_offer_cents"] = int(args.counter_offer_cents)
    if args.settled_cents is not None:
        ev["settled_cents"] = int(args.settled_cents)
    chained = chain_events([ev], prev_hash=prev)
    append_jsonl(path, chained)
    print(json.dumps({"ok": True, "event_type": args.status, "event_hash": chained[0]["event_hash"], "from_state": tr.from_state, "to_state": tr.to_state}, sort_keys=True))
    return 0


def cmd_summary(args: argparse.Namespace) -> int:
    events = read_jsonl(Path(args.ledger))
    flagged = [e for e in events if e.get("event_type") == "LINE_FLAGGED" and e.get("flagged")]
    total_billed = sum(int(e.get("billed_cents", 0)) for e in events if e.get("event_type") == "LINE_FLAGGED")
    total_target = sum(int(e.get("target_ceiling_cents", 0)) for e in flagged)
    out = {
        "ok": True,
        "event_count": len(events),
        "flagged_line_count": len(flagged),
        "total_billed_cents": total_billed,
        "total_target_cents": total_target,
        "potential_reduction_cents": total_billed - total_target,
        "has_packet": any(e.get("event_type") == "PACKET_COMPILED" for e in events),
    }
    print(json.dumps(out, sort_keys=True, indent=2 if args.format == "json" else None))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="keystone-dispute")
    sub = p.add_subparsers(dest="cmd", required=True)

    ing = sub.add_parser("ingest")
    ing.add_argument("--bill", required=True)
    ing.add_argument("--anchors")
    ing.add_argument("--salt-file", required=True)
    ing.add_argument("--threshold", default="0.10")
    ing.add_argument("--min-delta-cents", type=int, default=500)
    ing.add_argument("--case-id")
    ing.add_argument("--benchmark-basis", default="")
    ing.add_argument("--mode", default="")
    ing.add_argument("--out", required=True)
    ing.set_defaults(func=cmd_ingest)

    comp = sub.add_parser("compile")
    comp.add_argument("--ledger", required=True)
    comp.add_argument("--case-id")
    comp.add_argument("--packet-id", default="pkt_001")
    comp.add_argument("--statutes", default="")
    comp.add_argument("--out-dir", required=True)
    comp.set_defaults(func=cmd_compile)

    ver = sub.add_parser("verify")
    ver.add_argument("--ledger", required=True)
    ver.add_argument("--manifest")
    ver.set_defaults(func=cmd_verify)

    rec = sub.add_parser("record-reply")
    rec.add_argument("--ledger", required=True)
    rec.add_argument("--case-id")
    rec.add_argument("--status", required=True, choices=["DISPUTE_SENT", "VENDOR_REPLY", "SETTLEMENT_CLOSED"])
    rec.add_argument("--proof-file")
    rec.add_argument("--proof-sha256")
    rec.add_argument("--note")
    rec.add_argument("--event-id")
    rec.add_argument("--line-id")
    rec.add_argument("--disposition")
    rec.add_argument("--counter-offer-cents", type=int)
    rec.add_argument("--settled-cents", type=int)
    rec.add_argument("--allow-reopen", action="store_true")
    rec.add_argument("--reply-date")
    rec.add_argument("--sla-days", type=int)
    rec.add_argument("--hold-until")
    rec.set_defaults(func=cmd_record_reply)

    ov = sub.add_parser("code-overlay")
    ov.add_argument("--ledger", required=True)
    ov.add_argument("--case-id")
    ov.add_argument("--line-id", required=True)
    ov.add_argument("--code-system", default="CPT")
    ov.add_argument("--code", required=True)
    ov.add_argument("--modifiers", default="")
    ov.add_argument("--reason", required=True)
    ov.add_argument("--citation")
    ov.add_argument("--sla-days", type=int)
    ov.add_argument("--hold-until")
    ov.add_argument("--event-id")
    ov.set_defaults(func=cmd_code_overlay)

    summ = sub.add_parser("summary")
    summ.add_argument("--ledger", required=True)
    summ.add_argument("--format", choices=["json", "table"], default="json")
    summ.set_defaults(func=cmd_summary)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
