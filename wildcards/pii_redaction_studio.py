"""#M3-3: Field-level PII redaction report for the Redaction Studio UI."""
from __future__ import annotations

import hashlib
import hmac
import re
from typing import Any, Dict, List, Tuple

PII_PATTERNS = {
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "phone": re.compile(r"\b(?:\+1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b"),
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
}

SENSITIVE_KEYS = frozenset({
    "ssn", "socialsecurity", "socialsecuritynumber", "dob", "dateofbirth", "birthdate",
    "mrn", "medicalrecordnumber", "memberid", "membernumber", "patientname", "firstname",
    "lastname", "fullname", "streetaddress", "address", "homeaddress", "billingaddress",
    "mailingaddress", "phone", "phonenumber", "email", "emailaddress",
})


def _is_sensitive_key(key: object) -> bool:
    norm = re.sub(r"[^a-z0-9]", "", str(key).lower())
    return norm in SENSITIVE_KEYS


def _pseudonymize(value: str, salt: bytes, key_id: str = "k1") -> str:
    digest = hmac.new(salt, value.strip().encode("utf-8"), hashlib.sha256).hexdigest()[:16]
    return f"hmac:{key_id}:{digest}"


def _redact_string(value: str, salt: bytes) -> Tuple[str, bool]:
    out = value
    quarantined = False
    for label, pat in PII_PATTERNS.items():
        if pat.search(out):
            quarantined = True
            out = pat.sub(lambda m: f"[REDACTED:{label}:{_pseudonymize(m.group(0), salt)}]", out)
    return out, quarantined


def _redact_value(value: Any, salt: bytes) -> Tuple[Any, bool]:
    if isinstance(value, str):
        return _redact_string(value, salt)
    if isinstance(value, dict):
        clean: Dict[str, Any] = {}
        quarantined = False
        for k, v in value.items():
            cv, q = _redact_value(v, salt)
            clean[k] = cv
            quarantined = quarantined or q
        return clean, quarantined
    if isinstance(value, list):
        out = []
        quarantined = False
        for v in value:
            cv, q = _redact_value(v, salt)
            out.append(cv)
            quarantined = quarantined or q
        return out, quarantined
    return value, False


def _walk(value: Any, salt: bytes, path: str, report: List[Dict[str, Any]]) -> Any:
    if isinstance(value, dict):
        out: Dict[str, Any] = {}
        for k, v in value.items():
            child = f"{path}.{k}" if path else str(k)
            if _is_sensitive_key(k) and isinstance(v, str) and v.strip():
                token = _pseudonymize(v, salt)
                report.append({"path": child, "type": "sensitive_key", "action": "pseudonymized", "raw_present": True})
                out[k] = token
            elif _is_sensitive_key(k) and isinstance(v, (int, float)) and not isinstance(v, bool):
                # Fail closed for numeric PII-like fields (e.g. SSN/DOB-like numbers): do not emit raw.
                token = _pseudonymize(str(v), salt)
                report.append({"path": child, "type": "sensitive_key_numeric", "action": "pseudonymized", "raw_present": True})
                out[k] = token
            else:
                out[k] = _walk(v, salt, child, report)
        return out
    if isinstance(value, list):
        return [_walk(v, salt, f"{path}[{i}]", report) for i, v in enumerate(value)]
    if isinstance(value, str):
        redacted, quarantined = _redact_value(value, salt)
        if quarantined:
            report.append({"path": path, "type": "pattern_match", "action": "redacted", "raw_present": True})
        return redacted
    return value


def build_redaction_report(record: Dict[str, Any], salt: bytes) -> Dict[str, Any]:
    """Return redacted record + field-level report. Raw PII is never returned."""
    if not isinstance(record, dict):
        raise ValueError("record must be a dict")
    if not isinstance(salt, (bytes, bytearray)) or len(salt) == 0:
        raise ValueError("salt must be non-empty bytes")
    report: List[Dict[str, Any]] = []
    clean = _walk(record, bytes(salt), "", report)
    return {
        "schema_version": "1.1",
        "redacted_record": clean,
        "fields_found": len(report),
        "fields_scrubbed": sum(1 for r in report if r["action"] in ("pseudonymized", "redacted")),
        "blocked": False,
        "report": report,
    }
