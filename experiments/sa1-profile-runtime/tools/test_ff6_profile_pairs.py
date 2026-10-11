# SPDX-License-Identifier: GPL-3.0-only
import copy,json,unittest
from pathlib import Path
from run_ff6_palette_pairs import PAIRS,specialize
class FF6PointerProfiles(unittest.TestCase):
 def setUp(self):self.base=json.loads((Path(__file__).resolve().parents[1]/'profiles/ff6-jp-title-palette-captured.json').read_text())
 def test_base_immutable(self):
  old=copy.deepcopy(self.base)
  for pair in PAIRS:specialize(self.base,pair)
  self.assertEqual(self.base,old)
 def test_exact_five_pairs(self):
  self.assertEqual(len(PAIRS),5)
  for pair in PAIRS:
   p=specialize(self.base,pair);j=p['isolated_job_contract']
   for f,value in zip(j['worker_input_fixups'],pair):self.assertEqual(f['source_value'],value);self.assertIn({'kind':'word-equals','offset':f['source_wram_offset'],'value':value},j['guards'])
 def test_copyback_owned_destination_only(self):
  for pair in PAIRS:
   p=specialize(self.base,pair);out=p['transfers']['outputs'];self.assertEqual({(t['wram_offset'],t['bytes']) for t in out},{(0xe7,10),(pair[0],32)})
 def test_unrelated_contracts_unchanged(self):
  for pair in PAIRS:
   p=specialize(self.base,pair)
   for key in ['kernel','source','abi','layout','fixture_allocation','isolation','integration_status']:self.assertEqual(p[key],self.base[key])
if __name__=='__main__':unittest.main()
