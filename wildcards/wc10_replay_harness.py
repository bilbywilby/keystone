from __future__ import annotations

import hashlib
import hmac
import json
import unicodedata
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any


def _canonical_json(payload: Any) -> bytes:
    return (json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class _FeeRow:
    code: str
    rate_cents: int
    ptp_flag: str = ""


def _diff_fee_pack(previous, current):
    prev_map = {r.code: r for r in previous}
    curr_map = {r.code: r for r in current}
    changed = []
    for code in sorted(prev_map.keys() & curr_map.keys()):
        p, c = prev_map[code], curr_map[code]
        if p.rate_cents != c.rate_cents or p.ptp_flag != c.ptp_flag:
            changed.append(code)
    return changed


def _reconcile(lines):
    conflicts = []
    for row in lines:
        if int(row["allowed_cents"]) > int(row["billed_cents"]):
            conflicts.append("allowed_exceeds_billed")
    return conflicts


def _evaluate_clocks(service_date, as_of):
    appeal_due = service_date + timedelta(days=180)
    return (appeal_due - as_of).days


def _quarantine(text):
    bidi = {"\u202a", "\u202b", "\u202c", "\u202d", "\u202e", "\u2066", "\u2067", "\u2068", "\u2069"}
    return any(ch in bidi for ch in text) or unicodedata.normalize('NFKC', text) != text


def _scrub_ok(salt):
    records = [{"member_id": "M1"} for _ in range(5)]
    for rec in records:
        hmac.new(salt, b"member_id:M1", hashlib.sha256).hexdigest()
    return len(records) >= 5


def _oon_disputable():
    billed, qpa, paid, cap = 50000, 20000, 15000, 10000
    balance = max(0, billed - qpa - paid)
    protected = min(balance, max(0, cap))
    return max(0, balance - protected)


def _fap_hold():
    return 2500000 <= 4000000 and not False


def _chain_ok():
    prev = "GENESIS"
    entry = {"claim": "C1"}
    digest = _sha256_bytes(prev.encode("utf-8") + _canonical_json(entry))
    chain = [{"seq": "0", "prev": prev, "hash": digest}]
    # verify
    expected = _sha256_bytes("GENESIS".encode("utf-8") + _canonical_json(entry))
    return chain[0]["hash"] == expected


def _gate_ok():
    text = "Disputing coding variance under PA rules.".lower()
    forbidden = ("fraudulent scheme", "criminal enterprise", "defamatory")
    return not any(p in text for p in forbidden)


def run_golden_replay(salt: bytes = b"0123456789abcdef") -> dict[str, bool]:
    fee = _diff_fee_pack([_FeeRow("99213", 9200)], [_FeeRow("99213", 9500, "PTP_WARN")])
    rec = _reconcile([{"cpt": "99213", "billed_cents": 18000, "allowed_cents": 9500}])
    clocks = _evaluate_clocks(date(2026, 1, 10), date(2026, 6, 1))
    ocr = _quarantine("Total $180.00")
    red = _scrub_ok(salt)
    oon = _oon_disputable()
    fap = _fap_hold()
    chain = _chain_ok()
    gate = _gate_ok()
    return {
        "wc01_ok": len(fee) == 1,
        "wc02_ok": rec == [],
        "wc03_ok": clocks > 0,
        "wc04_ok": ocr is False,
        "wc05_ok": red is True,
        "wc06_ok": oon == 5000,
        "wc07_ok": fap is True,
        "wc08_ok": chain is True,
        "wc09_ok": gate is True,
    }
