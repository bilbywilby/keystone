from __future__ import annotations

import hashlib
import hmac
import json
import os
import tempfile
from contextlib import contextmanager
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Optional, Tuple

try:
    import fcntl
except Exception:  # pragma: no cover
    fcntl = None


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


def _refuse_symlink(path: Path) -> None:
    if Path(path).is_symlink():
        raise ValueError(f"Refusing symlink target: {path}")


def atomic_write_bytes(path: Path, data: bytes, *, mode: int = 0o600) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    _refuse_symlink(path.parent)
    _refuse_symlink(path)
    fd, tmp = tempfile.mkstemp(prefix=".tmp_ledger_", dir=str(path.parent))
    tmp_path = Path(tmp)
    try:
        os.fchmod(fd, mode)
        view = memoryview(data)
        written = 0
        while written < len(data):
            n = os.write(fd, view[written:])
            if n <= 0:
                raise OSError("Short write during atomic ledger update")
            written += n
        os.fsync(fd)
        os.close(fd)
        fd = -1
        os.replace(tmp_path, path)
    except Exception:
        if fd >= 0:
            try:
                os.close(fd)
            except Exception:
                pass
        try:
            tmp_path.unlink(missing_ok=True)
        except Exception:
            pass
        raise


def atomic_write_text(path: Path, text: str, mode: int = 0o600) -> None:
    atomic_write_bytes(Path(path), text.encode("utf-8"), mode=mode)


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


def make_line_flagged_event(*, event_id: str, ts_utc: str, case_id: str, subject_hmac_sha256: str, line_id: str, code: str, code_system: str = "CPT", modifiers: Optional[List[str]] = None, units: int = 1, billed_cents: int = 0, anchor_source: str = "", anchor_cents: int = 0, anchor_effective_date: str = "", anchor_stale_days: int = 0, threshold_pct: str = "0.1000", min_delta_cents: int = 500, benchmark_basis: str = "", mode: str = "") -> Dict[str, Any]:
    var = compute_variance(billed_cents, anchor_cents, threshold_pct=_d(threshold_pct), min_delta_cents=min_delta_cents)
    ev = {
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
    if benchmark_basis:
        ev["benchmark_basis"] = str(benchmark_basis)
    if mode:
        ev["mode"] = str(mode)
    return ev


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


def compute_staleness_decay(stale_days: int) -> Decimal:
    if stale_days < 0:
        raise ValueError("stale_days must be non-negative")
    raw = Decimal("1") - (Decimal(stale_days) / Decimal("730"))
    return raw if raw > Decimal("0.25") else Decimal("0.25")


def blend_anchors(anchors: List[Dict[str, Any]], *, hard_cap_days: int = 730) -> Dict[str, Any]:
    eligible = []
    for a in anchors:
        stale = int(a.get("stale_days", 0))
        cents = int(a.get("cents", 0))
        if stale <= hard_cap_days and cents > 0:
            eligible.append({"source": str(a.get("source") or ""), "cents": cents, "stale_days": stale})
    if not eligible:
        raise ValueError("No eligible anchors within staleness hard cap")
    weighted_sum = Decimal("0")
    weight_total = Decimal("0")
    min_stale = min(a["stale_days"] for a in eligible)
    for s in eligible:
        w = compute_staleness_decay(s["stale_days"])
        weighted_sum += Decimal(s["cents"]) * w
        weight_total += w
    blended_cents = int((weighted_sum / weight_total).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    primary = max(eligible, key=lambda a: (compute_staleness_decay(a["stale_days"]), -a["stale_days"]))
    if len(eligible) >= 2 and min_stale <= 180:
        confidence = "HIGH"
    elif min_stale <= 365:
        confidence = "MEDIUM"
    else:
        confidence = "LOW"
    source_label = primary["source"] if len(eligible) == 1 else f"BLEND_{len(eligible)}:{primary['source']}"
    return {"anchor_source": source_label, "anchor_cents": blended_cents, "anchor_stale_days": min_stale, "confidence": confidence}


def verify_manifest_sha256(manifest_path: Path, base_dir: Path | None = None) -> Tuple[bool, List[str]]:
    manifest_path = Path(manifest_path)
    base_dir = Path(base_dir) if base_dir is not None else manifest_path.parent
    _refuse_symlink(manifest_path)
    errors: List[str] = []
    for line in manifest_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        if "  " not in line:
            errors.append("manifest: malformed line")
            continue
        digest, rel_path = line.split("  ", 1)
        target = (base_dir / rel_path).resolve()
        if not target.is_relative_to(base_dir.resolve()) or not target.is_file():
            errors.append(f"manifest missing/unsafe: {rel_path}")
            continue
        actual = hashlib.sha256(target.read_bytes()).hexdigest()
        if actual != digest:
            errors.append(f"manifest digest mismatch: {rel_path}")
    return (len(errors) == 0, errors)


def read_last_non_empty_line(ledger_path: Path) -> Optional[str]:
    """Read only the last non-empty JSONL line without loading the full ledger."""
    ledger_path = Path(ledger_path)
    _refuse_symlink(ledger_path)
    if not ledger_path.exists():
        return None
    if not ledger_path.is_file():
        raise ValueError(f"Ledger path is not a regular file: {ledger_path}")
    with ledger_path.open("rb") as f:
        f.seek(0, os.SEEK_END)
        size = f.tell()
        if size == 0:
            return None
        pos = size
        chunks: List[bytes] = []
        while pos > 0:
            read_len = min(8192, pos)
            pos -= read_len
            f.seek(pos)
            buf = f.read(read_len)
            if not chunks:
                buf = buf.rstrip(b"\r\n")
                if not buf:
                    continue
            nl = buf.rfind(b"\n")
            if nl != -1:
                chunks.append(buf[nl + 1:])
                candidate = b"".join(reversed(chunks)).strip()
                if candidate:
                    return candidate.decode("utf-8")
                chunks.clear()
                buf = buf[:nl].rstrip(b"\r\n")
                if not buf:
                    continue
                nl2 = buf.rfind(b"\n")
                if nl2 != -1:
                    chunks.append(buf[nl2 + 1:])
                else:
                    chunks.append(buf)
                    continue
                candidate = b"".join(reversed(chunks)).strip()
                if candidate:
                    return candidate.decode("utf-8")
                chunks.clear()
                continue
            else:
                chunks.append(buf)
        if not chunks:
            return None
        line = b"".join(reversed(chunks)).strip()
        return line.decode("utf-8") if line else None


def append_chained_event(ledger_path: Path, event_without_hash: Dict[str, Any], *, verify_existing: bool = True) -> Dict[str, Any]:
    """Append a hash-chained event; tail-read O(1) when verify_existing=False."""
    ledger_path = Path(ledger_path)
    _refuse_symlink(ledger_path)
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    _refuse_symlink(ledger_path.parent)
    prev_hash = GENESIS
    needs_leading_newline = False
    if ledger_path.exists():
        if verify_existing:
            existing = read_jsonl(ledger_path)
            ok, errors = verify_chain(existing)
            if not ok:
                raise ValueError("existing ledger chain invalid: " + "; ".join(errors))
            if existing:
                prev_hash = str(existing[-1].get("event_hash") or GENESIS)
            last_line = read_last_non_empty_line(ledger_path)
        else:
            last_line = read_last_non_empty_line(ledger_path)
            if last_line is not None:
                last_event = json.loads(last_line)
                if not isinstance(last_event, dict) or not isinstance(last_event.get("event_hash"), str):
                    raise ValueError("Tail JSONL line missing string event_hash")
                prev_hash = str(last_event["event_hash"])
        if last_line is not None:
            with ledger_path.open("rb") as f:
                f.seek(0, os.SEEK_END)
                size = f.tell()
                if size > 0:
                    f.seek(size - 1)
                    needs_leading_newline = f.read(1) != b"\n"
    record = dict(event_without_hash)
    record["prev_event_hash"] = prev_hash
    record["event_hash"] = event_hash(record)
    serialized = canon(record)
    prefix = "\n" if needs_leading_newline else ""
    encoded = (prefix + serialized + "\n").encode("utf-8")
    if not ledger_path.exists():
        atomic_write_bytes(ledger_path, encoded, mode=0o600)
    else:
        nofollow = getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(str(ledger_path), os.O_WRONLY | os.O_APPEND | nofollow)
        try:
            os.fchmod(fd, 0o600)
            view = memoryview(encoded)
            written = 0
            while written < len(encoded):
                n = os.write(fd, view[written:])
                if n <= 0:
                    raise OSError("Short write during chained ledger append")
                written += n
            os.fsync(fd)
        finally:
            os.close(fd)
    return record


@contextmanager
def ledger_flock(ledger_path: Path) -> Iterator[None]:
    if fcntl is None:
        raise RuntimeError("fcntl not available for ledger locking")
    ledger_path = Path(ledger_path)
    _refuse_symlink(ledger_path)
    lock_path = ledger_path.parent / f".{ledger_path.name}.lock"
    _refuse_symlink(lock_path)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR | nofollow, 0o600)
    try:
        os.fchmod(fd, 0o600)
        fcntl.flock(fd, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def append_chained_event_locked(ledger_path: Path, event_without_hash: Dict[str, Any], *, verify_existing: bool = True) -> Dict[str, Any]:
    with ledger_flock(ledger_path):
        return append_chained_event(ledger_path, event_without_hash, verify_existing=verify_existing)
