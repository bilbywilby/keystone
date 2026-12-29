"""Deterministic adversarial claim/EOB case generator (stdlib-only).

Generates malformed/edge cases for parsers/validators. No randomness.
Each case is labeled with an expected handling outcome.
"""
from __future__ import annotations

from typing import Any, Dict, List

__all__ = ["adversarial_cases", "MUST_NOT_CRASH"]


MUST_NOT_CRASH = "MUST_NOT_CRASH"  # handler must return structured result/quarantine, never unhandled exception


def adversarial_cases() -> List[Dict[str, Any]]:
    """Return deterministic adversarial cases."""
    return [
        {"name": "not_a_dict", "input": "hello", "expect": MUST_NOT_CRASH},
        {"name": "empty_dict", "input": {}, "expect": MUST_NOT_CRASH},
        {"name": "float_cents", "input": {"claim_id": "C1", "allowed_cents": 100.5}, "expect": "INVALID_SCHEMA"},
        {"name": "nan_dollars", "input": {"claim_id": "C2", "allowed_amount": "NaN", "paid_amount": "0"}, "expect": MUST_NOT_CRASH},
        {"name": "negative_cents", "input": {"claim_id": "C3", "billed_cents": -1}, "expect": "INVALID_SCHEMA"},
        {"name": "bool_cents", "input": {"claim_id": "C4", "paid_cents": True}, "expect": "INVALID_SCHEMA"},
        {"name": "string_cents", "input": {"claim_id": "C5", "allowed_cents": "100"}, "expect": "INVALID_SCHEMA"},
        {"name": "binary_float_dollars", "input": {"claim_id": "C6", "allowed_amount": 10.5}, "expect": "INVALID_SCHEMA"},
        {"name": "homoglyph_reason", "input": {"claim_id": "C7", "denial_reason": "ОTHER", "allowed_amount": "1.00", "paid_amount": "0"}, "expect": MUST_NOT_CRASH},
        {"name": "zero_width_reason", "input": {"claim_id": "C8", "denial_reason": "O\u200bTHER", "allowed_amount": "1.00", "paid_amount": "0"}, "expect": MUST_NOT_CRASH},
        {"name": "deep_nesting", "input": {"a": {"b": {"c": {"d": {"e": {"f": {"g": {"h": {"i": {"j": {"k": {"l": {"m": {"n": {"o": {"p": {"q": {"r": {"s": {"t": {"u": 1}}}}}}}}}}}}}}}}}}}}}, "expect": "INVALID_SCHEMA"},
        {"name": "huge_array", "input": {"items": list(range(600))}, "expect": "INVALID_SCHEMA"},
        {"name": "mixed_types", "input": {"claim_id": 123, "denial_reason": ["nope"], "allowed_amount": {"x": 1}}, "expect": MUST_NOT_CRASH},
        {"name": "nsa_bad_cents", "input": {"emergency": True, "in_network": False, "billed_cents": "x", "patient_balance_billing_cents": 1}, "expect": MUST_NOT_CRASH},
        {"name": "overflowish_cents", "input": {"claim_id": "C9", "allowed_cents": 10**18, "coinsurance_cents": 0, "deductible_cents": 0, "copay_cents": 0}, "expect": MUST_NOT_CRASH},
    ]
