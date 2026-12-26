import json, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts' / 'check_tracked_path_allowlist.py'

class TestTrackedPathAllowlist(unittest.TestCase):
    def test_current_repo_passes(self):
        p = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        obj = json.loads(p.stdout)
        self.assertTrue(obj['ok'])
        self.assertEqual(obj['unexpected'], [])
        self.assertEqual(obj['denied'], [])

if __name__ == '__main__':
    unittest.main()
