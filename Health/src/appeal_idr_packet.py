# ==============================================================================
# Health/src/appeal_idr_packet.py
# Appeal / IDR Evidence Packet renderer (zero-dependency, Python 3.12+)
# ------------------------------------------------------------------------------
# Purpose:
#   Renders Appeal and Independent Dispute Resolution (IDR) Evidence Packets
#   from audit findings + exhibits. Computes SHA-256 digests for referenced
#   exhibits and produces deterministic packet bytes suitable for sidecar hashing.
#
# Key pieces:
#   - Exhibit / Finding dataclasses (packet inputs)
#   - resolve_exhibit_digest(): guarded digest resolution (base_dir containment,
#     ".." rejection, symlink refusal, O_NOFOLLOW where available, S_ISREG check)
#   - render_appeal_idr_packet(): deterministic markdown packet renderer
#
# Security / integrity:
#   - Refuses symlinked or out-of-root exhibit paths ("Refusing..." errors)
#   - Streams file reads in chunks for SHA-256 (no full-file memory load)
#
# Run / verify:
#   python3 -m unittest Health.tests.test_appeal_idr_packet -v
#   python3 -m unittest Health.tests.test_resolve_exhibit_digest -v
# ==============================================================================
"""Zero-dependency Python 3.12 renderer for Appeal and IDR Evidence Packets."""

from __future__ import annotations

import hashlib
import json
import os
import stat as stat_module
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping, Sequence


@dataclass(frozen=True)
class Exhibit:
    """Metadata and optional file/bytes source for an evidence exhibit."""

    exhibit_id: str
    filename: str
    role: str
    mime_type: str
    redaction_status: str = "HMAC-SHA256 scrubbed"
    sha256_digest: str | None = None
    data: bytes | None = None
    path: Path | None = None

    def resolve_digest(self, base_dir: Path | None = None) -> str:
        """Compute or return a lowercase hex SHA-256 digest without mutating state."""
        return resolve_exhibit_digest(
            exhibit_id=self.exhibit_id,
            sha256_digest=self.sha256_digest,
            data=self.data,
            path=self.path,
            base_dir=base_dir,
        )


@dataclass(frozen=True)
class Finding:
    """Audit finding emitted by audit_engine.py."""

    finding_id: str
    severity: str  # Expected "HIGH" or "MEDIUM"
    rule_code: str
    title: str
    summary: str
    statute_citation: str = "N/A"
    denial_integrity_status: str = "PASS"
    payer_denial_text_redacted: str = "N/A"
    observed_value: str = "N/A"
    threshold_value: str = "N/A"
    variance_value: str = "N/A"
    rebuttal_narrative: str = ""
    benchmark_or_method: str = "N/A"
    consensus: Mapping[str, Any] = field(default_factory=dict)
    line_items: Sequence[Mapping[str, Any]] = field(default_factory=tuple)
    exhibit_ids: Sequence[str] = field(default_factory=tuple)
    required_action: str = "Review and attach supporting documentation"


def resolve_exhibit_digest(
    *,
    exhibit_id: str,
    sha256_digest: str | None = None,
    data: bytes | None = None,
    path: Path | None = None,
    base_dir: Path | None = None,
) -> str:
    """Resolve SHA-256 hex digest with pre-resolve symlink and root containment checks."""
    if sha256_digest:
        return sha256_digest.strip().lower()
    if data is not None:
        return hashlib.sha256(data).hexdigest()
    if path is None:
        raise ValueError(f"Exhibit {exhibit_id} has no digest, bytes, or path.")

    if base_dir is not None:
        root = base_dir.resolve(strict=True)
        candidate = path if path.is_absolute() else (root / path)
        try:
            rel_parts = candidate.relative_to(root).parts
        except ValueError as exc:
            raise ValueError(
                f"Exhibit path escapes base_dir root ({root}): {candidate}"
            ) from exc
        if ".." in rel_parts:
            raise ValueError(f"Refusing parent traversal in exhibit path: {path}")
        if candidate.is_symlink():
            raise ValueError(f"Refusing symlinked exhibit path: {candidate}")
        current = root
        for part in rel_parts:
            current = current / part
            if current.is_symlink():
                raise ValueError(f"Refusing access to symlinked exhibit:  {current}")
    else:
        candidate = path
        if candidate.is_symlink():
            raise ValueError(f"Refusing symlinked exhibit path: {candidate}")

    resolved = candidate.resolve(strict=True)

    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(resolved, flags)
    try:
        st = os.fstat(fd)
        if not stat_module.S_ISREG(st.st_mode):
            raise ValueError(f"Refusing non-regular exhibit file: {resolved}")
        hasher = hashlib.sha256()
        with os.fdopen(fd, "rb", closefd=False) as handle:
            for chunk in iter(lambda: handle.read(65536), b""):
                hasher.update(chunk)
        return hasher.hexdigest()
    finally:
        os.close(fd)


def _fmt_usd(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    whole, rem = divmod(abs(cents), 100)
    return f"{sign}{whole:,}.{rem:02d}"


def _escape_md_cell(value: Any) -> str:
    text = "" if value is None else str(value)
    return text.replace("|", "\\|").replace("\r", " ").replace("\n", " ").strip()


def _canonical_finding_digest(finding: Finding) -> str:
    payload = {
        "finding_id": finding.finding_id,
        "severity": finding.severity.upper(),
        "rule_code": finding.rule_code,
        "title": finding.title,
        "summary": finding.summary,
        "statute_citation": finding.statute_citation,
        "denial_integrity_status": finding.denial_integrity_status,
        "observed_value": finding.observed_value,
        "threshold_value": finding.threshold_value,
        "variance_value": finding.variance_value,
        "exhibit_ids": list(finding.exhibit_ids),
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def render_appeal_idr_packet(
    metadata: Mapping[str, Any],
    claim_summary: Mapping[str, Any],
    findings: Sequence[Finding],
    exhibits: Sequence[Exhibit],
    chronology: Sequence[Mapping[str, Any]] = (),
    *,
    base_dir: Path | None = None,
    allow_missing_rationale_override: bool = False,
) -> str:
    """Render a deterministic Appeal & IDR Evidence Packet from HIGH/MEDIUM findings.

    Filters findings to HIGH and MEDIUM severities, computes SHA-256 digests for
    every exhibit, enforces denial rationale integrity unless explicitly overridden,
    and embeds a SHA-256 packet manifest digest over the sorted exhibit digests
    and packet body.
    """
    filtered = [
        f for f in findings if str(f.severity).strip().upper() in {"HIGH", "MEDIUM"}
    ]
    if not filtered:
        raise ValueError("At least one HIGH or MEDIUM finding is required to render a packet.")

    high_findings = [f for f in filtered if f.severity.strip().upper() == "HIGH"]
    medium_findings = [f for f in filtered if f.severity.strip().upper() == "MEDIUM"]

    for finding in high_findings:
        status = finding.denial_integrity_status.strip().upper()
        if status == "MISSING_RATIONALE" and not allow_missing_rationale_override:
            raise ValueError(
                f"Blocking IDR export: finding {finding.finding_id} has MISSING_RATIONALE "
                "without allow_missing_rationale_override=True."
            )

    resolved_exhibits: list[tuple[Exhibit, str]] = []
    exhibit_lookup: dict[str, str] = {}
    for ex in sorted(exhibits, key=lambda item: item.exhibit_id):
        digest = ex.resolve_digest(base_dir=base_dir)
        resolved_exhibits.append((ex, digest))
        exhibit_lookup[ex.exhibit_id] = digest

    billed_cents = int(claim_summary.get("billed_cents", 0))
    allowed_cents = int(claim_summary.get("allowed_cents", 0))
    paid_cents = int(claim_summary.get("paid_cents", 0))
    qpa_cents = int(claim_summary.get("qpa_or_fmv_cents", 0))
    patient_resp_cents = int(claim_summary.get("patient_resp_cents", 0))
    disputed_delta_cents = int(
        claim_summary.get("disputed_delta_cents", max(0, billed_cents - allowed_cents))
    )

    lines: list[str] = [
        "# Appeal & IDR Evidence Packet",
        "",
        f"- **Packet ID:** `{_escape_md_cell(metadata.get('packet_id', 'UNSET'))}`",
        f"- **Generated (UTC):** `{_escape_md_cell(metadata.get('generated_utc', 'UNSET'))}`",
        (
            "- **Engine / Rule-Pack Version:** "
            f"`{_escape_md_cell(metadata.get('engine_version', 'dev'))}` / "
            f"`{_escape_md_cell(metadata.get('rule_pack_version', 'unversioned'))}`"
        ),
        f"- **Filing Track:** `{_escape_md_cell(metadata.get('filing_track', 'INTERNAL_APPEAL'))}`",
        (
            "- **Jurisdiction / Rating Area:** "
            f"`{_escape_md_cell(metadata.get('jurisdiction', 'PA'))}` / "
            f"`{_escape_md_cell(metadata.get('rating_area', 'UNSPECIFIED'))}`"
        ),
        (
            "- **Claim Fingerprint (SHA-256):** "
            f"`{_escape_md_cell(metadata.get('claim_fingerprint_sha256', 'UNSET'))}`"
        ),
        (
            "- **Sanitized Patient / Subscriber Token (HMAC-SHA256):** "
            f"`{_escape_md_cell(metadata.get('patient_token_hmac', 'UNSET'))}`"
        ),
        (
            "- **Payer / Plan ID:** "
            f"`{_escape_md_cell(metadata.get('payer_id', 'UNSET'))}` "
            f"(`{_escape_md_cell(metadata.get('plan_type', 'COMMERCIAL'))}`)"
        ),
        (
            "- **Statutory Deadline / Filing Window:** "
            f"`{_escape_md_cell(metadata.get('deadline_date', 'UNSET'))}` "
            f"(`{_escape_md_cell(metadata.get('days_remaining', 'N/A'))}` days remaining)"
        ),
        "- **Packet Manifest Digest (SHA-256):** `{{PACKET_MANIFEST_SHA256}}`",
        "",
        "---",
        "",
        "## 1. Executive Summary & Relief Requested",
        "",
        (
            f"- **Date(s) of Service:** `{_escape_md_cell(claim_summary.get('dos_start', ''))}` "
            f"to `{_escape_md_cell(claim_summary.get('dos_end', ''))}`"
        ),
        (
            "- **Place of Service / Network Status:** "
            f"`{_escape_md_cell(claim_summary.get('pos_code', ''))}` / "
            f"`{_escape_md_cell(claim_summary.get('network_status', ''))}`"
        ),
        f"- **Total Billed:** `{billed_cents}` cents (`${_fmt_usd(billed_cents)}`)",
        (
            f"- **Plan Allowed / Paid:** `{allowed_cents}` cents / "
            f"`{paid_cents}` cents"
        ),
        (
            "- **Qualifying Payment Amount (QPA) / FMV Reference:** "
            f"`{qpa_cents}` cents "
            f"(`{_escape_md_cell(claim_summary.get('benchmark_source', 'N/A'))}`)"
        ),
        (
            f"- **Patient Responsibility Asserted:** `{patient_resp_cents}` cents "
            f"(`${_fmt_usd(patient_resp_cents)}`)"
        ),
        (
            f"- **Target Disputed Delta:** `{disputed_delta_cents}` cents "
            f"(`${_fmt_usd(disputed_delta_cents)}`)"
        ),
        (
            "- **Requested Remedy:** "
            f"`{_escape_md_cell(claim_summary.get('requested_remedy', 'Re-adjudicate claim'))}`"
        ),
        "",
        "---",
        "",
        "## 2. Finding-to-Evidence Routing Matrix (`[HIGH]` & `[MEDIUM]`)",
        "",
        "| Finding ID | Severity | Rule / Statute Code | Trigger Summary | Primary Exhibit IDs | Required Filing Action |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]

    for finding in filtered:
        sev = finding.severity.strip().upper()
        ex_refs = ", ".join(f"`{_escape_md_cell(eid)}`" for eid in finding.exhibit_ids) or "None"
        lines.append(
            f"| `{_escape_md_cell(finding.finding_id)}` "
            f"| `[{sev}]` "
            f"| `{_escape_md_cell(finding.rule_code)}` "
            f"| {_escape_md_cell(finding.summary)} "
            f"| {ex_refs} "
            f"| {_escape_md_cell(finding.required_action)} |"
        )

    lines.extend(["", "---", "", "## 3. `[HIGH]` Severity Findings — Statutory & Hard-Cap Evidence", ""])
    if not high_findings:
        lines.append("_No `[HIGH]` severity findings triggered._")
    else:
        for idx, finding in enumerate(high_findings, start=1):
            ex_summary = (
                ", ".join(
                    f"`{eid}` (`{exhibit_lookup.get(eid, 'UNRESOLVED')[:12]}…`)"
                    for eid in finding.exhibit_ids
                )
                or "None"
            )
            lines.extend([
                f"### 3.{idx} `{_escape_md_cell(finding.finding_id)}` — {_escape_md_cell(finding.title)}",
                "",
                f"- **Finding Digest (SHA-256):** `{_canonical_finding_digest(finding)}`",
                f"- **Statute / Regulation:** `{_escape_md_cell(finding.statute_citation)}`",
                f"- **Denial Integrity Gate:** `{_escape_md_cell(finding.denial_integrity_status)}`",
                f"- **Payer / Collector Statement:** `{_escape_md_cell(finding.payer_denial_text_redacted)}`",
                "- **Audit Computation:**",
                f"  - Observed Value: `{_escape_md_cell(finding.observed_value)}`",
                f"  - Statutory Ceiling / Threshold: `{_escape_md_cell(finding.threshold_value)}`",
                f"  - Variance: `{_escape_md_cell(finding.variance_value)}`",
                "- **Rebuttal Argument:**",
                f"  {_escape_md_cell(finding.rebuttal_narrative) or 'Pending analyst narrative.'}",
                f"- **Attached Exhibits:** {ex_summary}",
                "",
            ])

    lines.extend(["---", "", "## 4. `[MEDIUM]` Severity Findings — Valuation, Coding & Integrity Evidence", ""])
    if not medium_findings:
        lines.append("_No `[MEDIUM]` severity findings triggered._")
    else:
        for idx, finding in enumerate(medium_findings, start=1):
            mad = _escape_md_cell(finding.consensus.get("mad", "N/A"))
            iqr = _escape_md_cell(finding.consensus.get("iqr", "N/A"))
            pct = _escape_md_cell(finding.consensus.get("percentile", "N/A"))
            agree = _escape_md_cell(finding.consensus.get("agreement_count", "0"))
            lines.extend([
                f"### 4.{idx} `{_escape_md_cell(finding.finding_id)}` — {_escape_md_cell(finding.title)}",
                "",
                f"- **Finding Digest (SHA-256):** `{_canonical_finding_digest(finding)}`",
                f"- **Benchmark / Method:** `{_escape_md_cell(finding.benchmark_or_method)}`",
                f"- **Consensus Telemetry:** MAD=`{mad}`, IQR=`{iqr}`, Percentile=`{pct}` (Agreement: `{agree}`/3)",
                "- **Line-Item Delta Table:**",
                "",
                "| Line # | CPT/HCPCS | Modifiers | Units | Billed (¢) | Benchmark (¢) | Delta (¢) | Exhibit Ref |",
                "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
            ])
            if finding.line_items:
                for row in finding.line_items:
                    lines.append(
                        f"| `{_escape_md_cell(row.get('line', ''))}` "
                        f"| `{_escape_md_cell(row.get('code', ''))}` "
                        f"| `{_escape_md_cell(row.get('modifiers', ''))}` "
                        f"| `{_escape_md_cell(row.get('units', 1))}` "
                        f"| `{_escape_md_cell(row.get('billed_cents', 0))}` "
                        f"| `{_escape_md_cell(row.get('benchmark_cents', 0))}` "
                        f"| `{_escape_md_cell(row.get('delta_cents', 0))}` "
                        f"| `{_escape_md_cell(row.get('exhibit_ref', ''))}` |"
                    )
            else:
                lines.append("| — | — | — | — | — | — | — | — |")
            lines.extend([
                "",
                "- **Rebuttal / Coding Position:**",
                f"  {_escape_md_cell(finding.rebuttal_narrative) or 'Pending coding review.'}",
                "",
            ])

    lines.extend([
        "",
        "---",
        "",
        "## 5. Chronology & SOL / ECA Toll Ledger",
        "",
        "| Date (`YYYY-MM-DD`) | Event Type | Actor | Reference / Notice ID | Impact on SOL / ECA Window | Source Exhibit |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ])
    for event in chronology:
        lines.append(
            f"| `{_escape_md_cell(event.get('date', ''))}` "
            f"| {_escape_md_cell(event.get('event_type', ''))} "
            f"| `{_escape_md_cell(event.get('actor', ''))}` "
            f"| `{_escape_md_cell(event.get('ref_id', ''))}` "
            f"| {_escape_md_cell(event.get('impact', ''))} "
            f"| `{_escape_md_cell(event.get('exhibit_ref', ''))}` |"
        )

    lines.extend([
        "",
        "---",
        "",
        "## 6. Exhibit Index & Integrity Manifest",
        "",
        "| Exhibit ID | Artifact Filename | Role | MIME / Format | SHA-256 Digest | Redaction / Scrub Status |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ])
    for ex, digest in resolved_exhibits:
        lines.append(
            f"| `{_escape_md_cell(ex.exhibit_id)}` "
            f"| `{_escape_md_cell(ex.filename)}` "
            f"| {_escape_md_cell(ex.role)} "
            f"| `{_escape_md_cell(ex.mime_type)}` "
            f"| `{digest}` "
            f"| {_escape_md_cell(ex.redaction_status)} |"
        )

    lines.extend([
        "",
        "---",
        "",
        "## 7. Attestation, Submission Receipt & Next Actions",
        "",
        f"- **Prepared By (Role / Handle):** `{_escape_md_cell(metadata.get('preparer_id', 'bilbywilby'))}`",
        (
            "- **Submission Channel & Portal ID:** "
            f"`{_escape_md_cell(metadata.get('channel', 'PENDING'))}` / "
            f"`{_escape_md_cell(metadata.get('tracking_id', 'PENDING'))}`"
        ),
        "- **Hold / Escalation Triggers:**",
        f"  - If no acknowledgment within `{_escape_md_cell(metadata.get('ack_sla_days', 15))}` days: escalate to `{_escape_md_cell(metadata.get('regulator_contact', 'PA Insurance Department'))}`.",
        "  - If active ECA continues during pending FAP/IDR: log `501R_ECA_BREACH` and attach timestamped notice proof.",
    ])

    rendered = "\n".join(lines) + "\n"

    manifest_hasher = hashlib.sha256()
    for ex_id, digest in sorted((ex.exhibit_id, d) for ex, d in resolved_exhibits):
        manifest_hasher.update(f"{ex_id}:{digest}\n".encode("utf-8"))
    manifest_hasher.update(rendered.replace("{{PACKET_MANIFEST_SHA256}}", "").encode("utf-8"))
    manifest_digest = manifest_hasher.hexdigest()

    return rendered.replace("{{PACKET_MANIFEST_SHA256}}", manifest_digest)


# Integration Notes
# * Filters severities cleanly: Drops [LOW] and [INFO] findings before rendering tables and sections, while raising ValueError if no [HIGH] or [MEDIUM] findings exist.
# * Symlink & digest safety: Exhibit.resolve_digest() streams files in 64 KiB blocks and refuses symlinked paths before hashing.
# * Deterministic manifest: Computes PACKET_MANIFEST_SHA256 over sorted exhibit_id:digest pairs plus the rendered Markdown (with the placeholder stripped), so re-hashing the output reproduces the exact manifest digest.
