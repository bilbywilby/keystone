"""#4: Schema-level PII redaction, salted HMAC pseudonymization, and fail-closed quarantine."""
import hashlib
import hmac
import re
from typing import Any, Dict, Tuple

__all__ = [
    "PII_PATTERNS",
    "SENSITIVE_KEYS",
    "is_sensitive_key",
    "pseudonymize",
    "redact_identifier",
    "redact_fields",
    "redact_record",
    "redact_value",
    "redact_record_nested",
]

PII_PATTERNS = {
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "phone": re.compile(r"\b(?:\+1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b"),
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
}

# Whole-value pseudonymization for structured PII fields (normalized: lowercase alnum only).
SENSITIVE_KEYS = frozenset({
    "ssn",
    "socialsecurity",
    "socialsecuritynumber",
    "dob",
    "dateofbirth",
    "birthdate",
    "mrn",
    "medicalrecordnumber",
    "memberid",
    "membernumber",
    "patientname",
    "firstname",
    "lastname",
    "fullname",
    "streetaddress",
    "address",
    "homeaddress",
    "billingaddress",
    "mailingaddress",
    "phone",
    "phonenumber",
    "email",
    "emailaddress",
})


def is_sensitive_key(key: object) -> bool:
    """True when a dict key names a PII field."""
    norm = re.sub(r"[^a-z0-9]", "", str(key).lower())
    return norm in SENSITIVE_KEYS

def pseudonymize(value: str, salt: bytes, key_id: str = "k1") -> str:
    """Return a short keyed pseudonym token (HMAC-SHA256, truncated for readability)."""
    digest = hmac.new(salt, value.strip().encode("utf-8"), hashlib.sha256).hexdigest()[:16]
    return f"hmac:{key_id}:{digest}"


def redact_identifier(value: object, salt: bytes) -> str:
    """HMAC-SHA256 pseudonymize an identifier; returns lowercase hex digest.

    Edge cases: None/empty/whitespace -> "" (no token). Different salts isolate tokens.
    Raises ValueError for empty salt (fail-closed).
    """
    if salt is None or not isinstance(salt, (bytes, bytearray)) or len(salt) == 0:
        raise ValueError("salt must be non-empty bytes")
    if value is None:
        return ""
    text = str(value)
    if not text.strip():
        return ""
    return hmac.new(bytes(salt), text.strip().encode("utf-8"), hashlib.sha256).hexdigest()


def redact_fields(values: list, salt: bytes) -> list:
    """Redact a list of identifier fields (empty/whitespace preserved as empty string)."""
    return [redact_identifier(v, salt) for v in values]

def _redact_string(value: str, salt: bytes) -> Tuple[str, bool]:
    out = value
    quarantined = False
    for label, pat in PII_PATTERNS.items():
        if pat.search(out):
            quarantined = True
            out = pat.sub(lambda m: f"[REDACTED:{label}:{pseudonymize(m.group(0), salt)}]", out)
    return out, quarantined

def redact_record(record: Dict[str, str], salt: bytes) -> Tuple[Dict[str, str], bool]:
    quarantined = False
    clean: Dict[str, str] = {}
    for k, v in record.items():
        if not isinstance(v, str):
            clean[k] = str(v)
            continue
        if is_sensitive_key(k) and v.strip():
            clean[k] = pseudonymize(v, salt)
            quarantined = True
            continue
        out, q = _redact_string(v, salt)
        quarantined = quarantined or q
        clean[k] = out
    return clean, quarantined

def redact_value(value: Any, salt: bytes) -> Tuple[Any, bool]:
    """Recursively redact PII in dicts, lists, and strings.

    Non-container values pass through unchanged. Returns (clean_value, quarantined).
    """
    if isinstance(value, str):
        return _redact_string(value, salt)
    if isinstance(value, dict):
        clean: Dict[str, Any] = {}
        quarantined = False
        for k, v in value.items():
            if is_sensitive_key(k) and isinstance(v, str) and v.strip():
                clean[k] = pseudonymize(v, salt)
                quarantined = True
                continue
            cv, q = redact_value(v, salt)
            clean[k] = cv
            quarantined = quarantined or q
        return clean, quarantined
    if isinstance(value, list):
        clean_list: list = []
        quarantined = False
        for item in value:
            cv, q = redact_value(item, salt)
            clean_list.append(cv)
            quarantined = quarantined or q
        return clean_list, quarantined
    return value, False

def redact_record_nested(record: Dict[str, object], salt: bytes) -> Tuple[Dict[str, object], bool]:
    """Redact a record that may contain nested billing dicts/lists."""
    clean, quarantined = redact_value(record, salt)
    return clean, quarantined
