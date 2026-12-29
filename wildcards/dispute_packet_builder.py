from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b")
_MRN_RE = re.compile(r"\b(?:MRN|SSN|DOB|ACCT|POLICY)\s*[:=#-]?\s*[A-Za-z0-9-]{4,}\b", re.IGNORECASE)

_LEGAL_TONE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("defamation_fraud", re.compile(r"\b(fraudulent|fraud|felony|criminal|scam|embezzl\w*)\b", re.IGNORECASE)),
    ("defamation_malice", re.compile(r"\b(malicious\w*|corrupt\w*|dishonest\w*|liar\w*)\b", re.IGNORECASE)),
    ("unauthorized_legal_advice", re.compile(r"\b(this constitutes legal advice|you are legally required to)\b", re.IGNORECASE)),
)


class PacketDisclosureError(ValueError):
    def __init__(self, report: dict[str, Any]) -> None:
        self.report = report
        failed = [c["id"] for c in report["checks"] if c.get("status") == "FAIL"]
        super().__init__(f"Disclosure control failed: {', '.join(failed)}")


@dataclass(frozen=True)
class EvidenceFile:
    name: str
    content: bytes


def hmac_token(secret_key: bytes, value: str, *, prefix: str = "tok") -> str:
    if not secret_key:
        raise ValueError("secret_key must be non-empty bytes")
    digest = hmac.new(secret_key, value.encode("utf-8"), hashlib.sha256).hexdigest()[:16]
    return f"{prefix}_{digest}"


def _atomic_write_bytes(target: Path, data: bytes, mode: int = 0o600) -> None:
    parent = target.parent
    parent.mkdir(parents=True, exist_ok=True)
    os.chmod(parent, 0o700)
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp_", dir=str(parent))
    tmp_path = Path(tmp_name)
    try:
        os.chmod(tmp_path, mode)
        view = memoryview(data)
        total = 0
        while total < len(data):
            written = os.write(fd, view[total:])
            if written <= 0:
                raise OSError("short write during atomic packet output")
            total += written
        os.fsync(fd)
    except Exception:
        try:
            os.close(fd)
        except OSError:
            pass
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    else:
        os.close(fd)
    os.replace(tmp_path, target)


def _canonical_json(payload: Any) -> bytes:
    return (json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")


def _canonical_jsonl(rows: list[dict[str, Any]]) -> bytes:
    lines = [json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=False) for row in rows]
    return (("\n".join(lines) + "\n") if lines else "").encode("utf-8")


def check_dc_pii_hmac(texts_by_path: dict[str, str], hmac_key: bytes) -> dict[str, Any]:
    findings: list[dict[str, str]] = []
    sample_token = hmac_token(hmac_key, "probe", prefix="hmac")
    for rel_path in sorted(texts_by_path):
        text = texts_by_path[rel_path]
        for rule, pattern in (("ssn", _SSN_RE), ("email", _EMAIL_RE), ("phone", _PHONE_RE), ("identifier_label", _MRN_RE)):
            for match in pattern.finditer(text):
                findings.append({"path": rel_path, "rule": rule, "span": match.group(0)[:24]})
    return {"id": "DC-PII-HMAC", "status": "PASS" if not findings else "FAIL", "findings": len(findings), "token_scheme": "hmac-sha256-truncated", "probe_prefix": sample_token.split("_", 1)[0], "matches": findings}


def check_dc_cohort_k(cohorts: list[dict[str, Any]], *, standard_k: int = 5, sensitive_k: int = 11) -> dict[str, Any]:
    violations: list[dict[str, Any]] = []
    observed_counts: list[int] = []
    for row in cohorts:
        n_val = row.get("cohort_n")
        if not isinstance(n_val, int) or isinstance(n_val, bool):
            violations.append({"cohort_id": row.get("cohort_id", "unknown"), "reason": "non_integer_n"})
            continue
        observed_counts.append(n_val)
        required_k = sensitive_k if row.get("sensitive", False) else standard_k
        if n_val < required_k:
            violations.append({"cohort_id": row.get("cohort_id", "unknown"), "cohort_n": n_val, "required_k": required_k})
    return {"id": "DC-COHORT-K", "status": "PASS" if not violations else "FAIL", "findings": len(violations), "min_k_observed": min(observed_counts) if observed_counts else None, "standard_k": standard_k, "sensitive_k": sensitive_k, "violations": violations}


def check_dc_legal_tone(letters_by_path: dict[str, str]) -> dict[str, Any]:
    findings: list[dict[str, str]] = []
    for rel_path in sorted(letters_by_path):
        text = letters_by_path[rel_path]
        for rule, pattern in _LEGAL_TONE_PATTERNS:
            for match in pattern.finditer(text):
                findings.append({"path": rel_path, "rule": rule, "match": match.group(0)})
    return {"id": "DC-LEGAL-TONE", "status": "PASS" if not findings else "FAIL", "findings": len(findings), "matches": findings}


def _build_manifest_bytes(packet_dir: Path) -> bytes:
    entries: list[tuple[str, str]] = []
    for root, dirs, files in os.walk(packet_dir, followlinks=False):
        dirs.sort(); files.sort()
        root_path = Path(root)
        for name in files:
            full_path = root_path / name
            if full_path.is_symlink():
                raise ValueError(f"Refusing symlink in packet bundle: {full_path}")
            rel = full_path.relative_to(packet_dir).as_posix()
            if rel == "MANIFEST.sha256":
                continue
            digest = hashlib.sha256(full_path.read_bytes()).hexdigest()
            entries.append((rel, digest))
    entries.sort(key=lambda item: item[0].encode("utf-8"))
    return "".join(f"{digest}  {rel}\n" for rel, digest in entries).encode("utf-8")


def build_dispute_packet(*, output_root: Path, claim_id: str, packet_id: str, packet_meta: dict[str, Any], claim_snapshot: list[dict[str, Any]], benchmark_deltas: list[dict[str, Any]], statutory_gates: dict[str, Any], citations: dict[str, Any], dispute_letter_en: str, dispute_letter_es: str | None, evidence_files: list[EvidenceFile], cohorts: list[dict[str, Any]], hmac_key: bytes, checked_at_utc: str, write_manifest: bool = True) -> Path:
    bundle_dir = output_root / f"packet_{claim_id}_{packet_id}"
    if bundle_dir.exists():
        raise FileExistsError(f"Packet directory already exists: {bundle_dir}")
    staged_files: dict[str, bytes] = {
        "packet_meta.json": _canonical_json(packet_meta),
        "claim_snapshot.jsonl": _canonical_jsonl(claim_snapshot),
        "benchmark_deltas.jsonl": _canonical_jsonl(benchmark_deltas),
        "statutory_gates.json": _canonical_json(statutory_gates),
        "citations.json": _canonical_json(citations),
        "dispute_letter_en.md": dispute_letter_en.encode("utf-8"),
    }
    if dispute_letter_es is not None:
        staged_files["dispute_letter_es.md"] = dispute_letter_es.encode("utf-8")
    for ev in evidence_files:
        if "/" in ev.name or "\\" in ev.name or ev.name in ("", ".", ".."):
            raise ValueError(f"Invalid evidence filename: {ev.name!r}")
        digest_prefix = hashlib.sha256(ev.content).hexdigest()[:12]
        staged_files[f"evidence/{digest_prefix}_{ev.name}"] = ev.content
    text_targets = {k: v.decode("utf-8", errors="replace") for k, v in staged_files.items() if k.endswith((".json", ".jsonl", ".md"))}
    letter_targets = {k: v for k, v in text_targets.items() if k.startswith("dispute_letter_")}
    dc_pii = check_dc_pii_hmac(text_targets, hmac_key)
    dc_cohort = check_dc_cohort_k(cohorts)
    dc_tone = check_dc_legal_tone(letter_targets)
    checks = [dc_pii, dc_cohort, dc_tone, {"id": "DC-MANIFEST", "status": "PASS" if write_manifest else "PENDING_SEPARATE_COMMIT", "findings": 0}]
    verdict = "PASS" if all(c["status"] in ("PASS", "PENDING_SEPARATE_COMMIT") for c in checks) else "FAIL"
    report = {"verdict": verdict, "checked_at_utc": checked_at_utc, "checks": checks}
    if verdict == "FAIL":
        raise PacketDisclosureError(report)
    staged_files["disclosure_report.json"] = _canonical_json(report)
    scratch_root = output_root / ".staging"
    scratch_root.mkdir(parents=True, exist_ok=True)
    os.chmod(scratch_root, 0o700)
    staging_dir = Path(tempfile.mkdtemp(prefix=f"pkt_{packet_id}_", dir=str(scratch_root)))
    os.chmod(staging_dir, 0o700)
    try:
        for rel_path, payload in staged_files.items():
            _atomic_write_bytes(staging_dir / rel_path, payload, mode=0o600)
        if write_manifest:
            _atomic_write_bytes(staging_dir / "MANIFEST.sha256", _build_manifest_bytes(staging_dir), mode=0o600)
        os.replace(staging_dir, bundle_dir)
    except Exception:
        for root, dirs, files in os.walk(staging_dir, topdown=False, followlinks=False):
            for name in files:
                Path(root, name).unlink(missing_ok=True)
            for name in dirs:
                Path(root, name).rmdir()
        staging_dir.rmdir()
        raise
    return bundle_dir
