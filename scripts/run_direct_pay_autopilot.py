#!/usr/bin/env python3
"""Atomic/locked wrapper around scripts/direct_pay_autopilot.py (stdlib-only)."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
REAL = REPO / "scripts" / "direct_pay_autopilot.py"


def _die(msg: str) -> "None":
    print(f"ERROR: {msg}", file=sys.stderr)
    raise SystemExit(2)


def _require_regular_file(p: Path, label: str) -> Path:
    if p.is_symlink() or not p.is_file():
        _die(f"{label} must be a regular file (no symlink): {p}")
    return p


def _require_safe_dir_target(p: Path, label: str) -> Path:
    if p.exists() and p.is_symlink():
        _die(f"{label} must not be a symlink: {p}")
    if p.exists() and not p.is_dir():
        _die(f"{label} must be a directory: {p}")
    return p


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _collect_files(root: Path) -> list[Path]:
    out = []
    for p in sorted(root.rglob("*")):
        if p.is_dir():
            continue
        if p.is_symlink() or not p.is_file():
            _die(f"refusing non-regular/symlink staged file: {p}")
        rel = p.relative_to(root).as_posix()
        if rel == "MANIFEST.sha256" or rel.startswith(".tmp.") or "/.tmp." in rel:
            continue
        out.append(p)
    out.sort(key=lambda x: x.relative_to(root).as_posix().encode("utf-8"))
    return out


def _write_manifest(stage: Path) -> Path:
    files = _collect_files(stage)
    if not files:
        _die("no output files produced")
    lines = []
    for p in files:
        rel = p.relative_to(stage).as_posix()
        lines.append(f"{_sha256(p)}  {rel}")
    manifest = stage / "MANIFEST.sha256"
    manifest.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.chmod(manifest, 0o600)
    return manifest


def _verify_manifest(stage: Path) -> None:
    manifest = stage / "MANIFEST.sha256"
    _require_regular_file(manifest, "MANIFEST.sha256")
    lines = [ln for ln in manifest.read_text(encoding="utf-8").splitlines() if ln.strip()]
    seen = []
    for ln in lines:
        parts = ln.split("  ", 1)
        if len(parts) != 2:
            _die(f"malformed manifest line: {ln!r}")
        digest, rel = parts
        target = stage / rel
        _require_regular_file(target, f"manifest target {rel}")
        actual = _sha256(target)
        if actual != digest:
            _die(f"sha256 mismatch for {rel}")
        seen.append(rel)
    if seen != sorted(seen, key=lambda s: s.encode("utf-8")):
        _die("MANIFEST.sha256 is not LC_ALL=C byte-sorted")
    actual = [p.relative_to(stage).as_posix() for p in _collect_files(stage)]
    if seen != actual:
        _die("manifest file set does not match staged outputs")


def _promote(stage: Path, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(out_dir, 0o700)
    # copy/replace all staged files (including MANIFEST.sha256)
    staged = [p for p in sorted(stage.rglob("*")) if p.is_file() and not p.is_symlink()]
    for src in staged:
        rel = src.relative_to(stage).as_posix()
        dst = out_dir / rel
        if dst.exists() and dst.is_symlink():
            _die(f"refusing to overwrite symlink destination: {dst}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".tmp_promote_", dir=str(dst.parent))
        os.close(fd)
        try:
            shutil.copyfile(src, tmp)
            os.chmod(tmp, 0o600)
            os.replace(tmp, dst)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
    # remove stale regular files not in staged set
    staged_rels = {p.relative_to(stage).as_posix() for p in staged}
    for p in sorted(out_dir.rglob("*")):
        if p.is_dir():
            continue
        rel = p.relative_to(out_dir).as_posix()
        if rel in staged_rels:
            continue
        if p.is_symlink() or not p.is_file():
            _die(f"refusing to remove non-regular stale file: {p}")
        p.unlink()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Atomic/locked wrapper for direct_pay_autopilot.py")
    ap.add_argument("--bill-json", required=True)
    ap.add_argument("--mrf-json")
    ap.add_argument("--mrf-format", default="auto", choices=["auto", "json", "csv"])
    ap.add_argument("--gfe-json")
    ap.add_argument("--benchmark-json")
    ap.add_argument("--crosswalk-json")
    ap.add_argument("--case-id", default="CASE-LOCAL")
    ap.add_argument("--account-ref", default="")
    ap.add_argument("--provider", default="")
    ap.add_argument("--billed-cents", type=int, default=None)
    ap.add_argument("--as-of", default=None)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--lock-file", default=None)
    ap.add_argument("--summary-format", choices=["json","text"], default="json", help="Stdout summary format forwarded to autopilot")
    args = ap.parse_args(argv)

    os.umask(0o077)
    _require_regular_file(REAL, "direct_pay_autopilot.py")
    _require_regular_file(Path(args.bill_json), "bill-json")
    if args.mrf_json:
        _require_regular_file(Path(args.mrf_json), "mrf-json")
    if args.gfe_json:
        _require_regular_file(Path(args.gfe_json), "gfe-json")
    if args.benchmark_json:
        _require_regular_file(Path(args.benchmark_json), "benchmark-json")
    if args.crosswalk_json:
        _require_regular_file(Path(args.crosswalk_json), "crosswalk-json")
    out_dir = _require_safe_dir_target(Path(args.out_dir), "out-dir")

    lock_base = Path(os.environ.get("TMPDIR") or "/data/user/0/ai.antigem/files/usr/tmp/opencode")
    lock_base.mkdir(parents=True, exist_ok=True)
    lock_file = Path(args.lock_file) if args.lock_file else (lock_base / "keystone_direct_pay_autopilot.lock")
    if lock_file.exists() and lock_file.is_symlink():
        _die(f"lock file must not be a symlink: {lock_file}")

    with open(lock_file, "a", encoding="utf-8") as lock_fh:
        try:
            import fcntl
            fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
        except Exception:
            pass

        with tempfile.TemporaryDirectory(prefix="kh_dp_stage_", dir=str(lock_base)) as td:
            stage = Path(td) / "out"
            stage.mkdir(parents=True, exist_ok=True)
            cmd = [sys.executable, str(REAL),
                   "--bill-json", args.bill_json,
                   "--case-id", args.case_id,
                   "--account-ref", args.account_ref,
                   "--provider", args.provider,
                   "--mrf-format", args.mrf_format,
                   "--out-dir", str(stage)]
            if args.mrf_json:
                cmd += ["--mrf-json", args.mrf_json]
            if args.gfe_json:
                cmd += ["--gfe-json", args.gfe_json]
            if args.benchmark_json:
                cmd += ["--benchmark-json", args.benchmark_json]
            if args.crosswalk_json:
                cmd += ["--crosswalk-json", args.crosswalk_json]
            if args.billed_cents is not None:
                cmd += ["--billed-cents", str(args.billed_cents)]
            if args.as_of:
                cmd += ["--as-of", args.as_of]
            if args.summary_format:
                cmd += ["--summary-format", args.summary_format]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode != 0:
                sys.stderr.write(proc.stderr)
                sys.stdout.write(proc.stdout)
                return proc.returncode
            _write_manifest(stage)
            _verify_manifest(stage)
            _promote(stage, out_dir)

    if args.summary_format == "text":
        print(f"ok: true\nout_dir: {out_dir}\nmanifest: {out_dir / 'MANIFEST.sha256'}")
    else:
        print(json.dumps({"ok": True, "out_dir": str(out_dir), "manifest": str(out_dir / "MANIFEST.sha256")}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
