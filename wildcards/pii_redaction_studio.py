"""#M3-3: Field-level PII redaction report for the Redaction Studio UI."""
from __future__ import annotations

from typing import Any, Dict, List, Tuple

try:
    from .pii_guard import is_sensitive_key, pseudonymize, redact_value
except ImportError:
    from pii_guard import is_sensitive_key, pseudonymize, redact_value


def _walk(value: Any, salt: bytes, path: str, report: List[Dict[str, Any]]) -> Any:
    if isinstance(value, dict):
        out: Dict[str, Any] = {}
        for k, v in value.items():
            child = f"{path}.{k}" if path else str(k)
            if is_sensitive_key(k) and isinstance(v, str) and v.strip():
                token = pseudonymize(v, salt)
                report.append({"path": child, "type": "sensitive_key", "action": "pseudonymized", "raw_present": True})
                out[k] = token
            elif is_sensitive_key(k) and isinstance(v, (int, float)) and not isinstance(v, bool):
                # Fail closed for numeric PII-like fields (e.g. SSN/DOB-like numbers): do not emit raw.
                token = pseudonymize(str(v), salt)
                report.append({"path": child, "type": "sensitive_key_numeric", "action": "pseudonymized", "raw_present": True})
                out[k] = token
            else:
                out[k] = _walk(v, salt, child, report)
        return out
    if isinstance(value, list):
        return [_walk(v, salt, f"{path}[{i}]", report) for i, v in enumerate(value)]
    if isinstance(value, str):
        redacted, quarantined = redact_value(value, salt)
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
        "schema_version": "1.0",
        "redacted_record": clean,
        "fields_found": len(report),
        "fields_scrubbed": sum(1 for r in report if r["action"] in ("pseudonymized", "redacted")),
        "blocked": False,
        "report": report,
    }
