import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts' / 'make_case_index.py'

class TestMakeCaseIndex(unittest.TestCase):
    def test_creates_index(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td)
            (td/'bill.txt').write_text('hi')
            r=subprocess.run([sys.executable,str(SCRIPT),'--case-dir',str(td)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            self.assertTrue((td/'INDEX.md').exists())
            self.assertIn('bill.txt', (td/'INDEX.md').read_text())

if __name__ == '__main__':
    unittest.main()
