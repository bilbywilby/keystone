# ==============================================================================
# Health/tests/test_citation_kill_switch.py
# Unit tests for the Citation Kill Switch (Health/src/citation_registry.py)
# ==============================================================================
"""Tests for the citation kill-switch registry.

Covers:
  - active source (digest matches) -> not blocked
  - changed source (digest mismatch) -> blocked, dependents blocked
  - withdrawn source (missing artifact / not in manifest) -> blocked, dependents blocked
  - fail-closed: a dependent citing any blocked source is blocked
  - gate_audit_engine_findings splits allowed vs blocked findings
  - CLI exit codes
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "citation_kill_switch.py"

sys.path.insert(0, str(ROOT / "Health"))
sys.path.insert(0, str(ROOT / "Health" / "src"))
from citation_registry import CitationRegistry, SourceStatus  # noqa: E402


def _write_tmp(obj) -> Path:
    import os
    fd, name = tempfile.mkstemp(suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(obj, f)
    return Path(name)


def _make_registry(dep_map: dict, digests: dict) -> CitationRegistry:
    reg = CitationRegistry(ROOT)
    dm_path = _write_tmp(dep_map)
    dg_path = _write_tmp(digests)
    reg.load_dependency_map(dm_path)
    reg.load_source_digests(dg_path)
    return reg


DEP_MAP = {
    "schema_version": "1.0.0",
    "kind": "citation_dependency_map",
    "sources": [
        {
            "source_id": "https://example.gov/active",
            "source_type": "url",
            "capture_type": "authoritative_offline_capture",
            "dependents": [
                {"type": "rule", "id": "RULE_A", "citation": "42 CFR § 405.942", "role": "rule A", "sources": ["https://example.gov/active"]},
                {"type": "letter", "id": "LETTER_X", "citation": "42 CFR § 405.942", "role": "letter X", "sources": ["https://example.gov/active"]},
            ],
        },
        {
            "source_id": "https://example.gov/changed",
            "source_type": "url",
            "capture_type": "authoritative_offline_capture",
            "dependents": [
                {"type": "deadline", "id": "DL_B", "citation": "55 Pa. Code § 275.3(b)", "role": "deadline B", "sources": ["https://example.gov/changed"]},
            ],
        },
        {
            "source_id": "https://example.gov/withdrawn",
            "source_type": "url",
            "capture_type": "authoritative_offline_capture",
            "dependents": [
                {"type": "next_step", "id": "NS_C", "citation": "P.L. 119-21", "role": "next step C", "sources": ["https://example.gov/withdrawn"]},
            ],
        },
        {
            "source_id": "https://example.gov/multi",
            "source_type": "url",
            "capture_type": "authoritative_offline_capture",
            "dependents": [
                {"type": "form", "id": "FORM_M", "citation": "mixed", "role": "form M", "sources": ["https://example.gov/active", "https://example.gov/changed"]},
            ],
        },
    ],
}


def _digest_of(content: bytes) -> str:
    import hashlib
    return hashlib.sha256(content).hexdigest()


class TestCitationRegistry(unittest.TestCase):
    """Core registry status and blocking behavior."""

    def setUp(self):
        # Build temp artifact files for the URL sources so we can control
        # active/changed/withdrawn states deterministically.
        self.tmpdir = tempfile.TemporaryDirectory()
        self.art = Path(self.tmpdir.name)

        # active source: artifact present, digest matches
        self.active_content = b"active source content v1"
        self.active_digest = _digest_of(self.active_content)
        (self.art / "active.html").write_bytes(self.active_content)

        # changed source: artifact present, digest will NOT match manifest
        self.changed_content = b"changed source content v2"
        self.changed_digest = _digest_of(self.changed_content)
        (self.art / "changed.html").write_bytes(self.changed_content)

        # withdrawn source: no artifact file on disk (manifest entry present but file missing)
        self.withdrawn_digest = "a" * 64

        # multi source: shares active.html (digest matches) -> active
        self.multi_digest = self.active_digest

        # Build a manifest that points each URL source at its artifact via
        # source_file_basename so the registry can resolve + hash it.
        self.digests = {
            "schema_version": "1.0.0",
            "kind": "pa_source_digests",
            "url_digests": [
                {
                    "url": "https://example.gov/active",
                    "content_sha256": self.active_digest,
                    "bytes": len(self.active_content),
                    "retrieved_at": "2026-12-26",
                    "capture_type": "authoritative_offline_capture",
                    "source_file_basename": "active.html",
                },
                {
                    "url": "https://example.gov/changed",
                    "content_sha256": "z" * 64,  # deliberately wrong -> changed
                    "bytes": 9999,
                    "retrieved_at": "2026-12-26",
                    "capture_type": "authoritative_offline_capture",
                    "source_file_basename": "changed.html",
                },
                {
                    "url": "https://example.gov/withdrawn",
                    "content_sha256": self.withdrawn_digest,
                    "bytes": 100,
                    "retrieved_at": "2026-12-26",
                    "capture_type": "authoritative_offline_capture",
                    "source_file_basename": "does_not_exist.html",  # missing artifact
                },
                {
                    "url": "https://example.gov/multi",
                    "content_sha256": self.multi_digest,
                    "bytes": len(self.active_content),
                    "retrieved_at": "2026-12-26",
                    "capture_type": "authoritative_offline_capture",
                    "source_file_basename": "active.html",
                },
            ],
        }

        # Point the registry's artifact-resolution at our temp dir by
        # temporarily overriding root. Simpler: build dependency map whose
        # source_ids are local file paths instead, which resolves relative to
        # root... but root is the repo. Instead, we monkeypatch _check_source
        # behavior by giving source_file_basename and placing artifacts beside
        # a fake manifest dir. The registry looks in
        # root/briefings/pa-health-public/<basename>. We can create that.
        self.brief_dir = ROOT / "briefings" / "pa-health-public"
        self._created = []
        for name in ("active.html", "changed.html"):
            dest = self.brief_dir / name
            if not dest.exists():
                dest.write_bytes((self.art / name).read_bytes())
                self._created.append(dest)

    def tearDown(self):
        for p in self._created:
            try:
                p.unlink()
            except OSError:
                pass
        self.tmpdir.cleanup()

    def _reg(self) -> CitationRegistry:
        reg = CitationRegistry(ROOT)
        dm = _write_tmp(DEP_MAP)
        dg = _write_tmp(self.digests)
        reg.load_dependency_map(dm)
        reg.load_source_digests(dg)
        return reg

    def test_active_source_not_blocked(self):
        reg = self._reg()
        sources = reg.evaluate_sources()
        rec = sources["https://example.gov/active"]
        self.assertEqual(rec.status, SourceStatus.ACTIVE, rec.message)

    def test_changed_source_blocked(self):
        reg = self._reg()
        sources = reg.evaluate_sources()
        rec = sources["https://example.gov/changed"]
        self.assertEqual(rec.status, SourceStatus.BLOCKED_CHANGED, rec.message)
        self.assertIsNotNone(rec.actual_sha256)
        self.assertNotEqual(rec.expected_sha256, rec.actual_sha256)

    def test_withdrawn_source_blocked(self):
        reg = self._reg()
        sources = reg.evaluate_sources()
        rec = sources["https://example.gov/withdrawn"]
        self.assertEqual(rec.status, SourceStatus.BLOCKED_WITHDRAWN, rec.message)

    def test_multi_source_with_one_blocked_blocks_dependent(self):
        reg = self._reg()
        blocked = reg.blocked_dependents()
        form_m = [b for b in blocked if b.dep_id == "FORM_M"]
        self.assertEqual(len(form_m), 1)
        self.assertIn("https://example.gov/changed", form_m[0].blocked_sources)

    def test_fail_closed_blocks_all_dependents_of_blocked_source(self):
        reg = self._reg()
        blocked = reg.blocked_dependents()
        ids = {b.dep_id for b in blocked}
        self.assertIn("DL_B", ids)       # changed source
        self.assertIn("NS_C", ids)       # withdrawn source
        # RULE_A and LETTER_X cite only the active source -> not blocked
        self.assertNotIn("RULE_A", ids)
        self.assertNotIn("LETTER_X", ids)

    def test_is_blocked(self):
        reg = self._reg()
        self.assertFalse(reg.is_blocked("rule", "RULE_A"))
        self.assertTrue(reg.is_blocked("deadline", "DL_B"))
        self.assertTrue(reg.is_blocked("next_step", "NS_C"))
        self.assertTrue(reg.is_blocked("form", "FORM_M"))

    def test_report_structure(self):
        reg = self._reg()
        report = reg.report()
        self.assertEqual(report["kind"], "citation_kill_switch_report")
        self.assertEqual(report["overall_status"], "BLOCKED")
        self.assertGreater(report["sources_blocked"], 0)
        self.assertGreater(report["dependents_blocked"], 0)
        self.assertIn("https://example.gov/active", report["sources"])
        self.assertEqual(report["sources"]["https://example.gov/active"]["status"], "active")


class TestAuditEngineGate(unittest.TestCase):
    """gate_audit_engine_findings splits allowed vs blocked findings."""

    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.art = Path(self.tmpdir.name)
        # active artifact: present, digest matches manifest
        self.active_content = b"active source content v1"
        self.active_digest = _digest_of(self.active_content)
        (self.art / "active.html").write_bytes(self.active_content)
        # changed artifact: present, but manifest digest will NOT match
        self.changed_content = b"changed source content v2"
        (self.art / "changed.html").write_bytes(self.changed_content)
        # place artifacts where the registry resolves URL source_file_basename
        self.brief_dir = ROOT / "briefings" / "pa-health-public"
        self._created = []
        for name in ("active.html", "changed.html"):
            dest = self.brief_dir / name
            if not dest.exists():
                dest.write_bytes((self.art / name).read_bytes())
                self._created.append(dest)

    def tearDown(self):
        for p in self._created:
            try:
                p.unlink()
            except OSError:
                pass
        self.tmpdir.cleanup()

    def _make_digests(self):
        return {
            "schema_version": "1.0.0",
            "kind": "pa_source_digests",
            "url_digests": [
                {"url": "https://example.gov/active", "content_sha256": self.active_digest, "bytes": len(self.active_content),
                 "retrieved_at": "2026-12-26", "capture_type": "authoritative_offline_capture",
                 "source_file_basename": "active.html"},
                {"url": "https://example.gov/changed", "content_sha256": "z" * 64, "bytes": 9999,
                 "retrieved_at": "2026-12-26", "capture_type": "authoritative_offline_capture",
                 "source_file_basename": "changed.html"},
            ],
        }

    def test_blocked_rule_isolated(self):
        reg = CitationRegistry(ROOT)
        dm = _write_tmp(DEP_MAP)
        dg = _write_tmp(self._make_digests())
        reg.load_dependency_map(dm)
        reg.load_source_digests(dg)

        findings = [
            {"finding_id": "F-1", "rule_code": "RULE_A", "severity": "HIGH", "title": "ok rule"},
            {"finding_id": "F-2", "rule_code": "DL_B", "severity": "HIGH", "title": "blocked rule"},
            {"finding_id": "F-3", "rule_code": "UNKNOWN_RULE", "severity": "LOW", "title": "untracked rule"},
        ]
        allowed, blocked = CitationRegistry.gate_audit_engine_findings(findings, reg)
        allowed_ids = {f["finding_id"] for f in allowed}
        blocked_ids = {f["finding_id"] for f in blocked}
        self.assertIn("F-1", allowed_ids)   # RULE_A cites only active source
        self.assertIn("F-3", allowed_ids)  # untracked -> allowed (fail-open)
        self.assertIn("F-2", blocked_ids)  # DL_B cites changed source
        self.assertTrue(blocked[0]["blocked"])
        self.assertIn("block_reason", blocked[0])


class TestCLI(unittest.TestCase):
    """CLI exit codes and JSON output."""

    def _run(self, extra_args=None):
        cmd = [sys.executable, str(SCRIPT), "--json"] + (extra_args or [])
        return subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)

    def test_cli_reports_blocked_and_exits_nonzero(self):
        # Real repo: some sources withdrawn -> blocked -> exit 1
        p = self._run()
        self.assertEqual(p.returncode, 1, p.stderr)
        obj = json.loads(p.stdout)
        self.assertEqual(obj["kind"], "citation_kill_switch_report")
        self.assertEqual(obj["overall_status"], "BLOCKED")
        self.assertGreater(obj["sources_blocked"], 0)


if __name__ == "__main__":
    unittest.main()
