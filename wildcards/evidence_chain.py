"""#12: HMAC-SHA256 chained receipt over evidence items (stdlib-only)."""
import hashlib
import hmac
from typing import Dict, List


def _validate_item(item: object) -> dict:
    if not isinstance(item, dict):
        raise ValueError(f"evidence item must be a dict, got {type(item)!r}")
    for field in ("claim_id", "kind", "sha256"):
        if field not in item:
            raise ValueError(f"evidence item missing {field}: {item!r}")
    return item


def chain_evidence(items: List[dict], key: bytes) -> Dict[str, object]:
    """Build a hash-chained receipt over evidence items.

    items maps to dicts with claim_id, kind, sha256. The chain links each
    item to the previous chain hash: payload = "<prev>|<claim_id>|<kind>|<sha256>".
    """
    chain: List[Dict[str, object]] = []
    prev = ""
    for item in items:
        item = _validate_item(item)
        payload = f"{prev}|{item['claim_id']}|{item['kind']}|{item['sha256']}".encode("utf-8")
        digest = hmac.new(key, payload, hashlib.sha256).hexdigest()
        chain.append({
            "claim_id": item["claim_id"],
            "kind": item["kind"],
            "sha256": item["sha256"],
            "prev": prev,
            "chain_hash": digest,
        })
        prev = digest
    return {
        "schema_version": "1.0",
        "items": list(items),
        "chain": chain,
        "head": prev,
    }


def verify_evidence_chain(receipt: Dict[str, object], key: bytes) -> bool:
    """Recompute the chain from the receipt's items; True iff it matches."""
    items = receipt.get("items")
    if not isinstance(items, list):
        return False
    try:
        expected = chain_evidence(items, key)
    except (ValueError, TypeError):
        return False
    return expected.get("head") == receipt.get("head") and expected.get("chain") == receipt.get("chain")
