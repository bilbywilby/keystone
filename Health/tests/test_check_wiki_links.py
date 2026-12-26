import subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts' / 'check_wiki_links.py'

class TestCheckWikiLinks(unittest.TestCase):
    def test_wiki_links_ok(self):
        p = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn('"ok": true', p.stdout)

if __name__ == '__main__':
    unittest.main()
