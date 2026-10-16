#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import hashlib,json,os,unittest
from pathlib import Path
from build_coldboot_resident import build
ROOT=Path(__file__).resolve().parents[1]
def load(n):return json.loads((ROOT/'source'/n).read_text())
INV=load('stage6-resident-sites.json');EXP=load('coldboot-expanded-sites.json');LOW=load('coldboot-low-long-sites.json')
class ColdBootTests(unittest.TestCase):
 def test_wrong_source_is_rejected(self):
  with self.assertRaises(AssertionError):build(bytes(0x80000),INV,EXP,LOW)
 def test_inventory_is_sorted_unique(self):
  for values in list(EXP.values())+[LOW]:self.assertEqual(values,sorted(set(values)))
 def test_inventory_original_lorom_addresses(self):
  for values in list(EXP.values())+[LOW]:
   for pc in values:self.assertTrue(pc<0x100000 and pc&0x8000)
 @classmethod
 def setUpClass(cls):
  p=os.getenv('SFC_OWNER_SOURCE');cls.src=Path(p).read_bytes() if p else None
  if cls.src:
   cls.normal,cls.nr=build(cls.src,INV,EXP,LOW);cls.plant,cls.pr=build(cls.src,INV,EXP,LOW,True)
 def require_source(self):
  if not self.src:self.skipTest('Set SFC_OWNER_SOURCE to the privately held matching ROM')
 def test_output_size(self):
  self.require_source();self.assertEqual(len(self.normal),0x400000)
 def test_deterministic(self):
  self.require_source();self.assertEqual(build(self.src,INV,EXP,LOW)[0],self.normal)
 def test_variant_hashes(self):
  self.require_source();self.assertNotEqual(self.nr['sha256'],self.pr['sha256']);self.assertEqual(self.pr['sha256'],hashlib.sha256(self.plant).hexdigest())
 def test_reset_migration(self):
  self.require_source();self.assertEqual(self.normal[0x1c2:0x1c6],bytes([0x5c,0,0x88,0x10]))
 def test_runtime_gate(self):
  self.require_source();self.assertEqual(self.normal[0x10029e:0x1002a2],bytes([0x22,0,0x88,0x11]));self.assertEqual(self.normal[0x188800:0x188804],bytes([0x08,0xc2,0x30,0x48]))
 def test_header_checksum(self):
  self.require_source()
  for rom in [self.normal,self.plant]:
   inverse=int.from_bytes(rom[0x7fdc:0x7fde],'little');checksum=int.from_bytes(rom[0x7fde:0x7fe0],'little');self.assertEqual(inverse^checksum,65535);self.assertEqual(sum(rom)&65535,checksum);self.assertEqual(rom[0x7fd7],12)
 def test_no_source_mutation(self):
  self.require_source();self.assertEqual(hashlib.sha256(self.src).hexdigest(),'47ddf3204dc99421f6029eaaed4eaa1a6660b5ddf2f07a5c2cd5879c70ca9043')
if __name__=='__main__':unittest.main()

