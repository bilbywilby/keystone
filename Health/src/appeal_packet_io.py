# ==============================================================================
# Health/src/appeal_packet_io.py
# Atomic appeal-packet writer + SHA-256 sidecar (zero-dependency)
# ------------------------------------------------------------------------------
# Purpose:
#   Writes rendered appeal packet bytes atomically and emits a deterministic
#   "<name>.sha256" sidecar (or caller-specified sidecar path).
#
# Key pieces:
#   - WriteReceipt dataclass (packet_path, bytes_written, packet_sha256, sidecar)
#   - write_appeal_packet_with_sidecar(): atomic write + digest + sidecar write
#
# Integrity:
#   - Uses temp-file + fsync + os.replace for atomic packet/sidecar writes
#   - Sidecar format: "<hexsha256>  <filename>\n"
#
# Run / verify:
#   python3 -m unittest Health.tests.test_appeal_packet_io -v
# ==============================================================================
"""Zero-dependency Python 3.12 atomic writer for appeal packets and SHA-256 sidecars."""

from __future__ import annotations

import hashlib
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PacketArtifactReceipt:
    """Immutable record of atomically written packet and sidecar artifacts."""

    packet_path: Path
    sidecar_path: Path
    packet_sha256: str
    bytes_written: int


def _fsync_directory(directory: Path) -> None:
    """Best-effort directory fsync so directory entry renames persist."""
    try:
        dir_fd = os.open(directory, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(dir_fd)
    except OSError:
        pass
    finally:
        os.close(dir_fd)


def _reject_symlink_target(target: Path) -> None:
    """Refuse writing through a symlinked destination or parent directory."""
    if target.is_symlink():
        raise ValueError(f"Refusing to replace symlink target: {target}")
    for parent in target.parents:
        if parent == Path(parent.anchor):
            continue
        if parent.is_symlink():
            raise ValueError(f"Refusing symlinked parent directory: {parent}")


def atomic_write_bytes(
    target: Path,
    payload: bytes,
    *,
    mode: int = 0o600,
    dir_mode: int = 0o700,
) -> int:
    """Atomically write payload to target via mkstemp, fsync, chmod, and os.replace."""
    dest = target if target.is_absolute() else (Path.cwd() / target)
    parent = dest.parent
    parent.mkdir(parents=True, exist_ok=True, mode=dir_mode)
    _reject_symlink_target(dest)

    fd, tmp_name = tempfile.mkstemp(prefix=f".{dest.name}.", suffix=".tmp", dir=str(parent))
    tmp_path = Path(tmp_name)
    try:
        os.fchmod(fd, mode)
        view = memoryview(payload)
        total_written = 0
        while total_written < len(payload):
            written = os.write(fd, view[total_written:])
            if written <= 0:
                raise OSError(f"Short write while staging atomic file: {dest}")
            total_written += written
        os.fsync(fd)
        os.close(fd)
        fd = -1

        os.replace(tmp_path, dest)
        _fsync_directory(parent)
        return total_written
    except Exception:
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                pass
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def write_appeal_packet_with_sidecar(
    packet_path: Path,
    markdown_text: str,
    *,
    sidecar_path: Path | None = None,
    mode: int = 0o600,
    dir_mode: int = 0o700,
) -> PacketArtifactReceipt:
    """Write an appeal/IDR Markdown packet and its deterministic SHA-256 sidecar atomically."""
    packet_bytes = markdown_text.encode("utf-8")
    digest = hashlib.sha256(packet_bytes).hexdigest()

    dest_packet = packet_path if packet_path.is_absolute() else (Path.cwd() / packet_path)
    dest_sidecar = (
        sidecar_path
        if sidecar_path is not None and sidecar_path.is_absolute()
        else (
            (Path.cwd() / sidecar_path)
            if sidecar_path is not None
            else Path(f"{dest_packet}.sha256")
        )
    )

    bytes_written = atomic_write_bytes(
        dest_packet,
        packet_bytes,
        mode=mode,
        dir_mode=dir_mode,
    )
    sidecar_payload = f"{digest}  {dest_packet.name}\n".encode("utf-8")
    atomic_write_bytes(
        dest_sidecar,
        sidecar_payload,
        mode=mode,
        dir_mode=dir_mode,
    )

    return PacketArtifactReceipt(
        packet_path=dest_packet,
        sidecar_path=dest_sidecar,
        packet_sha256=digest,
        bytes_written=bytes_written,
    )


# Operational Notes
# * Partial-write & crash safety: Stages in the same destination directory so os.replace stays atomic on POSIX/Termux filesystems; os.fchmod(fd, mode) sets 0600 before os.replace exposes the inode.
# * Sidecar format: Emits <hex-sha256>  <filename>\n (standard sha256sum -c compatible) using the exact UTF-8 bytes written to packet_path.
# * Cleanup on failure: Closes any open descriptor and unlinks the temp file before re-raising exceptions.
