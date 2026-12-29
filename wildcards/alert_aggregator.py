"""#13: Cross-source alert aggregation (stdlib-only)."""
from typing import Dict, List


def make_signal(label: str, priority: int, citation: str, detail: str) -> Dict[str, object]:
    """Build an alert signal dict (label, priority, citation, detail)."""
    return {"label": label, "priority": int(priority), "citation": citation, "detail": detail}


def aggregate_alerts(signals: List[Dict[str, object]]) -> List[Dict[str, object]]:
    """Sort signals by descending priority (stable for ties)."""
    return sorted(signals, key=lambda s: -int(s.get("priority", 0)))


def combine(clock_divergences: List[dict], dead_letters: List[dict], unknowns: List[str], bundle_ready: bool) -> List[Dict[str, object]]:
    """Build prioritized alerts from the given sources.

    clock_divergences: results from sol_clock_trap.clock_divergences.
    dead_letters: entries from outbox.OfflineOutbox.dead_letters.
    unknowns: unresolved unknowns ledger entries.
    bundle_ready: whether the export bundle is verified.
    """
    signals: List[Dict[str, object]] = []
    for d in clock_divergences:
        if d.get("drift"):
            signals.append(make_signal(
                f"Clock drift: {d.get('claim_id', '?')}",
                5,
                "NOTICE_DATE/RECEIPT_DATE rule",
                str(d.get("reason") or "receipt/notice gap is not 5 days"),
            ))
    for dl in dead_letters:
        signals.append(make_signal(
            f"Dead letter: {dl.get('idempotency_key', '?')}",
            4,
            "outbox",
            str(dl.get("reason", "")),
        ))
    for u in unknowns:
        signals.append(make_signal(f"Unknown: {u}", 2, "unknowns ledger", "unresolved"))
    if bundle_ready:
        signals.append(make_signal("Bundle ready", 1, "bundle manifest", "verified"))
    return aggregate_alerts(signals)
