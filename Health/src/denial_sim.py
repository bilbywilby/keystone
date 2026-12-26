"""Deterministic claim-variant generator for denial simulation (stdlib-only).

Purpose: generate synthetic denial/case variants from a seed for training/tests.
Use case: "show me 6 realistic denial examples" without using PHI.
"""
from __future__ import annotations
import hashlib, json

SCENARIOS = ("CO-16", "CO-197", "PR-96", "NSA", "COB", "CLEAN")

def generate_variants(seed: str, count: int = 6) -> list[dict]:
    out = []
    for i in range(max(1, count)):
        digest = hashlib.sha256(f"{seed}:{i}".encode("utf-8")).hexdigest()
        code = SCENARIOS[int(digest[:2], 16) % len(SCENARIOS)]
        out.append({"id": f"sim-{i:02d}", "code": code, "seed_hash": digest[:16]})
    return out

if __name__ == "__main__":
    print(json.dumps(generate_variants("keystone-beta", 6), indent=2))
