import os, subprocess, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts' / 'make_release_checkpoint.sh'

class TestMakeReleaseCheckpoint(unittest.TestCase):
    def test_creates_bundle_and_sidecar(self):
        out = ROOT / '.tmp_test_checkpoint' / 't.bundle'
        side = Path(str(out) + '.sha256')
        try:
            if out.exists(): out.unlink()
            if side.exists(): side.unlink()
            out.parent.mkdir(exist_ok=True)
            p=subprocess.run(['sh',str(SCRIPT),str(out)],capture_output=True,text=True,cwd=ROOT)
            self.assertEqual(p.returncode,0,p.stdout+p.stderr)
            self.assertTrue(out.exists())
            self.assertTrue(side.exists())
            self.assertIn('sha256=', p.stdout)
        finally:
            if out.exists(): out.unlink()
            if side.exists(): side.unlink()
            try: out.parent.rmdir()
            except Exception: pass

if __name__ == '__main__':
    unittest.main()
