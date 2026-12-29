from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class FeeRow:
    code: str
    rate_cents: int
    ptp_flag: str = ""


def diff_fee_pack(previous: Iterable[FeeRow], current: Iterable[FeeRow]) -> dict[str, object]:
    prev_map = {r.code: r for r in previous}
    curr_map = {r.code: r for r in current}
    added, removed, changed = [], [], []

    for code in sorted(curr_map.keys() - prev_map.keys()):
        added.append({"code": code, "rate_cents": curr_map[code].rate_cents})
    for code in sorted(prev_map.keys() - curr_map.keys()):
        removed.append({"code": code, "rate_cents": prev_map[code].rate_cents})
    for code in sorted(prev_map.keys() & curr_map.keys()):
        p, c = prev_map[code], curr_map[code]
        if p.rate_cents != c.rate_cents or p.ptp_flag != c.ptp_flag:
            changed.append({
                "code": code,
                "delta_cents": c.rate_cents - p.rate_cents,
                "ptp_changed": p.ptp_flag != c.ptp_flag,
            })
    return {"added": added, "removed": removed, "changed": changed}
