from __future__ import annotations

import hashlib
import hmac
import json
import os
import tempfile
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

GENESIS = "GENESIS"


def canon(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_hex(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def hmac_subject(identifier: str, salt: bytes) -> str:
    if not isinstance(identifier, str) or not identifier:
        raise ValueError("identifier must be non-empty string")
    if not isinstance(salt, (bytes, bytearray)) or len(salt) < 16:
        raise ValueError("salt must be bytes (>=16 bytes)")
    return hmac.new(bytes(salt), identifier.encode("utf-8"), hashlib.sha256).hexdigest()


def atomic_write_text(path: Path, text: str, mode: int = 0o600) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp_", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        os.chmod(path, mode)
    except Exception:
        try:
            os.unlink(tmp)
        except Exception:
            pass
        raise


def read_jsonl(path: Path) -> List[Dict[str, Any]]:
    events: List[Dict[str, Any]] = []
    with Path(path).open("r", encoding="utf-8") as f:
        for i, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            if not isinstance(obj, dict):
                raise ValueError(f"line {i} is not an object")
            events.append(obj)
    return events


def write_jsonl(path: Path, events: List[Dict[str, Any]], mode: int = 0o600) -> None:
    text = "".join(canon(e) + "\n" for e in events)
    atomic_write_text(Path(path), text, mode=mode)


def append_jsonl(path: Path, events: List[Dict[str, Any]], mode: int = 0o600) -> None:
    path = Path(path)
    existing = read_jsonl(path) if path.exists() else []
    write_jsonl(path, existing + list(events), mode=mode)


def event_hash(event: Dict[str, Any]) -> str:
    base = {k: v for k, v in event.items() if k != "event_hash"}
    return sha256_hex(canon(base))


def chain_events(events: List[Dict[str, Any]], prev_hash: str = GENESIS) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    cur = prev_hash
    for e in events:
        e2 = dict(e)
        e2["prev_event_hash"] = cur
        e2["event_hash"] = event_hash(e2)
        out.append(e2)
        cur = e2["event_hash"]
    return out


def verify_chain(events: List[Dict[str, Any]]) -> Tuple[bool, List[str]]:
    errors: List[str] = []
    prev = GENESIS
    for i, e in enumerate(events):
        if e.get("prev_event_hash") != prev:
            errors.append(f"event {i}: prev_event_hash mismatch")
        expected = event_hash(e)
        if e.get("event_hash") != expected:
            errors.append(f"event {i}: event_hash mismatch")
        prev = str(e.get("event_hash"))
    return (len(errors) == 0, errors)


def _d(s: Any) -> Decimal:
    return Decimal(str(s))


def quantize_pct(value: Decimal) -> str:
    return str(value.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))


def compute_variance(billed_cents: int, anchor_cents: int, threshold_pct: Decimal = Decimal("0.10"), min_delta_cents: int = 500) -> Dict[str, Any]:
    if anchor_cents <= 0:
        raise ValueError("anchor_cents must be > 0")
    delta_cents = billed_cents - anchor_cents
    delta_pct = (_d(delta_cents) / _d(anchor_cents))
    flagged = delta_pct > threshold_pct and delta_cents >= min_delta_cents
    target_ceiling_cents = int((_d(anchor_cents) * (_d(1) + threshold_pct)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    counter_offer_cents = max(anchor_cents, min(target_ceiling_cents, billed_cents))
    return {
        "delta_cents": delta_cents,
        "delta_pct": quantize_pct(delta_pct),
        "threshold_pct": quantize_pct(threshold_pct),
        "flagged": bool(flagged),
        "target_ceiling_cents": target_ceiling_cents,
        "counter_offer_cents": counter_offer_cents,
    }


def make_line_flagged_event(*, event_id: str, ts_utc: str, case_id: str, subject_hmac_sha256: str, line_id: str, code: str, code_system: str = "CPT", modifiers: Optional[List[str]] = None, units: int = 1, billed_cents: int = 0, anchor_source: str = "", anchor_cents: int = 0, anchor_effective_date: str = "", anchor_stale_days: int = 0, threshold_pct: str = "0.1000", min_delta_cents: int = 500) -> Dict[str, Any]:
    var = compute_variance(billed_cents, anchor_cents, threshold_pct=_d(threshold_pct), min_delta_cents=min_delta_cents)
    return {
        "event_id": event_id,
        "ts_utc": ts_utc,
        "case_id": case_id,
        "subject_hmac_sha256": subject_hmac_sha256,
        "event_type": "LINE_FLAGGED",
        "line_id": line_id,
        "code_system": code_system,
        "code": code,
        "modifiers": list(modifiers or []),
        "units": units,
        "billed_cents": int(billed_cents),
        "anchor_source": anchor_source,
        "anchor_cents": int(anchor_cents),
        "anchor_effective_date": anchor_effective_date,
        "anchor_stale_days": int(anchor_stale_days),
        "threshold_pct": var["threshold_pct"],
        "delta_pct": var["delta_pct"],
        "delta_cents": var["delta_cents"],
        "target_ceiling_cents": var["target_ceiling_cents"],
        "counter_offer_cents": var["counter_offer_cents"],
        "confidence": "HIGH" if anchor_stale_days <= 365 and anchor_source else "LOW",
        "flagged": var["flagged"],
    }


def make_packet_compiled_event(*, event_id: str, ts_utc: str, case_id: str, subject_hmac_sha256: str, packet_id: str, flagged_line_count: int, total_billed_cents: int, total_target_cents: int, counter_offer_cents: int, statutory_refs: List[str], manifest_sha256: str) -> Dict[str, Any]:
    return {
        "event_id": event_id,
        "ts_utc": ts_utc,
        "case_id": case_id,
        "subject_hmac_sha256": subject_hmac_sha256,
        "event_type": "PACKET_COMPILED",
        "packet_id": packet_id,
        "flagged_line_count": int(flagged_line_count),
        "total_billed_cents": int(total_billed_cents),
        "total_target_cents": int(total_target_cents),
        "counter_offer_cents": int(counter_offer_cents),
        "statutory_refs": list(statutory_refs),
        "manifest_sha256": manifest_sha256,
    }
