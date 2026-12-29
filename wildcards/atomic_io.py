"""#16: POSIX-safe atomic file writes (mode 0600, fsync, os.replace; stdlib-only)."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

__all__ = ["DEFAULT_MODE", "atomic_write_text", "atomic_write_json", "read_json"]

DEFAULT_MODE = 0o600


def atomic_write_text(path: Path, text: str, mode: int = DEFAULT_MODE) -> Path:
    """Atomically write UTF-8 text to path with restrictive mode.

    Creates the parent directory if missing, writes to a temp file in the same
    directory, fsyncs, then os.replace()s into place. Cleans up on failure.
    Refuses symlink targets/parents (fail-closed).
    """
    target = Path(path)
    if target.is_symlink():
        raise OSError(f"refusing to write symlink target: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    if Path(str(target.parent)).is_symlink():
        raise OSError(f"refusing to write through symlink parent: {target.parent}")
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent))
    tmp_path = Path(tmp_name)
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, target)
        os.chmod(target, mode)
        try:
            dir_fd = os.open(str(target.parent), os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        except OSError:
            pass
        return target
    except BaseException:
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except OSError:
            pass
        raise


def atomic_write_json(path: Path, obj: Any, mode: int = DEFAULT_MODE) -> Path:
    """Write deterministic canonical JSON atomically (sorted keys, LF, trailing newline)."""
    text = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
    return atomic_write_text(path, text, mode=mode)


def read_json(path: Path) -> Any:
    """Read UTF-8 JSON from path."""
    return json.loads(Path(path).read_text(encoding="utf-8"))
