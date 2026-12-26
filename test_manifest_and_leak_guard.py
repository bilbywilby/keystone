# ==============================================================================
# test_manifest_and_leak_guard.py
# Manifest integrity / leak-guard checks (root-level)
# ------------------------------------------------------------------------------
# Purpose:
#   Guards release integrity:
#   - MANIFEST.sha256 exists and includes key release artifacts
#   - listed SHA-256 digests match current file bytes
#   - basic leak guard: no obvious private-key/token markers in fixture JSONs
#
# Run:
#   python3 -m unittest test_manifest_and_leak_guard -v
# ==============================================================================

from __future__ import annotations

import hashlib
import os
import hmac
import re
import stat
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
REQUIRED_IN_MANIFEST = [
    "Health/fixtures/fixtures_manifest.json",
    "Health/src/fixtures_manifest.schema.json",
    "Health/src/fixtures_manifest_tool.py",
    "Health/src/validation_summary.py",
    "Health/tests/test_fixtures_manifest.py",
    "Health/tests/test_validation_summary.py",
    "Health/tests/test_resources_integrity.py",
    ".github/workflows/fixtures_manifest_gate.yml",
    "scripts/verify_manifest_gate.sh",
    "scripts/hooks/pre-commit",
    "scripts/refresh_manifest.sh",
    "scripts/verify_wiki.sh",
    "scripts/run_manifest_negative_tests.sh",
    "scripts/check_action_pins.sh",
]


class TestManifestAndLeakGuard(unittest.TestCase):
    def test_manifest_contains_required_entries_and_hashes_match(self) -> None:
        manifest_path = ROOT / "MANIFEST.sha256"
        raw = manifest_path.read_bytes()
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), "MANIFEST.sha256 must not have UTF-8 BOM")
        self.assertNotIn(b"\r", raw, "MANIFEST.sha256 must use LF line endings")
        self.assertTrue(raw.endswith(b"\n"), "MANIFEST.sha256 must end with a newline")
        lines = raw.decode("utf-8").splitlines()
        self.assertTrue(lines, "MANIFEST.sha256 must not be empty")
        self.assertTrue(all(line.strip() for line in lines), "MANIFEST.sha256 must not contain blank lines")
        entries: dict[str, str] = {}
        for line_no, line in enumerate(lines, start=1):
            self.assertIn("  ", line, f"MANIFEST.sha256:{line_no}: malformed entry (missing two-space separator)")
            digest, name = line.split("  ", 1)
            self.assertRegex(digest, HEX64_RE, f"MANIFEST.sha256:{line_no}: invalid sha256 digest")
            self.assertTrue(name, f"MANIFEST.sha256:{line_no}: missing path")
            self.assertNotIn("\\", name, f"Backslash path not allowed: {name}")
            self.assertFalse(name.startswith("/"), f"Absolute path not allowed: {name}")
            ppath = Path(name)
            self.assertNotIn("..", ppath.parts, f"Traversal not allowed: {name}")
            self.assertNotIn(name, entries, f"Duplicate MANIFEST.sha256 entry: {name}")
            entries[name] = digest.lower()

        names = list(entries.keys())
        self.assertEqual(names, sorted(names), "MANIFEST.sha256 entries must be sorted by path (LC_ALL=C byte order)")

        for req in REQUIRED_IN_MANIFEST:
            self.assertIn(req, entries, f"required file missing from MANIFEST.sha256: {req}")
            p = ROOT / req
            self.assertTrue(p.exists(), f"manifest entry points to missing file: {req}")
            st = p.lstat()
            self.assertFalse(stat.S_ISLNK(st.st_mode), f"Refusing symlinked artifact: {req}")
            self.assertTrue(stat.S_ISREG(st.st_mode), f"Artifact must be a regular file: {req}")
            actual = hashlib.sha256(p.read_bytes()).hexdigest()
            self.assertTrue(
                hmac.compare_digest(entries[req], actual),
                f"SHA-256 mismatch for {req}: recorded={entries[req]} actual={actual}",
            )

    def test_fixture_jsons_have_no_obvious_private_key_markers(self) -> None:
        # Lightweight leak guard (not a substitute for full secret scanning).
        markers = [
            "-----BEGIN PRIVATE KEY-----",
            "-----BEGIN RSA PRIVATE KEY-----",
            "AKIA",  # AWS access key id prefix heuristic
            "ghp_",
            "xoxb-",
        ]
        scan_roots = [ROOT / "Health" / "fixtures", ROOT / "Health" / "src", ROOT / "Health" / "tests", ROOT / "scripts", ROOT / "docs"]
        skip = { (ROOT / "test_manifest_and_leak_guard.py").resolve() }
        for root in scan_roots:
            if not root.exists():
                continue
            for p in sorted(root.rglob("*")):
                if not p.is_file() or p.resolve() in skip:
                    continue
                if p.suffix not in {".json", ".py", ".sh", ".md", ".yml", ".yaml", ".txt"}:
                    continue
                text = p.read_text(encoding="utf-8", errors="ignore")
                for m in markers:
                    self.assertNotIn(m, text, f"potential secret marker {m!r} found in {p}")

    def test_fixtures_manifest_entries_sorted_and_unique(self) -> None:
        import json
        manifest_path = ROOT / "Health" / "fixtures" / "fixtures_manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        entries = manifest.get("entries") or manifest.get("fixtures") or []
        files = [e.get("file") for e in entries if isinstance(e, dict)]
        self.assertEqual(files, sorted(files), "fixtures_manifest entries must be sorted by file")
        self.assertEqual(len(files), len(set(files)), "fixtures_manifest entries must be unique by file")

    def test_required_scripts_executable(self) -> None:
        for rel in ("scripts/verify_manifest_gate.sh", "scripts/refresh_manifest.sh", "scripts/hooks/pre-commit", "scripts/verify_wiki.sh", "scripts/run_manifest_negative_tests.sh", "scripts/check_action_pins.sh"):
            p = ROOT / rel
            self.assertTrue(p.exists(), f"missing script: {rel}")
            self.assertTrue(os.access(p, os.X_OK), f"script not executable: {rel}")

    def test_health_json_files_no_bom_no_duplicate_keys(self) -> None:
        import json
        def _reject_dupes(pairs):
            obj = {}
            for k, v in pairs:
                if k in obj:
                    raise ValueError(f"duplicate JSON key: {k}")
                obj[k] = v
            return obj
        json_files = sorted((ROOT / "Health").rglob("*.json"))
        self.assertTrue(json_files, "expected Health JSON files")
        for p in json_files:
            raw = p.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"UTF-8 BOM forbidden: {p}")
            self.assertNotIn(b"\x00", raw, f"NUL byte forbidden: {p}")
            json.loads(raw.decode("utf-8"), object_pairs_hook=_reject_dupes)

    def test_shell_scripts_have_shebang_and_strict_mode(self) -> None:
        scripts = sorted((ROOT / "scripts").glob("*.sh"))
        self.assertTrue(scripts, "expected shell scripts")
        for p in scripts:
            raw = p.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"UTF-8 BOM forbidden: {p}")
            self.assertNotIn(b"\r", raw, f"CRLF/CR not allowed in scripts: {p}")
            text = raw.decode("utf-8")
            lines = text.splitlines()
            self.assertTrue(lines and lines[0].startswith("#!/"), f"missing shebang: {p}")
            self.assertIn("set -eu", text, f"missing strict mode (set -eu): {p}")

    def test_no_tracked_pycache_artifacts(self) -> None:
        # cheap guard against accidental bytecode commits
        import subprocess
        proc = subprocess.run(["git", "ls-files"], cwd=str(ROOT), capture_output=True, text=True, check=False)
        tracked = proc.stdout.splitlines() if proc.returncode == 0 else []
        bad = [rel for rel in tracked if "/__pycache__/" in f"/{rel}/" or rel.endswith(".pyc") or rel.endswith(".pyo")]
        self.assertEqual(bad, [], f"tracked bytecode artifacts present: {bad}")

    def test_workflow_actions_are_sha_pinned(self) -> None:
        # Require immutable 40-char commit SHAs for GitHub Actions uses: refs.
        wf_dir = ROOT / ".github" / "workflows"
        if not wf_dir.exists():
            self.skipTest("no workflows")
        import re
        sha_re = re.compile(r"^[0-9a-f]{40}$")
        for p in sorted(wf_dir.glob("*.yml")) + sorted(wf_dir.glob("*.yaml")):
            for lineno, line in enumerate(p.read_text(encoding="utf-8").splitlines(), start=1):
                m = re.match(r"^\s*-?\s*uses:\s*([^\s#]+)", line)
                if not m:
                    continue
                ref = m.group(1)
                if ref.startswith("./") or ref.startswith("docker://"):
                    continue
                self.assertIn("@", ref, f"{p}:{lineno} uses ref must include @: {ref}")
                _name, ver = ref.rsplit("@", 1)
                self.assertRegex(ver, sha_re, f"{p}:{lineno} action not pinned to 40-char SHA: {ref}")


if __name__ == "__main__":
    unittest.main()
