#!/usr/bin/env python3
"""Unit tests for check_mirror_preflight in the Termux POSIX repo gate script."""

from __future__ import annotations

import os
import pathlib
import shutil
import stat
import subprocess
import tempfile
import unittest

DEFAULT_GATE_SCRIPT = (
    pathlib.Path(__file__).resolve().parent.parent / "scripts" / "keystone_repo_gate.sh"
)


class TestCheckMirrorPreflight(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self._tmp.name)
        self.script_path = pathlib.Path(
            os.environ.get("KEYSTONE_GATE_SCRIPT", str(DEFAULT_GATE_SCRIPT))
        )
        if not self.script_path.is_file():
            self.skipTest(f"Gate script not found at {self.script_path}")

        self.bin_dir = self.root / "bin"
        self.bin_dir.mkdir(mode=0o700)

    def tearDown(self) -> None:
        # Restore permissions on any read-only test dirs so TemporaryDirectory cleanup succeeds.
        for path in sorted(self.root.rglob("*"), reverse=True):
            try:
                if not path.is_symlink() and path.is_dir():
                    os.chmod(path, 0o700)
            except OSError:
                pass
        self._tmp.cleanup()

    def _install_mock_mountpoint(self, *, exit_code: int) -> None:
        mock_mp = self.bin_dir / "mountpoint"
        mock_mp.write_text(
            f"#!/usr/bin/env sh
exit {exit_code}
",
            encoding="utf-8",
        )
        os.chmod(mock_mp, 0o700)

    def _run_preflight(
        self,
        mirror_path: str,
        require_writable: int,
        *,
        path_override: str | None = None,
        extra_env: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        harness = self.root / "run_preflight.sh"
        harness.write_text(
            "#!/usr/bin/env sh
"
            "set -eu
"
            "umask 077
"
            f'SCRIPT="{self.script_path}"
'
            # Extract only the function definition up to its closing brace to avoid main loop execution.
            "fn_body="$(awk '/^check_mirror_preflight\(\) \{/{flag=1} flag{print} /^\\}$/{if(flag){exit}}' "$SCRIPT")"
"
            'eval "$fn_body"
'
            'check_mirror_preflight "$1" "$2"
',
            encoding="utf-8",
        )
        os.chmod(harness, 0o700)

        env = os.environ.copy()
        env["LC_ALL"] = "C"
        env["PATH"] = path_override if path_override is not None else f"{self.bin_dir}:/usr/bin:/bin"
        if extra_env:
            env.update(extra_env)

        return subprocess.run(
            ["/usr/bin/env", "sh", str(harness), mirror_path, str(require_writable)],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )

    def test_empty_mirror_dir_passes(self) -> None:
        self._install_mock_mountpoint(exit_code=0)
        res = self._run_preflight("", 0)
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_rejects_symlinked_mirror_dir(self) -> None:
        real_target = self.root / "real_mirror"
        real_target.mkdir(mode=0o700)
        link_mirror = self.root / "mirror_link"
        os.symlink(real_target, link_mirror)
        self._install_mock_mountpoint(exit_code=0)

        res = self._run_preflight(str(link_mirror), 0)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("symlink", res.stderr.lower())

    def test_rejects_symlinked_ancestor(self) -> None:
        real_parent = self.root / "real_parent"
        real_parent.mkdir(mode=0o700)
        link_parent = self.root / "mnt_link"
        os.symlink(real_parent, link_parent)
        nested_mirror = link_parent / "keystone_bundles"
        self._install_mock_mountpoint(exit_code=0)

        res = self._run_preflight(str(nested_mirror), 0)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("ancestor", res.stderr.lower())

    def test_dry_run_warns_when_mountpoint_returns_nonzero(self) -> None:
        mirror_dir = self.root / "mount" / "keystone_bundles"
        mirror_dir.parent.mkdir(mode=0o700)
        self._install_mock_mountpoint(exit_code=1)

        res = self._run_preflight(str(mirror_dir), 0)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("WARN:", res.stderr)
        self.assertFalse(mirror_dir.exists())

    def test_proc_mounts_fallback_warns_when_mountpoint_absent(self) -> None:
        mirror_dir = self.root / "unmounted" / "keystone_bundles"
        mirror_dir.parent.mkdir(mode=0o700)
        # Restrict PATH to a directory without mountpoint so the /proc/mounts branch runs.
        minimal_bin = self.root / "minimal_bin"
        minimal_bin.mkdir(mode=0o700)
        for cmd in ("sh", "awk", "python3", "dirname", "mkdir", "chmod", "mktemp", "rm"):
            resolved = shutil.which(cmd)
            if resolved:
                os.symlink(resolved, minimal_bin / cmd)

        res = self._run_preflight(str(mirror_dir), 1, path_override=str(minimal_bin))
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertTrue(mirror_dir.is_dir())
        # Cleaned up the temporary write-probe file after testing writability.
        leftovers = [p for p in mirror_dir.iterdir() if p.name.startswith(".preflight_write.")]
        self.assertEqual(leftovers, [])

    def test_writable_check_creates_dir_and_cleans_probe(self) -> None:
        mirror_dir = self.root / "usb" / "keystone_bundles"
        mirror_dir.parent.mkdir(mode=0o700)
        self._install_mock_mountpoint(exit_code=0)

        res = self._run_preflight(str(mirror_dir), 1)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertTrue(mirror_dir.is_dir())
        mode = stat.S_IMODE(mirror_dir.stat().st_mode)
        self.assertEqual(mode, 0o700)
        self.assertEqual(list(mirror_dir.iterdir()), [])

    def test_writable_check_fails_on_read_only_dir_when_non_root(self) -> None:
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            self.skipTest("chmod 0500 is still writable by root")

        mirror_dir = self.root / "readonly_mirror"
        mirror_dir.mkdir(mode=0o500)
        self._install_mock_mountpoint(exit_code=0)

        res = self._run_preflight(str(mirror_dir), 1)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("not writable", res.stderr.lower())


if __name__ == "__main__":
    unittest.main()
