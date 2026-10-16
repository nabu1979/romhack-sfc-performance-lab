#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import json,unittest
from pathlib import Path
from build_stage6_resident import build
class ResidentTests(unittest.TestCase):
 def test_reject_wrong_rom(self):
  with self.assertRaises(AssertionError):build(bytes(0x80000),{})
 def test_reject_wrong_extent(self):
  with self.assertRaises(AssertionError):build(b'',{})
 def test_inventory_unique_lorom_sites(self):
  obj=json.loads((Path(__file__).resolve().parents[1]/'source/stage6-resident-sites.json').read_text())
  for kind,count in [('low_absolute',136),('long_wram',34),('indirect_jump',15),('long_control',161)]:
   sites=obj[kind];self.assertEqual(len(sites),count);self.assertEqual(len(set(sites)),count)
   self.assertTrue(all(isinstance(x,int) and 0<=x<0x100000 and x&0xffff>=0x8000 for x in sites))
if __name__=='__main__':unittest.main()

