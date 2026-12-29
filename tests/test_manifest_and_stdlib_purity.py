import ast
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
STDLIB = set(getattr(sys, "stdlib_module_names", ()))
# local repo modules/packages are allowed (no third-party deps policy)
LOCAL_PKGS = {"wildcards", "Health", "scripts", "src", "keystone_audit", "keystone_vault"}


def _local_names() -> set[str]:
    names = set(LOCAL_PKGS)
    for p in REPO_ROOT.iterdir():
        if p.name.startswith('.'):
            continue
        if p.is_dir() and (p / '__init__.py').exists():
            names.add(p.name)
        if p.is_file() and p.suffix == '.py':
            names.add(p.stem)
    for sub in ('scripts', 'Health/src', 'Health'):
        d = REPO_ROOT / sub
        if d.is_dir():
            for p in d.glob('*.py'):
                names.add(p.stem)
    return names


class TestStdlibPurityAndManifest(unittest.TestCase):
    def test_core_engine_stdlib_or_local_only(self) -> None:
        """Core engine packages must remain stdlib-only (no third-party deps)."""
        allowed = STDLIB | _local_names()
        scan_dirs = [REPO_ROOT / "wildcards", REPO_ROOT / "Health" / "src"]
        checked = 0
        for scan_dir in scan_dirs:
            if not scan_dir.is_dir():
                continue
            for py in sorted(scan_dir.rglob("*.py")):
                if "__pycache__" in py.parts:
                    continue
                tree = ast.parse(py.read_text(encoding="utf-8"), filename=str(py))
                checked += 1
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            top = alias.name.split(".")[0]
                            self.assertIn(top, allowed | {py.stem}, f"{py.relative_to(REPO_ROOT)}: non-stdlib import {top}")
                    elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                        top = node.module.split(".")[0]
                        self.assertIn(top, allowed, f"{py.relative_to(REPO_ROOT)}: non-stdlib from-import {top}")
        self.assertGreater(checked, 0, "no core engine files scanned")

    def test_manifest_exists_and_sorted(self) -> None:
        manifest = REPO_ROOT / "MANIFEST.sha256"
        if not manifest.is_file():
            self.skipTest("MANIFEST.sha256 not generated yet")
        entries = [
            line.split("  ", 1)[1]
            for line in manifest.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#") and "  " in line
        ]
        self.assertEqual(entries, sorted(entries), "MANIFEST.sha256 is not LC_ALL=C sorted")


if __name__ == "__main__":
    unittest.main()
