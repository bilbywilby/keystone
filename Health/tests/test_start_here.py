import os, subprocess, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts' / 'start_here.sh'
TMP = Path(os.environ.get('TMPDIR') or '/data/user/0/ai.antigem/files/usr/tmp/opencode')

class TestStartHere(unittest.TestCase):
    def test_start_here_creates_packet(self):
        out = TMP / 'keystone_start_here_test_out'
        if out.exists():
            import shutil; shutil.rmtree(out)
        env = os.environ.copy()
        env['KEYSTONE_OUT_DIR'] = str(out)
        env['TMPDIR'] = str(TMP)
        p = subprocess.run(['sh', str(SCRIPT), str(ROOT / 'Health/fixtures/claim_fixtures_nsa_oon.json')], capture_output=True, text=True, cwd=ROOT, env=env)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertTrue((out / 'case_packet.html').exists())
        self.assertTrue((out / 'report.md').exists())
        self.assertIn('Print / Save as PDF', (out / 'case_packet.html').read_text(encoding='utf-8'))

if __name__ == '__main__':
    unittest.main()
