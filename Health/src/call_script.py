"""Deterministic payer/provider call script selector (stdlib-only).

Purpose: give a plain-English phone script/checklist for common denial scenarios.
Use case: Peepaw calls insurer and needs what to ask + what to write down.
"""
from __future__ import annotations

SCRIPTS = {
    "CO-16": ["Request exact missing field/document.", "Ask for resubmission window.", "Record call ref #, name, date."],
    "NSA": ["Request QPA disclosure in writing.", "Confirm out-of-network cost-share cap.", "Record call ref #, name, date."],
    "CO-197": ["Ask why prior auth was required/missing.", "Ask if retro auth or appeal is possible.", "Record call ref #, name, date."],
}

def script_for(code: str) -> list[str]:
    return list(SCRIPTS.get(code, ["Confirm claim/control number.", "Request written denial basis.", "Record call ref #, name, date."]))
