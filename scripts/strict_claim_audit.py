#!/usr/bin/env python3
"""Strict claim audit boundary (spec): bounded read -> sanitize -> validate -> safe_audit_claim -> hash-chain ledger -> report.

Preserves existing audit outputs by writing additive envelope JSON only when requested.
On INVALID_INPUT: quarantines (sha256/byte_len/reason_code/received_at) and exits non-zero without mutating ledger.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wildcards.claim_audit import safe_audit_claim  # noqa: E402
from wildcards.hash_chain import append_chained_jsonl  # noqa: E402
from wildcards.intake_bounds import quarantine_record, read_bounded, sanitize_payload, validate_claim_schema  # noqa: E402
from wildcards.provenance_gate import verified_mode_violations  # noqa: E402
from wildcards.packet_compiler import compile_packet  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Strict claim audit (additive envelope, fail-closed).")
    p.add_argument("claim_json", help="Claim JSON file")
    p.add_argument("--ledger", help="Optional hash-chained JSONL ledger path to append envelope to")
    p.add_argument("--quarantine", help="Quarantine JSONL path (required for invalid-input recording)")
    p.add_argument("--envelope-out", help="Write additive audit_envelope JSON to this path")
    p.add_argument("--max-bytes", type=int, default=256 * 1024)
    p.add_argument("--verified-mode", action="store_true", help="Fail closed if unverified provenance/placeholders are present")
    p.add_argument("--provenance-policy", help="JSON policy file (allowed provenance prefixes/required fields)")
    p.add_argument("--packet-out", help="Optional output directory for deterministic packet (JSON/MD/MANIFEST)")
    args = p.parse_args(argv)

    raw = b""
    try:
        raw = read_bounded(Path(args.claim_json), max_bytes=args.max_bytes)
        claim = json.loads(raw.decode("utf-8"))
        ok, reason = validate_claim_schema(claim)
        if not ok:
            raise ValueError(reason)
        claim = sanitize_payload(claim)
        report = safe_audit_claim(claim)
    except Exception as exc:
        qpath = Path(args.quarantine) if args.quarantine else Path(args.claim_json).with_suffix(".quarantine.jsonl")
        quarantine_record(qpath, reason_code="INVALID_INPUT", raw_bytes=raw or Path(args.claim_json).read_bytes()[:0])
        envelope = {
            "schema_version": "1.0",
            "ok": False,
            "flags": ["INVALID_INPUT"],
            "error": f"{type(exc).__name__}: {exc}",
            "input_sha256": __import__("hashlib").sha256(raw).hexdigest(),
        }
        print(json.dumps(envelope, sort_keys=True, ensure_ascii=False))
        return 1

    if report.get("flags") == ["INVALID_INPUT"]:
        qpath = Path(args.quarantine) if args.quarantine else Path(args.claim_json).with_suffix(".quarantine.jsonl")
        quarantine_record(qpath, reason_code="INVALID_INPUT", raw_bytes=raw)
        print(json.dumps({"audit_envelope": report}, sort_keys=True, ensure_ascii=False))
        return 1

    # Verified-mode provenance gate (fail closed).
    if args.verified_mode:
        policy = None
        if args.provenance_policy:
            from wildcards.provenance_gate import load_provenance_policy
            policy = load_provenance_policy(Path(args.provenance_policy))
        prov_violations = verified_mode_violations(report, policy=policy)
        if prov_violations:
            envelope = {"schema_version":"1.0","ok":False,"flags":["UNVERIFIED_PROVENANCE"],"error":"verified mode refuses UNVERIFIED provenance/placeholders","provenance_violations":prov_violations,"audit_envelope":report}
            print(json.dumps(envelope, sort_keys=True, ensure_ascii=False))
            return 3

    envelope = {"audit_envelope": report}  # additive key; preserves existing top-level report usage elsewhere
    if args.ledger:
        append_chained_jsonl(Path(args.ledger), [envelope])
    if args.packet_out:
        findings = []
        for flag in (report.get("flags") or []):
            findings.append({"severity":"info","rule_code":flag,"title":flag,"citation":"","message":"Review required"})
        compile_packet(Path(args.packet_out), case_id=str(report.get("claim_id") or "UNKNOWN"), summary={"ok": report.get("ok"), "flags": len(report.get("flags") or [])}, findings=findings, exhibits=[], citations=[], generated_at=None)
        envelope["packet_out"] = args.packet_out
    if args.envelope_out:
        out = Path(args.envelope_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(envelope, sort_keys=True, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(envelope, sort_keys=True, ensure_ascii=False))
    return 0 if report.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
