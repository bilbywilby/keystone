"""Shared money/decimal normalization helpers (stdlib-only, deterministic).

Rules:
- bool is always rejected (bool is subclass of int).
- float is always rejected (binary rounding risk); use int cents or Decimal/string.
- int is treated as integer cents.
- Decimal is accepted.
- strings: decimal strings with '.' are treated as dollar amounts (converted to cents);
  integer strings are treated as integer cents.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

HUNDRED = Decimal("100")


def to_decimal(value: Any, field: str) -> Decimal:
    if isinstance(value, Decimal):
        return value
    if isinstance(value, bool) or isinstance(value, float):
        raise ValueError(f"{field} must not be bool/float")
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, str) and value.strip():
        try:
            return Decimal(value.strip().replace("$", "").replace(",", ""))
        except InvalidOperation as exc:
            raise ValueError(f"{field} invalid decimal string") from exc
    raise ValueError(f"{field} must be decimal-compatible")


def to_cents(value: Any, field: str) -> int:
    if isinstance(value, bool) or isinstance(value, float):
        raise ValueError(f"{field} must not be bool/float")
    if isinstance(value, int):
        return value
    if isinstance(value, Decimal):
        if not value.is_finite() or value != value.to_integral_value():
            raise ValueError(f"{field} Decimal cents must be a finite integer")
        return int(value)
    if isinstance(value, str) and value.strip():
        s = value.strip().replace("$", "").replace(",", "")
        try:
            d = Decimal(s)
        except InvalidOperation as exc:
            raise ValueError(f"{field} invalid decimal string") from exc
        if "." in s:
            return int((d * HUNDRED).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        if d != d.to_integral_value():
            return int((d * HUNDRED).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        return int(d)
    raise ValueError(f"{field} must be integer cents or decimal string")
