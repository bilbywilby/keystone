#!/usr/bin/env python3
"""Build a checksummed reviewer packet directory (stdlib-only, no network).

Copies selected files into an output directory and writes MANIFEST.sha256.
Refuses symlinks and in-tree/overlapping output.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import tempfile
from pathlib import Path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp_", dir=str(path.parent))
    tmp_path = Path(tmp)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp_path, 0o644)
        os.replace(tmp_path, path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def safe_copy(src: Path, dst: Path) -> None:
    if src.is_symlink() or not src.is_file():
        raise RuntimeError(f"refusing non-regular/symlink source: {src}")
    if dst.exists() or dst.is_symlink():
        raise RuntimeError(f"refusing to overwrite destination: {dst}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp_", dir=str(dst.parent))
    tmp_path = Path(tmp)
    try:
        with os.fdopen(fd, "wb") as out, src.open("rb") as inp:
            shutil.copyfileobj(inp, out)
            out.flush()
            os.fsync(out.fileno())
        os.chmod(tmp_path, 0o644)
        os.replace(tmp_path, dst)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--file", action="append", default=[], help="Source file to include (repeatable)")
    ap.add_argument("--label", action="append", default=[], help="Optional dest name for corresponding --file (repeatable)")
    args = ap.parse_args(argv)

    out = Path(args.out_dir)
    if out.exists() and not out.is_dir():
        raise SystemExit(f"out-dir exists and is not a directory: {out}")
    out.mkdir(parents=True, exist_ok=True)
    out_abs = out.resolve()

    if len(args.label) not in (0, len(args.file)):
        raise SystemExit("--label count must match --file count")

    manifest_lines = []
    for i, src_raw in enumerate(args.file):
        src = Path(src_raw)
        if src.is_symlink() or not src.is_file():
            raise SystemExit(f"refusing non-regular/symlink source: {src}")
        name = args.label[i] if args.label else src.name
        if "/" in name or "\\" in name or name in ("", ".", ".."):
            raise SystemExit(f"unsafe destination name: {name}")
        dst = out / name
        dst_abs = dst.resolve()
        if out_abs not in dst_abs.parents and dst_abs != out_abs:
            raise SystemExit(f"destination escapes out-dir: {dst}")
        safe_copy(src, dst)
        manifest_lines.append(f"{sha256_file(dst)}  {name}")

    manifest_lines.sort()
    atomic_write_text(out / "MANIFEST.sha256", "\n".join(manifest_lines) + ("\n" if manifest_lines else ""))
    print(f"packet={out}")
    print(f"files={len(manifest_lines)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
