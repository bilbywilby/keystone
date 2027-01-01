#!/usr/bin/env python3
"""Thin stdlib CLI wiring for Keystone wildcard/baseline modules.

Exit codes: 0 ok, 1 check failed / bad input, 2 incomplete, 3 tool error.
JSON is emitted on stdout for machine use.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _json_default(obj: object):
    if isinstance(obj, Decimal):
        return str(obj)
    if isinstance(obj, Path):
        return str(obj)
    if isinstance(obj, set):
        return sorted(obj)
    raise TypeError(f"not JSON serializable: {type(obj).__name__}")


def _emit(obj: object) -> None:
    print(json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True, default=_json_default))


def cmd_statute(args: argparse.Namespace) -> int:
    from wildcards.statute_graph import explain_denial

    out = explain_denial(args.carc, args.rarc)
    _emit({"ok": True, "action": "statute_explain", "result": out})
    return 0


def cmd_pii_redact(args: argparse.Namespace) -> int:
    from wildcards.pii_redaction_studio import build_redaction_report

    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("input JSON must be an object")
    salt = os.environ.get(args.salt_env, "")
    if not salt:
        raise ValueError(f"missing salt env var: {args.salt_env}")
    out = build_redaction_report(payload, salt.encode("utf-8"))
    _emit({"ok": True, "action": "pii_redact_report", "result": out})
    return 0


def cmd_price_band(args: argparse.Namespace) -> int:
    from wildcards.pricing_explain import cross_batch_drift, provenance_label, variance_band

    values = [Decimal(v.strip()) for v in args.values.split(",") if v.strip()]
    band = variance_band(values)
    out = {
        "ok": True,
        "action": "price_band",
        "result": {
            "band": band,
            "provenance": provenance_label(args.has_locality, args.has_contract_term, args.has_source_ref),
        },
    }
    if args.compare_values:
        other = [Decimal(v.strip()) for v in args.compare_values.split(",") if v.strip()]
        out["result"]["drift"] = cross_batch_drift([ [float(x) for x in values], [float(x) for x in other] ])
    _emit(out)
    return 0


def cmd_outbox_status(args: argparse.Namespace) -> int:
    from wildcards.durable_outbox import DurableJsonlOutbox

    box = DurableJsonlOutbox(Path(args.outbox_dir))
    keys = list(box.pending_keys())
    _emit({"ok": True, "action": "outbox_status", "result": {"pending_count": len(keys), "pending_keys": keys}})
    return 0


def cmd_bundle_verify(args: argparse.Namespace) -> int:
    from wildcards.bundle_attest import verify_bundle_signature

    manifest = Path(args.manifest).read_text(encoding="utf-8")
    signature = Path(args.signature).read_text(encoding="utf-8").strip()
    pub = bytes.fromhex(Path(args.public_key_hex_file).read_text(encoding="utf-8").strip())
    ok = verify_bundle_signature(manifest, signature, pub)
    _emit({"ok": ok, "action": "bundle_verify", "result": {"verified": ok, "manifest": args.manifest}})
    return 0 if ok else 1


def cmd_verify_manifest(args: argparse.Namespace) -> int:
    import kh_verify as kv

    root = kv.text(["git", "rev-parse", "--show-toplevel"], ".")
    ref = kv.text(["git", "rev-parse", "--verify", args.ref + "^{commit}"], root)
    res = kv.check_manifest(root, ref, args.manifest)
    _emit({"ok": res.get("status") == "PASS", "action": "verify_manifest", "ref": ref, "result": res})
    return 0 if res.get("status") == "PASS" else 1


def _git_staged_paths(root: str) -> list[str]:
    import subprocess
    p = subprocess.run(["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"], cwd=root, capture_output=True, text=True)
    if p.returncode != 0:
        raise ValueError((p.stderr or "git diff --cached failed").strip())
    return [l.strip() for l in p.stdout.splitlines() if l.strip()]


def _scan_for_unredacted_pii(paths: list[Path]) -> list[dict[str, object]]:
    from wildcards.pii_guard import PII_PATTERNS
    findings: list[dict[str, object]] = []
    for path in paths:
        if not path.exists() or path.is_dir():
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for label, pat in PII_PATTERNS.items():
            m = pat.search(text)
            if m:
                findings.append({"path": str(path), "pattern": label, "sample": "[REDACTED]"})
                break
    return findings


def cmd_golden_replay(args: argparse.Namespace) -> int:
    from wildcards.wc10_replay_harness import run_golden_replay

    salt = (args.salt or "0123456789abcdef").encode("utf-8")
    result = run_golden_replay(salt=salt)
    ok = all(result.values())
    _emit({"ok": ok, "action": "golden_replay", "result": result})
    return 0 if ok else 1


def cmd_promote_check(args: argparse.Namespace) -> int:
    from wildcards.release_bundle_gate import verify_manifest_entries

    root = Path(args.root).resolve()
    manifest = Path(args.manifest)
    if not manifest.is_absolute():
        manifest = (root / manifest).resolve()
    if not manifest.exists():
        raise ValueError(f"manifest not found: {manifest}")

    manifest_res = verify_manifest_entries(root, manifest)

    attestation: dict[str, object] = {"checked": False, "verified": None}
    if bool(args.signature) != bool(args.public_key_hex_file):
        raise ValueError("provide both --signature and --public-key-hex-file, or neither")
    if args.signature and args.public_key_hex_file:
        from wildcards.bundle_attest import verify_bundle_signature
        sig = Path(args.signature).read_text(encoding="utf-8").strip()
        pub = bytes.fromhex(Path(args.public_key_hex_file).read_text(encoding="utf-8").strip())
        ok = verify_bundle_signature(manifest.read_text(encoding="utf-8"), sig, pub)
        attestation = {"checked": True, "verified": ok}

    scan_paths: list[Path] = [Path(p) for p in (args.scan_path or [])]
    if args.scan_staged:
        for rel in _git_staged_paths(str(root)):
            scan_paths.append(root / rel)
    # dedupe while preserving order
    seen: set[str] = set()
    uniq: list[Path] = []
    for p in scan_paths:
        rp = str(p)
        if rp not in seen:
            seen.add(rp)
            uniq.append(p)
    pii_findings = _scan_for_unredacted_pii(uniq) if uniq else []

    ok = bool(manifest_res.get("ok")) and (attestation["verified"] is not False) and len(pii_findings) == 0
    out = {
        "ok": ok,
        "action": "promote_check",
        "result": {
            "manifest": manifest_res,
            "attestation": attestation,
            "pii_scan": {"checked": len(uniq), "findings": pii_findings},
        },
    }
    _emit(out)
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("statute", help="Explain CARC/RARC denial mapping")
    p.add_argument("--carc")
    p.add_argument("--rarc")
    p.set_defaults(func=cmd_statute)

    p = sub.add_parser("pii-redact", help="Build redaction report for a JSON object (salt from env)")
    p.add_argument("--input", required=True)
    p.add_argument("--salt-env", default="KH_PII_SALT")
    p.set_defaults(func=cmd_pii_redact)

    p = sub.add_parser("price-band", help="Compute variance band / optional drift")
    p.add_argument("--values", required=True, help="Comma-separated decimal values")
    p.add_argument("--compare-values", help="Optional comma-separated second batch")
    p.add_argument("--has-locality", action="store_true")
    p.add_argument("--has-contract-term", action="store_true")
    p.add_argument("--has-source-ref", action="store_true")
    p.set_defaults(func=cmd_price_band)

    p = sub.add_parser("outbox-status", help="Show durable outbox pending keys")
    p.add_argument("--outbox-dir", required=True)
    p.set_defaults(func=cmd_outbox_status)

    p = sub.add_parser("bundle-verify", help="Verify Ed25519 bundle signature")
    p.add_argument("--manifest", required=True)
    p.add_argument("--signature", required=True)
    p.add_argument("--public-key-hex-file", required=True)
    p.set_defaults(func=cmd_bundle_verify)

    p = sub.add_parser("verify-manifest", help="Check committed MANIFEST.sha256")
    p.add_argument("--ref", default="HEAD")
    p.add_argument("--manifest", default="MANIFEST.sha256")
    p.set_defaults(func=cmd_verify_manifest)

    p = sub.add_parser("promote-check", help="Fail-closed promotion gate (manifest + optional attestation + PII scan)")
    p.add_argument("--root", default=".")
    p.add_argument("--manifest", default="MANIFEST.sha256")
    p.add_argument("--signature", help="Path to signature hex file (requires --public-key-hex-file)")
    p.add_argument("--public-key-hex-file", help="Path to Ed25519 public key hex file")
    p.add_argument("--scan-path", action="append", default=[], help="File/dir path to scan for unredacted PII patterns (repeatable)")
    p.add_argument("--scan-staged", action="store_true", help="Also scan git staged files for unredacted PII patterns")
    p.set_defaults(func=cmd_promote_check)

    p = sub.add_parser("golden-replay", help="Run WC01-WC10 golden replay harness")
    p.add_argument("--salt", default="0123456789abcdef")
    p.set_defaults(func=cmd_golden_replay)

    args = ap.parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, KeyError, FileNotFoundError, json.JSONDecodeError) as e:
        _emit({"ok": False, "error": str(e)})
        return 1
    except Exception as e:
        _emit({"ok": False, "error": f"tool_error:{type(e).__name__}:{e}"})
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
