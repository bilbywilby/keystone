#!/usr/bin/env python3
"""Verify recorded PA briefing/source digest manifest (stdlib-only, no network).

Purpose:
  Fail-closed integrity check for local briefing artifacts and recorded digest metadata.
Use case:
  python3 scripts/verify_pa_source_digests.py --manifest briefings/pa-health-public/source_digests.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _read_regular_nofollow(path: Path) -> bytes:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(str(path), flags)
    try:
        st = os.fstat(fd)
        if not os.path.samestat(st, os.lstat(str(path))):
            raise RuntimeError(f"path changed during open: {path}")
        if (st.st_mode & 0o170000) != 0o100000:
            raise RuntimeError(f"not a regular file: {path}")
        chunks = []
        while True:
            b = os.read(fd, 65536)
            if not b:
                break
            chunks.append(b)
        return b"".join(chunks)
    finally:
        os.close(fd)


def sha256_hex(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _collect_snapshot_urls(snapshot_path: Path) -> set[str]:
    if not snapshot_path.exists() or snapshot_path.is_symlink():
        return set()
    obj = json.loads(_read_regular_nofollow(snapshot_path).decode("utf-8"))
    recs = obj if isinstance(obj, list) else [obj]
    urls=set()
    for rec in recs:
        if not isinstance(rec, dict): continue
        for src in rec.get("source_urls", []) or []:
            if isinstance(src, dict) and isinstance(src.get("url"), str):
                urls.add(src["url"])
    return urls


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default="briefings/pa-health-public/source_digests.json")
    ap.add_argument("--snapshot", action="append", default=[], help="Snapshot JSON to require url_digests coverage for (repeatable)")
    ap.add_argument("--require-snapshot-coverage", action="store_true", help="Fail if snapshot source_urls are missing from url_digests")
    args = ap.parse_args(argv)
    manifest = (ROOT / args.manifest).resolve()
    findings = []
    try:
        obj = json.loads(_read_regular_nofollow(manifest).decode("utf-8"))
    except Exception as e:
        print(json.dumps({"ok": False, "error": str(e), "manifest": str(manifest)}))
        return 2
    if obj.get("schema_version") != "1.0.0":
        findings.append({"code":"BAD_SCHEMA_VERSION","message":"schema_version must be 1.0.0"})
    if obj.get("kind") != "pa_source_digests":
        findings.append({"code":"BAD_KIND","message":"kind must be pa_source_digests"})
    files = obj.get("files")
    if not isinstance(files, list) or not files:
        findings.append({"code":"BAD_FILES","message":"files must be non-empty list"})
        files = []
    seen = set()
    for i, entry in enumerate(files):
        if not isinstance(entry, dict):
            findings.append({"code":"BAD_ENTRY","message":f"files[{i}] must be object"})
            continue
        path = entry.get("path"); digest = entry.get("sha256"); size = entry.get("bytes")
        if not isinstance(path, str) or not path:
            findings.append({"code":"BAD_PATH","message":f"files[{i}] missing path"}); continue
        if path in seen:
            findings.append({"code":"DUPLICATE_PATH","message":f"duplicate path {path}"})
        seen.add(path)
        if not isinstance(digest, str) or not HEX64.match(digest):
            findings.append({"code":"BAD_SHA256","message":f"{path} invalid sha256"})
        if not isinstance(size, int) or size < 0:
            findings.append({"code":"BAD_BYTES","message":f"{path} invalid bytes"})
        p = (ROOT / path).resolve()
        if not str(p).startswith(str(ROOT.resolve())):
            findings.append({"code":"PATH_ESCAPE","message":f"{path} escapes repo root"}); continue
        try:
            b = _read_regular_nofollow(p)
        except Exception as e:
            findings.append({"code":"READ_FAILED","message":f"{path}: {e}"}); continue
        actual = sha256_hex(b)
        if isinstance(digest, str) and HEX64.match(digest) and actual != digest:
            findings.append({"code":"DIGEST_MISMATCH","message":f"{path} digest mismatch","expected":digest,"actual":actual})
        if isinstance(size, int) and size >= 0 and len(b) != size:
            findings.append({"code":"SIZE_MISMATCH","message":f"{path} size mismatch","expected":size,"actual":len(b)})

    url_digests = obj.get("url_digests", [])
    if not isinstance(url_digests, list):
        findings.append({"code":"BAD_URL_DIGESTS","message":"url_digests must be list"})
        url_digests = []
    for i, entry in enumerate(url_digests):
        if not isinstance(entry, dict):
            findings.append({"code":"BAD_URL_ENTRY","message":f"url_digests[{i}] must be object"}); continue
        url = entry.get("url"); digest = entry.get("content_sha256")
        if not isinstance(url, str) or not url.startswith("https://"):
            findings.append({"code":"BAD_URL","message":f"url_digests[{i}] url must be https://"})
        if not isinstance(digest, str) or not HEX64.match(digest):
            findings.append({"code":"BAD_URL_SHA256","message":f"url_digests[{i}] invalid content_sha256"})
        ra = entry.get("retrieved_at")
        if ra is not None and (not isinstance(ra, str) or not re.match(r"^\d{4}-\d{2}-\d{2}$", ra)):
            findings.append({"code":"BAD_RETRIEVED_AT","message":f"url_digests[{i}] invalid retrieved_at"})
        capture_type = entry.get("capture_type")
        if capture_type not in {"proof_of_flow","authoritative_offline_capture"}:
            findings.append({"code":"BAD_CAPTURE_TYPE","message":f"url_digests[{i}] capture_type must be proof_of_flow|authoritative_offline_capture"})

    # Optional cross-check: snapshot source_urls covered by url_digests entries.
    snapshot_paths = [Path(x) for x in (args.snapshot or [])]
    if not snapshot_paths:
        default_snap = ROOT / "briefings/pa-health-public/2026-12-26.snapshot.json"
        if default_snap.exists():
            snapshot_paths = [default_snap]
    covered = {e.get("url") for e in url_digests if isinstance(e, dict)}
    missing_coverage = []
    for sp in snapshot_paths:
        try:
            for url in sorted(_collect_snapshot_urls(sp)):
                if url not in covered:
                    missing_coverage.append({"snapshot": str(sp.relative_to(ROOT)) if sp.is_relative_to(ROOT) else str(sp), "url": url})
        except Exception as e:
            findings.append({"code":"SNAPSHOT_READ_FAILED","message":f"{sp}: {e}"})
    if args.require_snapshot_coverage and missing_coverage:
        for m in missing_coverage:
            findings.append({"code":"MISSING_URL_DIGEST_COVERAGE","message":f"snapshot source URL missing url_digests entry: {m['url']}", "snapshot": m["snapshot"]})

    out = {"ok": len(findings) == 0, "manifest": str(manifest.relative_to(ROOT)) if manifest.is_relative_to(ROOT) else str(manifest), "files_checked": len(files), "url_digests_checked": len(url_digests), "snapshot_coverage_missing": missing_coverage, "findings": findings}
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
