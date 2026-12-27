# ==============================================================================
# Health/src/citation_registry.py
# Citation Kill Switch Registry (SRC-09)
# ------------------------------------------------------------------------------
# Purpose:
#   Tracks which statutes/rules/forms/letters depend on which external sources
#   (URL captures or local files).  When a source is withdrawn (missing) or
#   changed (SHA-256 digest mismatch), every dependent rule/form/letter is
#   automatically BLOCKED so stale or fabricated citations can never silently
#   drive an audit, letter, or packet.
#
# Integrity model:
#   - Sources are identified by a stable source_id (https URL or local path).
#   - Source status is derived from source_digests.json: ACTIVE / BLOCKED_CHANGED
#     / BLOCKED_WITHDRAWN.
#   - Dependents declare which source_id they cite and the citation text.
#   - Blocking is fail-closed: a dependent with any blocked source is blocked.
#
# Zero-dependency stdlib-only.  No PHI.
#
# Run / verify:
#   python3 -m compileall -q Health/src/citation_registry.py
#   python3 -m unittest Health.tests.test_citation_kill_switch -v
# ==============================================================================
#!/usr/bin/env python3
"""Citation kill-switch registry.

A source that is withdrawn (missing from digests) or changed (digest mismatch)
automatically blocks every rule, form, and letter that depends on it.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

HEX64 = re.compile(r"^[0-9a-f]{64}$")

# ---------------------------------------------------------------------------
# Status model
# ---------------------------------------------------------------------------


class SourceStatus(Enum):
    ACTIVE = "active"                  # source present, digest matches
    BLOCKED_CHANGED = "blocked_changed"  # source present, digest changed
    BLOCKED_WITHDRAWN = "blocked_withdrawn"  # source missing / not in digests


@dataclass
class SourceRecord:
    source_id: str
    source_type: str  # "url" | "file"
    status: SourceStatus
    expected_sha256: Optional[str]
    actual_sha256: Optional[str]
    bytes: Optional[int]
    message: str


@dataclass
class Dependent:
    """A rule, form, or letter that depends on one or more sources."""

    dep_type: str   # "rule" | "form" | "letter" | "deadline" | "next_step"
    dep_id: str     # stable identifier within its type
    citation: str   # the statute/regulation text it relies on
    role: str       # human role (e.g. "deadline_rule", "letter_body")
    sources: List[str]  # source_ids it depends on


@dataclass
class BlockedDependent:
    dep_type: str
    dep_id: str
    citation: str
    role: str
    blocked_sources: List[str]
    reason: str


# ---------------------------------------------------------------------------
# Dependency map loading
# ---------------------------------------------------------------------------


def load_dependency_map(path: Path) -> Dict[str, Any]:
    """Load a citation_dependency_map.json file."""
    with open(path, "r", encoding="utf-8") as f:
        obj = json.load(f)
    if obj.get("kind") != "citation_dependency_map":
        raise ValueError(f"{path}: kind must be citation_dependency_map")
    return obj


def _source_id_for_url(url: str) -> str:
    return url


def _source_id_for_file(path: str) -> str:
    return path


# ---------------------------------------------------------------------------
# Source status checking
# ---------------------------------------------------------------------------


def _read_regular_nofollow(path: Path) -> bytes:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(str(path), flags)
    try:
        st = os.fstat(fd)
        if not os.path.samestat(st, os.lstat(str(path))):
            raise RuntimeError(f"path changed during open: {path}")
        if (st.st_mode & 0o170000) != 0o100000:
            raise RuntimeError(f"not a regular file: {path}")
        chunks = []
        while True:
            b = os.read(fd, 65536)
            if not b:
                break
            chunks.append(b)
        return b"".join(chunks)
    finally:
        os.close(fd)


def sha256_hex(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


class CitationRegistry:
    """Registry mapping sources to dependents and computing block status.

    Usage:
        reg = CitationRegistry(root=Path("."))
        reg.load_dependency_map("Health/resources/citation_dependency_map.json")
        reg.load_source_digests("briefings/pa-health-public/source_digests.json")
        report = reg.evaluate()   # dict with source statuses + blocked dependents
    """

    def __init__(self, root: Path | str) -> None:
        self.root = Path(root).resolve()
        self.dependency_map: Dict[str, Any] = {}
        self.source_digests: Dict[str, Any] = {}
        # source_id -> SourceRecord
        self._sources: Dict[str, SourceRecord] = {}
        # source_id -> list[Dependent]
        self._dependents_by_source: Dict[str, List[Dependent]] = {}
        # dep key (type:id) -> Dependent
        self._dependents: Dict[str, Dependent] = {}

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------
    def load_dependency_map(self, path: Path | str) -> None:
        path = Path(path)
        if not path.is_absolute():
            path = self.root / path
        self.dependency_map = load_dependency_map(path)
        self._index_dependents()

    def load_source_digests(self, path: Path | str) -> None:
        path = Path(path)
        if not path.is_absolute():
            path = self.root / path
        with open(path, "r", encoding="utf-8") as f:
            self.source_digests = json.load(f)

    def _index_dependents(self) -> None:
        self._dependents = {}
        self._dependents_by_source = {}
        sources = self.dependency_map.get("sources", [])
        if not isinstance(sources, list):
            sources = []
        for entry in sources:
            if not isinstance(entry, dict):
                continue
            source_id = entry.get("source_id")
            if not isinstance(source_id, str) or not source_id:
                continue
            deps_raw = entry.get("dependents", [])
            if not isinstance(deps_raw, list):
                deps_raw = []
            dependents: List[Dependent] = []
            for d in deps_raw:
                if not isinstance(d, dict):
                    continue
                dep = Dependent(
                    dep_type=str(d.get("type", "")),
                    dep_id=str(d.get("id", "")),
                    citation=str(d.get("citation", "")),
                    role=str(d.get("role", "")),
                    sources=list(d.get("sources") or [source_id]),
                )
                dependents.append(dep)
                key = f"{dep.dep_type}:{dep.dep_id}"
                self._dependents[key] = dep
            self._dependents_by_source[source_id] = dependents

    # ------------------------------------------------------------------
    # Source status
    # ------------------------------------------------------------------
    def _source_entry(self, source_id: str) -> Optional[Dict[str, Any]]:
        """Find the digest manifest entry for a source_id."""
        if not self.source_digests:
            return None
        for key in ("url_digests", "files"):
            entries = self.source_digests.get(key)
            if not isinstance(entries, list):
                continue
            for e in entries:
                if not isinstance(e, dict):
                    continue
                if e.get("url") == source_id or e.get("path") == source_id:
                    return e
        return None

    def _check_source(self, source_id: str, source_type: str) -> SourceRecord:
        entry = self._source_entry(source_id)
        if entry is None:
            return SourceRecord(
                source_id=source_id,
                source_type=source_type,
                status=SourceStatus.BLOCKED_WITHDRAWN,
                expected_sha256=None,
                actual_sha256=None,
                bytes=None,
                message="source not recorded in digest manifest (withdrawn or never captured)",
            )

        expected = entry.get("content_sha256") or entry.get("sha256")
        size = entry.get("bytes")

        # Resolve the local artifact to hash. For URL digests, the captured
        # local file is referenced by source_file_basename next to the manifest;
        # for file digests, path is relative to repo root.
        local_path: Optional[Path] = None
        if source_type == "file":
            local_path = (self.root / source_id)
        else:
            basename = entry.get("source_file_basename")
            if basename:
                # Look beside the manifest file's directory (briefings dir)
                manifest_dir = self.root / "briefings" / "pa-health-public"
                candidate = manifest_dir / basename
                if candidate.is_file():
                    local_path = candidate
        # Fallback: try path as-is relative to root
        if local_path is None and source_type == "file":
            local_path = self.root / source_id

        if local_path is None or not local_path.is_file():
            return SourceRecord(
                source_id=source_id,
                source_type=source_type,
                status=SourceStatus.BLOCKED_WITHDRAWN,
                expected_sha256=expected if isinstance(expected, str) else None,
                actual_sha256=None,
                bytes=None,
                message="captured artifact file missing on disk (withdrawn)",
            )

        try:
            data = _read_regular_nofollow(local_path)
        except Exception as exc:  # noqa: BLE001
            return SourceRecord(
                source_id=source_id,
                source_type=source_type,
                status=SourceStatus.BLOCKED_WITHDRAWN,
                expected_sha256=expected if isinstance(expected, str) else None,
                actual_sha256=None,
                bytes=None,
                message=f"could not read artifact: {exc}",
            )

        actual = sha256_hex(data)
        if isinstance(expected, str) and HEX64.match(expected) and actual != expected:
            return SourceRecord(
                source_id=source_id,
                source_type=source_type,
                status=SourceStatus.BLOCKED_CHANGED,
                expected_sha256=expected,
                actual_sha256=actual,
                bytes=len(data),
                message=f"artifact digest changed (expected {expected[:12]}… got {actual[:12]}…)",
            )
        if isinstance(size, int) and len(data) != size:
            return SourceRecord(
                source_id=source_id,
                source_type=source_type,
                status=SourceStatus.BLOCKED_CHANGED,
                expected_sha256=expected if isinstance(expected, str) else None,
                actual_sha256=actual,
                bytes=len(data),
                message=f"artifact size changed (expected {size} got {len(data)})",
            )

        return SourceRecord(
            source_id=source_id,
            source_type=source_type,
            status=SourceStatus.ACTIVE,
            expected_sha256=expected if isinstance(expected, str) else None,
            actual_sha256=actual,
            bytes=len(data),
            message="source active and digest matches",
        )

    def evaluate_sources(self) -> Dict[str, SourceRecord]:
        """Check every source in the dependency map and return status records."""
        self._sources = {}
        for source_id, dependents in self._dependents_by_source.items():
            # source_type: treat https:// as url, otherwise file
            source_type = "url" if source_id.startswith("https://") else "file"
            self._sources[source_id] = self._check_source(source_id, source_type)
        return dict(self._sources)

    # ------------------------------------------------------------------
    # Blocked dependents
    # ------------------------------------------------------------------
    def blocked_dependents(self) -> List[BlockedDependent]:
        """Return every dependent that cites at least one blocked source.

        Iterates every registered dependent and checks each of its declared
        sources, so a dependent that cites multiple sources is blocked if any
        one of them is blocked.
        """
        if not self._sources:
            self.evaluate_sources()
        blocked: List[BlockedDependent] = []
        seen: Set[str] = set()
        for dep in self._dependents.values():
            key = f"{dep.dep_type}:{dep.dep_id}"
            if key in seen:
                continue
            blocked_sources = [
                sid
                for sid in dep.sources
                if sid in self._sources
                and self._sources[sid].status != SourceStatus.ACTIVE
            ]
            if not blocked_sources:
                continue
            seen.add(key)
            reasons = "; ".join(
                f"{sid}: {self._sources[sid].message}" for sid in blocked_sources
            )
            blocked.append(
                BlockedDependent(
                    dep_type=dep.dep_type,
                    dep_id=dep.dep_id,
                    citation=dep.citation,
                    role=dep.role,
                    blocked_sources=blocked_sources,
                    reason=reasons,
                )
            )
        blocked.sort(key=lambda b: (b.dep_type, b.dep_id))
        return blocked

    def is_blocked(self, dep_type: str, dep_id: str) -> bool:
        """True if the dependent cites any blocked source."""
        if not self._sources:
            self.evaluate_sources()
        key = f"{dep_type}:{dep_id}"
        dep = self._dependents.get(key)
        if dep is None:
            return False
        return any(
            self._sources.get(sid, SourceRecord(
                source_id=sid, source_type="file", status=SourceStatus.BLOCKED_WITHDRAWN,
                expected_sha256=None, actual_sha256=None, bytes=None, message="untracked"
            )).status != SourceStatus.ACTIVE
            for sid in dep.sources
        )

    def is_dependent_blocked(self, dep_id: str) -> bool:
        """True if *any* dependent with this id (across all types) is blocked.

        Used by the audit-engine gate, which knows a finding's rule_code but
        not necessarily the dependent's type (rule / deadline / form / letter).
        """
        if not self._sources:
            self.evaluate_sources()
        for dep in self._dependents.values():
            if dep.dep_id == dep_id:
                return any(
                    self._sources.get(sid, SourceRecord(
                        source_id=sid, source_type="file",
                        status=SourceStatus.BLOCKED_WITHDRAWN,
                        expected_sha256=None, actual_sha256=None, bytes=None,
                        message="untracked",
                    )).status != SourceStatus.ACTIVE
                    for sid in dep.sources
                )
        return False

    # ------------------------------------------------------------------
    # Report
    # ------------------------------------------------------------------
    def report(self) -> Dict[str, Any]:
        """Produce a full kill-switch report (JSON-serializable)."""
        sources = self.evaluate_sources()
        blocked = self.blocked_dependents()
        active_count = sum(1 for r in sources.values() if r.status == SourceStatus.ACTIVE)
        blocked_count = len(sources) - active_count
        return {
            "schema_version": "1.0.0",
            "kind": "citation_kill_switch_report",
            "sources_checked": len(sources),
            "sources_active": active_count,
            "sources_blocked": blocked_count,
            "dependents_blocked": len(blocked),
            "overall_status": "OK" if blocked_count == 0 and len(blocked) == 0 else "BLOCKED",
            "sources": {
                sid: {
                    "source_type": rec.source_type,
                    "status": rec.status.value,
                    "expected_sha256": rec.expected_sha256,
                    "actual_sha256": rec.actual_sha256,
                    "bytes": rec.bytes,
                    "message": rec.message,
                }
                for sid, rec in sorted(sources.items())
            },
            "blocked_dependents": [
                {
                    "dep_type": b.dep_type,
                    "dep_id": b.dep_id,
                    "citation": b.citation,
                    "role": b.role,
                    "blocked_sources": b.blocked_sources,
                    "reason": b.reason,
                }
                for b in blocked
            ],
        }

    # ------------------------------------------------------------------
    # Integration helper: audit-engine gate
    # ------------------------------------------------------------------

    @staticmethod
    def gate_audit_engine_findings(
        findings: Iterable[Dict[str, Any]],
        registry: CitationRegistry,
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """Split audit-engine findings into allowed and blocked.

        A finding is blocked if its rule_code maps to a dependent that cites a
        blocked source.  Blocked findings are annotated with a ``blocked`` flag
        and ``block_reason``.  Rule codes with no registry entry are allowed
        (fail-open for untracked rules).
        """
        allowed: List[Dict[str, Any]] = []
        blocked: List[Dict[str, Any]] = []
        for f in findings:
            if not isinstance(f, dict):
                allowed.append(f)
                continue
            rule_code = f.get("rule_code", "")
            # A finding is blocked if any dependent (rule / deadline / form /
            # letter) carrying this id cites a blocked source.
            if registry.is_dependent_blocked(rule_code):
                bf = dict(f)
                bf["blocked"] = True
                bf["block_reason"] = (
                    f"rule {rule_code} depends on a withdrawn/changed source"
                )
                blocked.append(bf)
            else:
                allowed.append(f)
        return allowed, blocked


# ---------------------------------------------------------------------------
# CLI smoke test
# ---------------------------------------------------------------------------


def _cli_main() -> None:
    import sys

    if len(sys.argv) < 2:
        print("Usage: python -m src.citation_registry <dependency_map.json> [source_digests.json]")
        sys.exit(2)
    dep_map = Path(sys.argv[1])
    digests = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    root = dep_map.resolve().parent.parent
    reg = CitationRegistry(root)
    reg.load_dependency_map(dep_map)
    if digests is not None and digests.is_file():
        reg.load_source_digests(digests)
    report = reg.evaluate_sources()
    for sid, rec in sorted(report.items()):
        print(f"[{rec.status.value}] {sid} :: {rec.message}")


if __name__ == "__main__":
    _cli_main()
