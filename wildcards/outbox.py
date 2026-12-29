"""#7: Append-only offline outbox with idempotency keys and conflict receipts."""
import hashlib
import json
from typing import Dict, List

class OfflineOutbox:
    def __init__(self) -> None:
        self._seen: Dict[str, str] = {}
        self.entries: List[Dict[str, object]] = []
        self.conflicts: List[Dict[str, object]] = []
        self.dead_letters: List[Dict[str, object]] = []

    def append(self, idempotency_key: str, payload: Dict[str, object]) -> bool:
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        if idempotency_key in self._seen:
            if self._seen[idempotency_key] != digest:
                self.conflicts.append({
                    "idempotency_key": idempotency_key,
                    "existing_sha256": self._seen[idempotency_key],
                    "incoming_sha256": digest,
                })
                self.dead_letters.append({
                    "idempotency_key": idempotency_key,
                    "reason": "CONFLICT",
                    "existing_sha256": self._seen[idempotency_key],
                    "incoming_sha256": digest,
                })
            else:
                self.dead_letters.append({
                    "idempotency_key": idempotency_key,
                    "reason": "DUPLICATE",
                    "existing_sha256": digest,
                    "incoming_sha256": digest,
                })
            return False
        self._seen[idempotency_key] = digest
        self.entries.append({"idempotency_key": idempotency_key, "sha256": digest, "payload": payload})
        return True
