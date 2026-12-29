"""Deterministic mutation smoke harness for wildcard API resilience (stdlib-only)."""
from __future__ import annotations

import random
from typing import Any, Dict, List



def _mutate_payload(p: Dict[str, Any], rnd: random.Random) -> Dict[str, Any]:
    q = dict(p)
    if not q:
        return {"x": rnd.choice([0, -1, "", None, [], {}])}
    k = rnd.choice(list(q.keys()))
    v = q[k]
    choices = [None, "", [], {}, -1, 0, 10**9, "unexpected", "\u200b", "2026-13-40"]
    if isinstance(v, (int, float)):
        choices += [v - 1, v + 1, -v]
    if isinstance(v, str):
        choices += [v + "\u200b", v[::-1], " " + v + " "]
    q[k] = rnd.choice(choices)
    # sometimes drop a key
    if rnd.random() < 0.3:
        q.pop(rnd.choice(list(q.keys())), None)
    return q


def run_mutation_smoke(*, seed: int = 1337, cases_per_action: int = 8) -> Dict[str, Any]:
    from . import wc_api
    rnd = random.Random(seed)
    # representative minimal payloads
    samples: Dict[str, Dict[str, Any]] = {
        "to_cents": {"amount": "12.34"},
        "wc01_fee_diff": {"rows": []},
        "wc02_reconcile": {"claim_lines": [{"cpt":"99213","billed_cents":100}], "eob_lines":[{"cpt":"99213","allowed_cents":80}]},
        "wc03_clock": {"events": [], "as_of": "2026-01-01"},
        "wc06_oon": {"billed_cents":50000, "qpa_cents":20000, "state_law_cap_cents":10000},
        "bridge_sol_clock": {"claim": {"service_date": "2025-01-01"}, "as_of": "2026-01-01"},
        "bridge_deadline_copilot": {"anchors": {"service_date":"2025-01-01"}, "as_of":"2026-01-01"},
        "bridge_timeline": {"claim": {"service_date": "2025-01-01"}, "deadlines": []},
        "dispute_packet_build": {"request": {"evidence_ids": ["e1"]}, "citations": ["x"]},
        "packet_preflight": {"packet_request": {"evidence_ids":["e1"]}, "clock": {}, "oon": {}},
        "contradiction_detector": {"lines":[{"line_id":"1","billed_cents":100,"allowed_cents":80,"paid_cents":80,"patient_cents":20}]},
        "pack_diff_oracle": {"key_fields":["code"], "amount_fields":["rate_cents"], "old_rows":[], "new_rows":[]},
        "table_span_normalizer": {"html":"<table><tr><td>A</td></tr></table>"},
        "packet_export_gate": {"case_id_hash":"h","lang":"en","facts":["x"],"citations":[],"exhibits":[{"id":"e1","sha256":"abc"}],"text":"x","cohort_size":20},
    }
    failures: List[Dict[str, Any]] = []
    total = 0
    accepted = 0
    rejected = 0
    for action, base in samples.items():
        for i in range(cases_per_action):
            total += 1
            payload = _mutate_payload(base, rnd)
            try:
                out = wc_api.dispatch(action, payload)
            except (ValueError, TypeError, KeyError, RuntimeError, AssertionError, OverflowError, ZeroDivisionError) as e:
                rejected += 1
                if not str(e):
                    failures.append({"action": action, "case": i, "error": type(e).__name__, "message": "<empty>"})
                continue
            except Exception as e:
                failures.append({"action": action, "case": i, "error": type(e).__name__, "message": str(e)[:200]})
                continue
            accepted += 1
            if not isinstance(out, dict) or out.get("action") != action or "result" not in out:
                failures.append({"action": action, "case": i, "error": "BAD_RESULT_SHAPE", "message": str(type(out))})
    return {"ok": len(failures) == 0, "total_cases": total, "accepted": accepted, "rejected": rejected, "actions": len(samples), "failures": failures[:25], "seed": seed}
