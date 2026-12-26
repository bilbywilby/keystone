#!/usr/bin/env python3
"""Zero-dependency diff generator for PA public health JSON/briefing snapshots.

Purpose:
  Emit a deterministic Markdown changelog between two snapshot JSON files.
Use case:
  python3 scripts/pa_health_briefing_diff.py snapshots/2026-12-25.json snapshots/2026-12-26.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

# Fields ignored as noisy metadata unless --include-metadata is passed
METADATA_FIELDS = frozenset({"verified_date", "retrieved_at"})


def _load_snapshots(path: Path) -> dict[str, dict[str, Any]]:
    if path.is_symlink():
        raise SystemExit(f"Refusing symlinked path: {path}")
    raw = json.loads(path.read_text(encoding="utf-8"))
    records = raw if isinstance(raw, list) else [raw]
    indexed: dict[str, dict[str, Any]] = {}
    for rec in records:
        if not isinstance(rec, dict) or "snapshot_id" not in rec:
            raise SystemExit(f"Invalid snapshot object in {path} (missing snapshot_id)")
        snap_id = str(rec["snapshot_id"])
        if snap_id in indexed:
            raise SystemExit(f"Duplicate snapshot_id '{snap_id}' in {path}")
        indexed[snap_id] = rec
    return indexed


def _strip_metadata(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _strip_metadata(v) for k, v in obj.items() if k not in METADATA_FIELDS}
    if isinstance(obj, list):
        return [_strip_metadata(v) for v in obj]
    return obj


def _flatten(obj: Any, prefix: str = "", include_metadata: bool = False) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if isinstance(obj, dict):
        for key in sorted(obj.keys()):
            if not include_metadata and key in METADATA_FIELDS:
                continue
            path = f"{prefix}.{key}" if prefix else key
            val = obj[key]
            if isinstance(val, dict):
                out.update(_flatten(val, path, include_metadata))
            elif isinstance(val, list) and not include_metadata:
                out[path] = _strip_metadata(val)
            else:
                out[path] = val
    else:
        out[prefix] = obj
    return out


def _fmt_val(val: Any) -> str:
    if isinstance(val, list):
        return f"`{json.dumps(val, ensure_ascii=False, sort_keys=True)}`"
    if val is None:
        return "`null`"
    return f"`{val}`"


def diff_snapshots(
    old_map: dict[str, dict[str, Any]],
    new_map: dict[str, dict[str, Any]],
    include_metadata: bool = False,
) -> dict[str, Any]:
    old_ids = set(old_map.keys())
    new_ids = set(new_map.keys())

    added = sorted(new_ids - old_ids)
    removed = sorted(old_ids - new_ids)
    modified: dict[str, list[tuple[str, Any, Any]]] = {}

    for snap_id in sorted(old_ids & new_ids):
        old_flat = _flatten(old_map[snap_id], include_metadata=include_metadata)
        new_flat = _flatten(new_map[snap_id], include_metadata=include_metadata)
        all_keys = sorted(set(old_flat.keys()) | set(new_flat.keys()))
        changes: list[tuple[str, Any, Any]] = []
        for key in all_keys:
            ov = old_flat.get(key, "<missing>")
            nv = new_flat.get(key, "<missing>")
            if ov != nv:
                changes.append((key, ov, nv))
        if changes:
            modified[snap_id] = changes

    return {"added": added, "removed": removed, "modified": modified}


def render_markdown(
    diff: dict[str, Any],
    old_map: dict[str, dict[str, Any]],
    new_map: dict[str, dict[str, Any]],
    old_label: str,
    new_label: str,
) -> str:
    lines: list[str] = [
        f"### PA Health Snapshot Changelog (`{old_label}` -> `{new_label}`)",
        "",
    ]

    if not diff["added"] and not diff["removed"] and not diff["modified"]:
        lines.append("No substantive rule or threshold changes detected.")
        return "\n".join(lines) + "\n"

    lines.append(
        f"- **Added:** {len(diff['added'])} | **Modified:** {len(diff['modified'])} | **Removed:** {len(diff['removed'])}"
    )
    lines.append("")

    if diff["added"]:
        lines.append("#### Added")
        for snap_id in diff["added"]:
            rec = new_map[snap_id]
            lines.append(
                f"- `{snap_id}` ({rec.get('program', 'UNKNOWN')}, effective `{rec.get('effective_date', 'n/a')}`): {rec.get('title', '')}"
            )
        lines.append("")

    if diff["modified"]:
        lines.append("#### Modified")
        for snap_id, changes in diff["modified"].items():
            rec = new_map[snap_id]
            lines.append(f"- `{snap_id}` ({rec.get('program', 'UNKNOWN')})")
            for key, ov, nv in changes:
                lines.append(f"  - `{key}`: {_fmt_val(ov)} -> {_fmt_val(nv)}")
        lines.append("")

    if diff["removed"]:
        lines.append("#### Removed")
        for snap_id in diff["removed"]:
            rec = old_map[snap_id]
            lines.append(f"- `{snap_id}` ({rec.get('program', 'UNKNOWN')}): {rec.get('title', '')}")
        lines.append("")

    return "\n".join(lines)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Diff two PA health JSON snapshots and emit a Markdown changelog block."
    )
    parser.add_argument("old_snapshot", type=Path, help="Previous snapshot JSON file")
    parser.add_argument("new_snapshot", type=Path, help="New snapshot JSON file")
    parser.add_argument(
        "--include-metadata",
        action="store_true",
        help="Include verified_date and retrieved_at changes",
    )
    parser.add_argument(
        "--exit-code",
        action="store_true",
        help="Exit with code 2 if any changes are detected (useful for CI gates)",
    )
    args = parser.parse_args(argv)

    old_map = _load_snapshots(args.old_snapshot)
    new_map = _load_snapshots(args.new_snapshot)
    diff = diff_snapshots(old_map, new_map, include_metadata=args.include_metadata)

    md = render_markdown(
        diff,
        old_map,
        new_map,
        str(args.old_snapshot),
        str(args.new_snapshot),
    )
    print(md, end="")

    has_changes = bool(diff["added"] or diff["removed"] or diff["modified"])
    if args.exit_code and has_changes:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
