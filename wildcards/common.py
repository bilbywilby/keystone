from __future__ import annotations

import hashlib
import json
import os
import tempfile
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any


def to_cents(value: int | str | Decimal) -> int:
    q = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return int(q * 100)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_json(payload: Any) -> bytes:
    return (json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _refuse_symlink(path: Path) -> None:
    if path.is_symlink():
        raise ValueError(f"refusing symlink path: {path}")


def atomic_write_bytes(target: Path, data: bytes, mode: int = 0o600) -> str:
    target = Path(target)
    _refuse_symlink(target)
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if target.parent.is_symlink():
        raise ValueError(f"refusing symlink parent: {target.parent}")
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp_", dir=str(target.parent))
    tmp_path = Path(tmp_name)
    try:
        os.fchmod(fd, mode)
        view = memoryview(data)
        written = 0
        while written < len(data):
            written += os.write(fd, view[written:])
        os.fsync(fd)
        os.close(fd)
        fd = -1
        _refuse_symlink(target)
        os.replace(tmp_name, target)
        dirfd = os.open(str(target.parent), os.O_RDONLY)
        try:
            os.fsync(dirfd)
        finally:
            os.close(dirfd)
        return sha256_bytes(data)
    finally:
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                pass
        if tmp_path.exists() and not tmp_path.is_symlink():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def _read_bytes_nofollow(path: Path) -> bytes:
    path = Path(path)
    _refuse_symlink(path)
    flags = os.O_RDONLY
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(str(path), flags | nofollow)
    try:
        st = os.fstat(fd)
        if not os.stat_result(st).st_mode & 0o170000 == 0o100000:
            # allow regular files only
            import stat as _stat
            if not _stat.S_ISREG(st.st_mode):
                raise ValueError(f"refusing non-regular file: {path}")
        chunks = []
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            chunks.append(chunk)
        return b"".join(chunks)
    finally:
        os.close(fd)


def write_manifest(root: Path, relative_paths: list[str]) -> Path:
    root = Path(root)
    if root.is_symlink():
        raise ValueError(f"refusing symlink root: {root}")
    lines: list[str] = []
    for rel in sorted(set(relative_paths)):
        p = root / rel
        digest = sha256_bytes(_read_bytes_nofollow(p))
        lines.append(f"{digest}  {rel}")
    manifest_bytes = ("\n".join(lines) + ("\n" if lines else "")).encode("utf-8")
    out = root / "MANIFEST.sha256"
    atomic_write_bytes(out, manifest_bytes)
    return out
