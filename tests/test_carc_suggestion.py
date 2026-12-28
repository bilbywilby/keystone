import subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
LINTER=ROOT/'scripts/letter_linter.py'

class T(unittest.TestCase):
    def test_carc_code_emits_reference_suggestion(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'letter.md'
            p.write_text('The claim was denied. CARC CO-45 was listed.\n', encoding='utf-8')
            proc=subprocess.run([sys.executable,str(LINTER),'--file',str(p)],capture_output=True,text=True)
            self.assertEqual(proc.returncode,0)
            self.assertIn('CARC_REFERENCE_SUGGESTION', proc.stdout)
            self.assertIn('REF-EOB', proc.stdout)
if __name__=='__main__': unittest.main()
