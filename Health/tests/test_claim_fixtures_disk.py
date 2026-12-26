# ==============================================================================
# Health/tests/test_claim_fixtures_disk.py
# Shared guarded fixture loader for claim fixture tests
# ==============================================================================
#
# Purpose:
#   Provides load_fixture_bytes_guarded() - a zero-dependency fixture loader
#   with base_dir containment, symlink refusal, .. traversal rejection,
#   O_NOFOLLOW, stat.S_ISREG check, and streaming SHA-256 digest.
#
# Functions:
#   load_fixture_bytes_guarded(fixture_path, base_dir=None):
#     Reads fixture bytes from disk with safety checks:
#     - base_dir containment check (ensures file is within allowed directory)
#     - Symlink refusal (raises ValueError on symlinked paths)
#     - .. traversal rejection
#     - O_NOFOLLOW flag for safe file opening
#     - stat.S_ISREG check (must be regular file, not directory/device)
#     - Streaming SHA-256 digest over 64 KiB chunks
#     - Returns (bytes, hex_digest) tuple
#
# Safety Features:
#   - Base_dir containment: file path must be relative to base_dir or absolute
#   - Symlink refusal: raises ValueError if any component is a symlink
#   - .. traversal: rejects paths escaping base_dir
#   - Regular file only: rejects non-regular files (dirs, devices, etc.)
#   - Deterministic SHA-256: hex digest of file contents
#
# Usage:
#   from tests.test_claim_fixtures_disk import load_fixture_bytes_guarded
#   raw_bytes, sha256 = load_fixture_bytes_guarded(
#       Path("Health/fixtures/claim_fixtures.json"),
#       base_dir=Path("/data/user/0/ai.antigem/files/home/Keystone Health")
#   )
#
# ==============================================================================

"""Shared guarded fixture loader for claim fixture tests."""

from __future__ import annotations

import hashlib
import os
import stat
from pathlib import Path


def load_fixture_bytes_guarded(fixture_path: Path, base_dir: Path | None = None) -> tuple[bytes, str]:
    """Read fixture bytes from disk with symlink refusal, root containment, and SHA-256 digest."""
    if base_dir is not None:
        root = base_dir.resolve(strict=True)
        candidate = fixture_path if fixture_path.is_absolute() else (root / fixture_path)
        if candidate.is_symlink():
            raise ValueError(f"Refusing symlinked fixture path: {candidate}")

        walk = root
        rel_parts = candidate.relative_to(root).parts if candidate.is_absolute() else fixture_path.parts
        for part in rel_parts:
            if part in ("", "."):
                continue
            if part == "..":
                raise ValueError(f"Refusing parent traversal in fixture path: {fixture_path}")
            walk = walk / part
            if walk.is_symlink():
                raise ValueError(f"Refusing access to fixture path:  {walk}")

        resolved = candidate.resolve(strict=True)
        try:
            resolved.relative_to(root)
        except ValueError as exc:
            raise ValueError(f"Fixture path escapes base_dir root ({root}): {resolved}") from exc
    else:
        candidate = fixture_path
        if candidate.is_symlink():
            raise ValueError(f"Refusing symlinked fixture path: {candidate}")
        resolved = candidate.resolve(strict=True)

    if resolved.is_symlink():
        raise ValueError(f"Refusing symlinked fixture target: {resolved}")

    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(resolved, flags)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise ValueError(f"Refusing non-regular fixture file: {resolved}")
        hasher = hashlib.sha256()
        chunks: list[bytes] = []
        with os.fdopen(fd, "rb", closefd=False) as handle:
            for chunk in iter(lambda: handle.read(65536), b""):
                hasher.update(chunk)
                chunks.append(chunk)
        return b"".join(chunks), hasher.hexdigest()
    finally:
        os.close(fd)
