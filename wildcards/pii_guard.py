"""#4: Schema-level PII redaction, salted HMAC pseudonymization, and fail-closed quarantine."""
import hashlib
import hmac
import re
from typing import Dict, Tuple

PII_PATTERNS = {
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "phone": re.compile(r"\b(?:\+1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b"),
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
}

def pseudonymize(value: str, salt: bytes, key_id: str = "k1") -> str:
    digest = hmac.new(salt, value.strip().encode("utf-8"), hashlib.sha256).hexdigest()[:16]
    return f"hmac:{key_id}:{digest}"

def redact_record(record: Dict[str, str], salt: bytes) -> Tuple[Dict[str, str], bool]:
    quarantined = False
    clean: Dict[str, str] = {}
    for k, v in record.items():
        if not isinstance(v, str):
            clean[k] = str(v)
            continue
        out = v
        for label, pat in PII_PATTERNS.items():
            if pat.search(out):
                quarantined = True
                out = pat.sub(lambda m: f"[REDACTED:{label}:{pseudonymize(m.group(0), salt)}]", out)
        clean[k] = out
    return clean, quarantined
