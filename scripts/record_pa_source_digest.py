#!/usr/bin/env python3
"""Opt-in recorder for offline source content digests (stdlib-only, NO network).

Purpose:
  Record SHA-256 of a locally saved source artifact into source_digests.json url_digests.
  This does NOT fetch URLs; provide an already-downloaded file.
Use case:
  python3 scripts/record_pa_source_digest.py --url https://www.pa.gov/... --file /path/to/saved.pdf --retrieved-at 2026-12-26 --note "PA DHS bulletin"
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "briefings/pa-health-public/source_digests.json"


def _read_regular(path: Path) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise RuntimeError(f"not a regular file: {path}")
    return path.read_bytes()


def sha256_hex(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    ap.add_argument("--url", required=True)
    ap.add_argument("--file", required=True, help="Local/offline saved source file (no network fetch)")
    ap.add_argument("--retrieved-at", required=True, help="YYYY-MM-DD")
    ap.add_argument("--note", default="")
    ap.add_argument("--capture-type", default="proof_of_flow", choices=["proof_of_flow","authoritative_offline_capture"])
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    if not args.url.startswith("https://"):
        print(json.dumps({"ok": False, "error": "url must start with https://"})); return 2
    if len(args.retrieved_at) != 10:
        print(json.dumps({"ok": False, "error": "retrieved-at must be YYYY-MM-DD"})); return 2

    manifest = Path(args.manifest)
    src = Path(args.file)
    b = _read_regular(src)
    digest = sha256_hex(b)
    obj = json.loads(_read_regular(manifest).decode("utf-8"))
    if obj.get("kind") != "pa_source_digests":
        print(json.dumps({"ok": False, "error": "manifest kind mismatch"})); return 2
    entries = obj.get("url_digests")
    if not isinstance(entries, list):
        entries = []; obj["url_digests"] = entries
    rec = {"url": args.url, "content_sha256": digest, "bytes": len(b), "retrieved_at": args.retrieved_at, "capture_type": args.capture_type, "note": args.note, "source_file_basename": src.name}
    replaced = False
    for i, e in enumerate(entries):
        if isinstance(e, dict) and e.get("url") == args.url:
            entries[i] = rec; replaced = True; break
    if not replaced:
        entries.append(rec)
    # stable sort by url
    obj["url_digests"] = sorted(entries, key=lambda x: (x.get("url",""), x.get("retrieved_at","")))
    if not args.dry_run:
        tmp = manifest.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, manifest)
    print(json.dumps({"ok": True, "manifest": str(manifest), "url": args.url, "content_sha256": digest, "bytes": len(b), "replaced": replaced, "dry_run": args.dry_run}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
