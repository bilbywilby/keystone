import os, shutil, subprocess, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts' / 'start_here.sh'


def _tmp_base() -> Path:
    # Prefer explicit TMPDIR; fall back to system temp (portable across Termux/CI).
    env_tmp = os.environ.get('TMPDIR')
    if env_tmp:
        p = Path(env_tmp)
        if p.is_dir():
            return p
    return Path(tempfile.gettempdir())


class TestStartHere(unittest.TestCase):
    def test_start_here_creates_packet(self):
        base = _tmp_base()
        out = base / 'keystone_start_here_test_out'
        if out.exists():
            shutil.rmtree(out)
        env = os.environ.copy()
        env['KEYSTONE_OUT_DIR'] = str(out)
        env['TMPDIR'] = str(base)
        p = subprocess.run(
            ['sh', str(SCRIPT), str(ROOT / 'Health/fixtures/claim_fixtures_nsa_oon.json')],
            capture_output=True, text=True, cwd=ROOT, env=env,
        )
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertTrue((out / 'case_packet.html').exists())
        self.assertTrue((out / 'report.md').exists())
        self.assertIn('Print / Save as PDF', (out / 'case_packet.html').read_text(encoding='utf-8'))

if __name__ == '__main__':
    unittest.main()
