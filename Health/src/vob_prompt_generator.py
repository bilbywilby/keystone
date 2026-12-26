"""Stdlib-only VoB verification prompt generator for UNVERIFIED_CONTRACT_TERM blockers.

Purpose:
  Consume validated blocker records and emit deterministic, PHI-free VoB call sheets
  grouped by (vob_prompt_key, artifact_type, term_domain).

Fail-closed:
  - validates blocker shape via unknowns_ledger.validate_blocker()
  - rejects malformed token/id/cents/index values
  - no silent zeroing; null exposure stays explicit
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import json
from typing import Any, Iterable, Mapping

try:
    from unknowns_ledger import validate_blocker
except Exception:  # pragma: no cover
    from .unknowns_ledger import validate_blocker  # type: ignore

_ARTIFACT_QUESTIONS: dict[str, str] = {
    "EOC": "Confirm exact Evidence of Coverage benefit rule, exclusions, and prior-authorization criteria for the cited lines.",
    "SBC": "Confirm Summary of Benefits and Coverage copay/coinsurance formula and out-of-network accrual rules.",
    "FORMULARY": "Confirm tier placement, step-therapy requirements, and NDC/HCPCS coverage status for the billed items.",
    "YTD_ACCUMULATOR": "Confirm verified year-to-date deductible and out-of-pocket maximum balances credited to date.",
    "PROVIDER_NETWORK_ROSTER": "Confirm network/participation status for rendering provider NPI and billing TIN on date of service.",
    "FEE_SCHEDULE": "Confirm allowed-amount basis (contracted fee schedule, MPFS/Medicare reference, or UCR benchmark).",
}

_DOMAIN_PROMPTS: dict[str, str] = {
    "COINSURANCE": "Request exact coinsurance %, deductible application, and any cap for this service category.",
    "COPAY": "Request exact copay amount, POS trigger, and whether copay counts toward deductible/OOP max.",
    "DEDUCTIBLE": "Request deductible remaining, cross-accumulation rules, and embedded/aggregate family structure.",
    "OOP_MAX": "Request out-of-pocket maximum remaining and pending-claim accumulator impact.",
    "FORMULARY_TIER": "Request formulary tier, PA/step-therapy/quantity-limit rules, and effective date.",
    "PRIOR_AUTH": "Request auth requirement, retro review window, and reference/appeal number.",
    "OUTPATIENT_CAP": "Request outpatient facility cap details and whether cap applies to this claim.",
    "IN_NETWORK_STATUS": "Request in-network status on DOS for NPI/TIN and any NSA/ancillary carve-outs.",
}


class VoBGeneratorError(ValueError):
    """Raised when input blockers violate invariants."""


@dataclass(frozen=True)
class VoBPromptSheet:
    prompt_id: str
    vob_prompt_key: str
    artifact_type: str
    term_domain: str
    rating_area: str
    blocking_severity: str
    fallback_policy_used: str
    claim_tokens: tuple[str, ...]
    blocker_ids: tuple[str, ...]
    impacted_line_indices: tuple[int, ...]
    total_known_exposure_cents: int
    has_null_exposure: bool
    questions: tuple[str, ...]
    readback_fields: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        known_dollars = str((Decimal(self.total_known_exposure_cents) / Decimal(100)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        return {
            "prompt_id": self.prompt_id,
            "vob_prompt_key": self.vob_prompt_key,
            "artifact_type": self.artifact_type,
            "term_domain": self.term_domain,
            "rating_area": self.rating_area,
            "blocking_severity": self.blocking_severity,
            "fallback_policy_used": self.fallback_policy_used,
            "claim_tokens": list(self.claim_tokens),
            "blocker_ids": list(self.blocker_ids),
            "impacted_line_indices": list(self.impacted_line_indices),
            "total_known_exposure_cents": self.total_known_exposure_cents,
            "total_known_exposure_usd": known_dollars,
            "has_null_exposure": self.has_null_exposure,
            "questions": list(self.questions),
            "readback_fields": list(self.readback_fields),
        }

    def render_text(self) -> str:
        known = (Decimal(self.total_known_exposure_cents) / Decimal(100)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        if self.has_null_exposure and self.total_known_exposure_cents == 0:
            exposure = "UNSPECIFIED"
        elif self.has_null_exposure:
            exposure = f"${known} + UNSPECIFIED"
        else:
            exposure = f"${known}"
        lines = [
            f"[{self.prompt_id}] key={self.vob_prompt_key} | artifact={self.artifact_type} | domain={self.term_domain}",
            f"  rating_area={self.rating_area} | severity={self.blocking_severity} | fallback={self.fallback_policy_used}",
            f"  claims={','.join(self.claim_tokens)} | blockers={','.join(self.blocker_ids)}",
            f"  lines={','.join(str(i) for i in self.impacted_line_indices) or 'none'} | exposure={exposure}",
            "  questions:",
        ]
        for q in self.questions:
            lines.append(f"    - {q}")
        lines.append("  required_readback: " + ", ".join(self.readback_fields))
        return "\n".join(lines)


def _compute_prompt_id(prompt_key: str, artifact_type: str, term_domain: str, rating_area: str, blocker_ids: tuple[str, ...]) -> str:
    payload = json.dumps({
        "vob_prompt_key": prompt_key, "artifact_type": artifact_type, "term_domain": term_domain,
        "rating_area": rating_area, "blocker_ids": list(blocker_ids),
    }, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return f"VOB-{hashlib.sha256(payload).hexdigest()[:16]}"


def build_vob_prompt_sheets(blockers: Iterable[Mapping[str, Any]], *, include_non_open: bool = False) -> list[VoBPromptSheet]:
    """Group unresolved UNVERIFIED_CONTRACT_TERM blockers into deterministic VoB call sheets."""
    buckets: dict[tuple[str, str, str, str], list[dict[str, Any]]] = {}
    for raw in blockers:
        if not isinstance(raw, Mapping):
            raise VoBGeneratorError("blocker entry must be a mapping")
        rec = dict(raw)
        errs = validate_blocker(rec)
        if errs:
            raise VoBGeneratorError("invalid blocker: " + ",".join(errs))
        if rec.get("resolution_status") != "OPEN" and not include_non_open:
            continue
        prompt_key = rec.get("vob_prompt_key") or f"FALLBACK:{rec['artifact_type']}:{rec['term_domain']}"
        bucket_key = (str(prompt_key), rec["artifact_type"], rec["term_domain"], rec["rating_area"])
        buckets.setdefault(bucket_key, []).append(rec)

    sheets: list[VoBPromptSheet] = []
    for (prompt_key, artifact_type, term_domain, rating_area), records in sorted(buckets.items()):
        claim_tokens = tuple(sorted({r["claim_token"] for r in records}))
        blocker_ids = tuple(sorted({r["blocker_id"] for r in records}))
        line_indices: set[int] = set()
        known_cents = 0
        has_null = False
        severities: list[str] = []
        fallbacks: list[str] = []
        for rec in records:
            cents = rec.get("estimated_exposure_cents")
            if cents is None:
                has_null = True
            else:
                known_cents += int(cents)
            for idx in rec.get("impacted_line_indices", []):
                line_indices.add(int(idx))
            severities.append(str(rec.get("blocking_severity", "")))
            fallbacks.append(str(rec.get("fallback_policy_used", "")))
        # HARD_BLOCK outranks SOFT_BLOCK
        severity = "HARD_BLOCK" if "HARD_BLOCK" in severities else (severities[0] if severities else "HARD_BLOCK")
        fallback = sorted(set(fallbacks))[0] if fallbacks else "NONE_NO_ZERO_DEFAULT"
        questions = [
            _ARTIFACT_QUESTIONS.get(artifact_type, f"Verify authoritative {artifact_type} contract provision."),
            _DOMAIN_PROMPTS.get(term_domain, f"Verify exact {term_domain} rule and effective dates."),
            f"Record reference number, representative/call ID, and timestamp against tokens {', '.join(claim_tokens)}.",
        ]
        readback_fields = ("reference_number", "effective_date_range", "verified_amount_or_pct", "accumulator_as_of_date", "rep_or_call_id")
        sheets.append(VoBPromptSheet(
            prompt_id=_compute_prompt_id(prompt_key, artifact_type, term_domain, rating_area, blocker_ids),
            vob_prompt_key=prompt_key,
            artifact_type=artifact_type,
            term_domain=term_domain,
            rating_area=rating_area,
            blocking_severity=severity,
            fallback_policy_used=fallback,
            claim_tokens=claim_tokens,
            blocker_ids=blocker_ids,
            impacted_line_indices=tuple(sorted(line_indices)),
            total_known_exposure_cents=known_cents,
            has_null_exposure=has_null,
            questions=tuple(questions),
            readback_fields=readback_fields,
        ))
    return sheets
