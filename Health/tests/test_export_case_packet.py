import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts' / 'export_case_packet.py'

class TestExportCasePacket(unittest.TestCase):
    def test_exports_html_and_md(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td)
            (td/'report.md').write_text('# Report\nHello')
            (td/'receipt.json').write_text(json.dumps({'status':'OK'}))
            out_html=td/'packet.html'; out_md=td/'packet.md'
            p=subprocess.run([sys.executable,str(SCRIPT),'--report',str(td/'report.md'),'--receipt',str(td/'receipt.json'),'--out-html',str(out_html),'--out-md',str(out_md)],capture_output=True,text=True)
            self.assertEqual(p.returncode,0,p.stdout+p.stderr)
            html=out_html.read_text()
            self.assertIn('Print / Save as PDF', html)
            self.assertIn('Keystone Case Packet', html)
            self.assertTrue(out_md.exists())

if __name__ == '__main__':
    unittest.main()
