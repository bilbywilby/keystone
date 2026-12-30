"""Load local MRF snapshot files (JSON/CSV) for indexing (stdlib-only, fail-closed)."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import stat
from pathlib import Path
from typing import Any, Dict, List


class MrfLoadError(ValueError):
    pass


def _read_regular_file(path: Path) -> bytes:
    if path.is_symlink():
        raise MrfLoadError(f"refusing symlink: {path}")
    fd = os.open(str(path), os.O_RDONLY)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise MrfLoadError(f"not a regular file: {path}")
        chunks = []
        while True:
            b = os.read(fd, 65536)
            if not b:
                break
            chunks.append(b)
        return b"".join(chunks)
    finally:
        os.close(fd)


def load_mrf_rows(path: str | Path, *, fmt: str = "auto") -> Dict[str, Any]:
    p = Path(path)
    raw = _read_regular_file(p)
    sha256 = hashlib.sha256(raw).hexdigest()
    resolved = (fmt or "auto").lower()
    if resolved == "auto":
        resolved = "csv" if p.suffix.lower() == ".csv" else "json"
    if resolved == "json":
        try:
            payload = json.loads(raw.decode("utf-8"))
        except Exception as e:
            raise MrfLoadError(f"invalid JSON: {e}") from e
        if isinstance(payload, list):
            rows = payload
        elif isinstance(payload, dict):
            for k in ("rows", "items", "records", "in_network", "out_of_network"):
                if k in payload:
                    v = payload[k]
                    if not isinstance(v, list):
                        raise MrfLoadError(f"{k} must be a list")
                    rows = v
                    break
            else:
                raise MrfLoadError("JSON object must contain a rows/items/records list")
        else:
            raise MrfLoadError("JSON root must be list or object")
    elif resolved == "csv":
        try:
            text = raw.decode("utf-8-sig")
        except Exception as e:
            raise MrfLoadError(f"invalid CSV encoding: {e}") from e
        reader = csv.DictReader(text.splitlines())
        if not reader.fieldnames:
            raise MrfLoadError("CSV missing header row")
        rows = []
        for rec in reader:
            # keep empty strings as-is; normalizer/guard will decide
            rows.append({(k or ""): (v if v is not None else "") for k, v in rec.items() if k is not None})
    else:
        raise MrfLoadError(f"unsupported format: {fmt}")
    if not isinstance(rows, list):
        raise MrfLoadError("rows must be a list")
    return {"source_path": str(p), "format": resolved, "snapshot_sha256": sha256, "rows": rows}
