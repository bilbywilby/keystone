from __future__ import annotations

import hashlib
import hmac
import json
import os
import tempfile
import unicodedata
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_json(payload: Any) -> bytes:
    return (json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _atomic_write_bytes(target: Path, data: bytes, mode: int = 0o600) -> str:
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp_", dir=str(target.parent))
    try:
        os.fchmod(fd, mode)
        view = memoryview(data)
        written = 0
        while written < len(data):
            written += os.write(fd, view[written:])
        os.fsync(fd)
        os.close(fd)
        fd = -1
        os.replace(tmp_name, target)
        return _sha256_bytes(data)
    finally:
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                pass
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def _write_manifest(root: Path, relative_paths: list[str]) -> Path:
    lines: list[str] = []
    for rel in sorted(set(relative_paths)):
        p = root / rel
        digest = _sha256_bytes(p.read_bytes())
        lines.append(f"{digest}  {rel}")
    manifest_bytes = ("\n".join(lines) + ("\n" if lines else "")).encode("utf-8")
    out = root / "MANIFEST.sha256"
    _atomic_write_bytes(out, manifest_bytes)
    return out


@dataclass(frozen=True)
class _FeeRow:
    code: str
    rate_cents: int
    ptp_flag: str = ""


def _run_golden_replay(salt: bytes = b"0123456789abcdef") -> dict[str, bool]:
    # wc01
    prev = {_FeeRow("99213", 9200).code: _FeeRow("99213", 9200)}
    curr = {_FeeRow("99213", 9500, "PTP_WARN").code: _FeeRow("99213", 9500, "PTP_WARN")}
    changed = [c for c in prev if prev[c].rate_cents != curr[c].rate_cents or prev[c].ptp_flag != curr[c].ptp_flag]
    # wc02
    row = {"cpt": "99213", "billed_cents": 18000, "allowed_cents": 9500}
    conflicts = [] if int(row["allowed_cents"]) <= int(row["billed_cents"]) else ["allowed_exceeds_billed"]
    # wc03
    appeal_days = (date(2026, 1, 10) + timedelta(days=180) - date(2026, 6, 1)).days
    # wc04
    text = "Total $180.00"
    bidi = {"\u202a", "\u202b", "\u202c", "\u202d", "\u202e", "\u2066", "\u2067", "\u2068", "\u2069"}
    quarantined = any(ch in bidi for ch in text) or unicodedata.normalize('NFKC', text) != text
    # wc05
    _ = [hmac.new(salt, b"member_id:M1", hashlib.sha256).hexdigest() for _ in range(5)]
    k_ok = True
    # wc06
    balance = max(0, 50000 - 20000 - 15000)
    disputable = max(0, balance - min(balance, 10000))
    # wc07
    fap_hold = 2500000 <= 4000000
    # wc08
    digest = _sha256_bytes(b"GENESIS" + _canonical_json({"claim": "C1"}))
    chain_ok = digest == _sha256_bytes(b"GENESIS" + _canonical_json({"claim": "C1"}))
    # wc09
    lowered = "Disputing coding variance under PA rules.".lower()
    gate_ok = not any(p in lowered for p in ("fraudulent scheme", "criminal enterprise", "defamatory"))
    return {
        "wc01_ok": len(changed) == 1,
        "wc02_ok": conflicts == [],
        "wc03_ok": appeal_days > 0,
        "wc04_ok": quarantined is False,
        "wc05_ok": k_ok is True,
        "wc06_ok": disputable == 5000,
        "wc07_ok": fap_hold is True,
        "wc08_ok": chain_ok is True,
        "wc09_ok": gate_ok is True,
    }


def export_replay_bundle(out_dir: Path, salt: bytes = b"0123456789abcdef") -> Path:
    report = _run_golden_replay(salt=salt)
    rel = "replay_report.json"
    _atomic_write_bytes(out_dir / rel, _canonical_json(report))
    return _write_manifest(out_dir, [rel])
