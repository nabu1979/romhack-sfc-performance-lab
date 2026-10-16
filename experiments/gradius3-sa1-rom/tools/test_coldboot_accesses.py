# SPDX-License-Identifier: GPL-3.0-only
import csv,json,subprocess,sys,tempfile,unittest
from pathlib import Path
class AccessTests(unittest.TestCase):
 def run_case(self,region,d,address,boot=False):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'audit.tsv';row=dict(region=region,pc='8800' if region!='4' else '208800',d=d,dbr='1',mode='absolute',effective=address+',')
   with p.open('w') as f:
    w=csv.DictWriter(f,fieldnames=list(row),delimiter='\t');w.writeheader();w.writerow(row)
   r=subprocess.run([sys.executable,str(Path(__file__).with_name('check_coldboot_accesses.py')),str(p)]+(['--allow-original-startup'] if boot else []),capture_output=True,text=True)
   return r.returncode,json.loads(r.stdout)
 def test_allowed_contexts(self):
  for args in [('0','0','10',True),('2','6000','6010',False),('4','6000','2250',False),('2','6000','401234',False)]:
   with self.subTest(args=args):self.assertEqual(self.run_case(*args)[0],0)
  self.assertEqual(self.run_case('0','0','10',True)[1]['original_startup_contexts_exempted'],1)
 def test_wrong_contexts_fail_closed(self):
  for args in [('0','0','10',False),('2','0','10',True),('4','0','10',True),('4','6000','2100',False),('2','6000','7e1234',False)]:
   with self.subTest(args=args):self.assertEqual(self.run_case(*args)[0],1)
if __name__=='__main__':unittest.main()
