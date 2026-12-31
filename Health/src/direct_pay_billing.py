#!/usr/bin/env python3
"""Direct-pay hospital bill audit and neutral dispute-draft generator."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Mapping, Sequence

DEFAULT_VARIANCE_PCT = 10.0
PLACEHOLDER = re.compile(r"^(?:n/?a|none|unknown|pending|other|tbd|misc(?:ellaneous)?|\s*)$", re.I)


class DirectPayError(ValueError):
    """Raised for invalid or unsafe direct-pay audit inputs."""


@dataclass(frozen=True)
class BenchmarkSource:
    source_id: str
    source_name: str
    source_url: str
    capture_sha256: str
    effective_start: str
    effective_end: str | None = None

    def validate(self) -> None:
        if not re.fullmatch(r"[A-Z0-9][A-Z0-9._/-]{1,63}", self.source_id, re.I):
            raise DirectPayError("source_id must be compact and 2-64 characters")
        if not self.source_name.strip():
            raise DirectPayError("source_name is required")
        if not self.source_url.startswith(("https://", "http://")):
            raise DirectPayError("source_url must use http or https")
        if not re.fullmatch(r"[0-9a-fA-F]{64}", self.capture_sha256):
            raise DirectPayError("capture_sha256 must contain exactly 64 hex characters")
        date.fromisoformat(self.effective_start)
        if self.effective_end:
            date.fromisoformat(self.effective_end)


@dataclass(frozen=True)
class BillLine:
    line_id: str
    service_date: str
    hospital_id: str
    cpt_hcpcs: str
    modifier: str
    description: str
    units: int
    billed_cents: int
    quantity: int = 1

    def validate(self) -> None:
        date.fromisoformat(self.service_date)
        if not self.line_id.strip():
            raise DirectPayError("line_id is required")
        code = self.cpt_hcpcs.strip()
        if not code or PLACEHOLDER.fullmatch(code):
            raise DirectPayError("cpt_hcpcs is required and cannot be a placeholder")
        if self.units < 1 or self.quantity < 1:
            raise DirectPayError("units and quantity must be positive integers")
        if self.billed_cents < 0:
            raise DirectPayError("billed_cents cannot be negative")


@dataclass(frozen=True)
class BenchmarkPrice:
    source: BenchmarkSource
    hospital_id: str
    cpt_hcpcs: str
    modifier: str
    reference_cents: int
    context: str

    def validate(self) -> None:
        self.source.validate()
        if not self.hospital_id.strip() or not self.cpt_hcpcs.strip():
            raise DirectPayError("hospital_id and cpt_hcpcs are required")
        if self.reference_cents < 0:
            raise DirectPayError("reference_cents cannot be negative")
        if not self.context.strip():
            raise DirectPayError("benchmark context is required")


@dataclass(frozen=True)
class VarianceFinding:
    line_id: str
    cpt_hcpcs: str
    billed_cents: int
    reference_cents: int
    threshold_cents: int
    excess_cents: int
    variance_pct: float
    source_id: str
    status: str


def benchmark_applies(source: BenchmarkSource, service_date: str) -> bool:
    service = date.fromisoformat(service_date)
    start = date.fromisoformat(source.effective_start)
    if service < start:
        return False
    if source.effective_end:
        return service <= date.fromisoformat(source.effective_end)
    return True


def find_line_variance(line: BillLine, benchmarks: Sequence[BenchmarkPrice], *, variance_pct: float = DEFAULT_VARIANCE_PCT) -> VarianceFinding:
    line.validate()
    if not 0.0 <= variance_pct <= 500.0:
        raise DirectPayError("variance_pct must be between 0 and 500")

    matches = []
    for benchmark in benchmarks:
        benchmark.validate()
        if (
            benchmark.hospital_id == line.hospital_id
            and benchmark.cpt_hcpcs.upper() == line.cpt_hcpcs.upper()
            and benchmark.modifier.upper() == line.modifier.upper()
            and benchmark_applies(benchmark.source, line.service_date)
        ):
            matches.append(benchmark)

    if not matches:
        return VarianceFinding(line.line_id, line.cpt_hcpcs, line.billed_cents, 0, 0, 0, 0.0, "", "NO_MATCH")

    values = sorted({item.reference_cents for item in matches})
    count = len(values)
    if count % 2:
        reference_cents = values[count // 2]
    else:
        lower = values[count // 2 - 1]
        upper = values[count // 2]
        reference_cents = (lower + upper + 1) // 2
    threshold_cents = int(reference_cents * (1.0 + variance_pct / 100.0) + 0.5)
    excess_cents = max(0, line.billed_cents - threshold_cents)
    actual_pct = ((line.billed_cents - reference_cents) / reference_cents * 100.0) if reference_cents else 0.0
    source_ids = sorted({item.source.source_id for item in matches})
    status = "REVIEW_VARIANCE" if excess_cents > 0 else "WITHIN_BENCHMARK"
    return VarianceFinding(
        line.line_id, line.cpt_hcpcs, line.billed_cents, reference_cents,
        threshold_cents, excess_cents, round(actual_pct, 2), ",".join(source_ids), status,
    )


def compile_direct_pay_dispute(patient_name: str, account_number: str, hospital_name: str, bill_date: str, findings: Sequence[VarianceFinding]) -> str:
    """Build a neutral, reviewable billing dispute draft. Not legal advice."""
    if not patient_name.strip() or not account_number.strip() or not hospital_name.strip():
        raise DirectPayError("patient_name, account_number, and hospital_name are required")
    date.fromisoformat(bill_date)

    rows = []
    for finding in findings:
        if finding.status == "REVIEW_VARIANCE":
            rows.append(
                f"- Line {finding.line_id} ({finding.cpt_hcpcs}): billed ${finding.billed_cents / 100:.2f}; "
                f"captured reference ${finding.reference_cents / 100:.2f}; "
                f"+{finding.variance_pct:.2f}% variance; requested review of ${finding.excess_cents / 100:.2f} above the {DEFAULT_VARIANCE_PCT:.0f}% threshold."
            )
    if not rows:
        rows.append("- No line reached the configured +10% review threshold; the bill should still be checked for duplicate, coding, and documentation errors.")

    return "\n".join([
        "BILLING ACCOUNT REVIEW REQUEST", "",
        f"Account: {account_number}", f"Patient: {patient_name}", f"Hospital: {hospital_name}", f"Bill date: {bill_date}", "",
        "Dear Billing Department:", "",
        "I am requesting a line-item review of the attached bill. Please compare the charges with the applicable CPT/HCPCS code, modifier, units, date of service, and public or posted reference price capture identified below.", "",
        *rows, "",
        "Please do not treat this request as a waiver or admission. Please provide:",
        "1. the itemized bill and CPT/HCPCS coding basis;",
        "2. an explanation of any difference from the reference price;",
        "3. the applicable financial-assistance or charity-care application and decision;",
        "4. a corrected statement or written denial of each disputed line; and",
        "5. confirmation of any payment hold while this review is pending.", "",
        "This is an evidence-based request for clarification and review, not a legal conclusion that a reference price controls the amount owed.", "",
        "Sincerely,", patient_name,
    ]) + "\n"


def direct_pay_packet_fingerprint(payload: Mapping[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def audit_payload(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Audit direct-pay JSON and return PII-minimized findings."""
    patient = payload.get("patient") if isinstance(payload.get("patient"), Mapping) else {}
    bill = payload.get("bill") if isinstance(payload.get("bill"), Mapping) else {}
    sources_payload = payload.get("sources") if isinstance(payload.get("sources"), list) else []
    lines_payload = payload.get("lines") if isinstance(payload.get("lines"), list) else []

    sources: dict[str, BenchmarkSource] = {}
    for item in sources_payload:
        if not isinstance(item, Mapping):
            raise DirectPayError("each source must be a JSON object")
        source = BenchmarkSource(
            source_id=str(item["source_id"]), source_name=str(item["source_name"]),
            source_url=str(item["source_url"]), capture_sha256=str(item["capture_sha256"]),
            effective_start=str(item["effective_start"]), effective_end=item.get("effective_end"),
        )
        source.validate()
        sources[source.source_id] = source

    benchmarks: list[BenchmarkPrice] = []
    for item in payload.get("benchmarks") or []:
        if not isinstance(item, Mapping):
            raise DirectPayError("each benchmark must be a JSON object")
        source = sources.get(str(item["source_id"]))
        if source is None:
            raise DirectPayError("benchmark references an unknown source_id")
        benchmark = BenchmarkPrice(
            source=source, hospital_id=str(item["hospital_id"]), cpt_hcpcs=str(item["cpt_hcpcs"]),
            modifier=str(item.get("modifier", "")), reference_cents=int(item["reference_cents"]),
            context=str(item["context"]),
        )
        benchmark.validate()
        benchmarks.append(benchmark)

    findings: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in lines_payload:
        if not isinstance(item, Mapping):
            raise DirectPayError("each line must be a JSON object")
        line = BillLine(
            line_id=str(item["line_id"]), service_date=str(item["service_date"]),
            hospital_id=str(item["hospital_id"]), cpt_hcpcs=str(item["cpt_hcpcs"]),
            modifier=str(item.get("modifier", "")), description=str(item.get("description", "")),
            units=int(item.get("units", 1)), quantity=int(item.get("quantity", 1)),
            billed_cents=int(item["billed_cents"]),
        )
        finding = find_line_variance(line, benchmarks, variance_pct=float(payload.get("variance_pct", 10.0)))
        key = "|".join([finding.line_id, finding.cpt_hcpcs, str(finding.billed_cents), finding.source_id])
        if key not in seen:
            seen.add(key)
            findings.append(finding.__dict__)

    return {
        "schema_version": "direct-pay-billing/1.0",
        "account_token": str(patient.get("account_token", "")),
        "hospital_id": str(bill.get("hospital_id", "")),
        "packet_fingerprint": direct_pay_packet_fingerprint(payload),
        "variance_pct": float(payload.get("variance_pct", 10.0)),
        "findings": findings,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="direct-pay-billing", description="Audit direct-pay hospital itemized bills")
    parser.add_argument("payload", help="JSON intake payload")
    parser.add_argument("--draft", action="store_true", help="Print a local neutral dispute draft")
    args = parser.parse_args(argv)
    try:
        payload = json.loads(Path(args.payload).read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise DirectPayError("payload root must be a JSON object")
        receipt = audit_payload(payload)
        print(json.dumps(receipt, sort_keys=True, separators=(",", ":")))
        if args.draft:
            bill = payload.get("bill") if isinstance(payload.get("bill"), Mapping) else {}
            patient = payload.get("patient") if isinstance(payload.get("patient"), Mapping) else {}
            findings = [VarianceFinding(**item) for item in receipt["findings"]]
            print("\n" + compile_direct_pay_dispute(
                str(patient.get("name", "Account Holder")),
                str(patient.get("account_number", bill.get("account_number", "UNSET"))),
                str(bill.get("hospital_name", "Hospital Billing Department")),
                str(bill.get("bill_date", date.today().isoformat())), findings,
            ))
        return 0
    except (DirectPayError, KeyError, TypeError, ValueError, json.JSONDecodeError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
