# SPDX-License-Identifier: GPL-3.0-only
import csv,json,subprocess,sys,tempfile,unittest
from pathlib import Path
class AccessTests(unittest.TestCase):
 def run_case(self,region,d,address,boot=False,mode="absolute",arg="0"):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'audit.tsv';row=dict(region=region,pc='8800' if region!='4' else '208800',d=d,dbr='1',mode=mode,arg=arg,effective=address+',')
   with p.open('w') as f:
    w=csv.DictWriter(f,fieldnames=list(row),delimiter='\t');w.writeheader();w.writerow(row)
   r=subprocess.run([sys.executable,str(Path(__file__).with_name('check_coldboot_accesses.py')),str(p)]+(['--allow-original-startup'] if boot else []),capture_output=True,text=True)
   return r.returncode,json.loads(r.stdout)
 def test_allowed_contexts(self):
  for args in [('0','0','10',True),('2','6000','6010',False),('4','6000','2250',False),('2','6000','401234',False)]:
   with self.subTest(args=args):self.assertEqual(self.run_case(*args)[0],0)
  self.assertEqual(self.run_case('0','0','10',True)[1]['original_startup_contexts_exempted'],1)
 def test_resident_original_wram_moves_rejected(self):
  for operand in ["17e","7f40","7e7f"]:
   self.assertEqual(self.run_case("4","6000","",False,"move",operand)[0],1)
  for operand in ["140","4140"]:
   self.assertEqual(self.run_case("4","6000","",False,"move",operand)[0],0)
  self.assertEqual(self.run_case("0","0","",True,"move","17e")[0],0)
 def test_wrong_contexts_fail_closed(self):
  for args in [('0','0','10',False),('2','0','10',True),('4','0','10',True),('4','6000','2100',False),('2','6000','7e1234',False)]:
   with self.subTest(args=args):self.assertEqual(self.run_case(*args)[0],1)
 def test_disabled_audit_is_not_a_pass(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'case.audit.tsv';p.write_text('region\tpc\td\tdbr\tmode\targ\teffective\n')
   for mode in ['fast_guarded','observer_off']:
    p.with_name('case.inputs.json').write_text(json.dumps({mode:True}))
    r=subprocess.run([sys.executable,str(Path(__file__).with_name('check_coldboot_accesses.py')),str(p)],capture_output=True,text=True)
    self.assertEqual(r.returncode,1);self.assertFalse(json.loads(r.stdout)['passed'])
if __name__=='__main__':unittest.main()


