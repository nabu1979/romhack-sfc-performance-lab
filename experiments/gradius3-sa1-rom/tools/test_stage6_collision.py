#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import os,unittest,hashlib,struct
from pathlib import Path
from build_rom import build
from build_stage6_collision import build_stage6,patch,INTERNAL_CALLS
class Stage6Collision(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  source=os.getenv('SFC_OWNER_ROM')
  if not source:raise unittest.SkipTest('SFC_OWNER_ROM must name the approved source ROM')
  cls.source=Path(source).read_bytes();cls.base,_=build(cls.source);cls.rom,cls.meta=build_stage6(cls.source)
 def test_reproducible(self):
  self.assertEqual(hashlib.sha256(self.rom).hexdigest(),'913b25be957538689b15475168f68f7547d3a80fce5d02aaec2aa9c504afeaf5')
  self.assertEqual(self.rom,build_stage6(self.source)[0])
 def test_bounds_and_checksum(self):
  self.assertEqual(len(self.rom),0x100000)
  comp,check=struct.unpack('<HH',self.rom[0x7fdc:0x7fe0]);self.assertEqual(comp^check,65535);self.assertEqual(sum(self.rom)&65535,check)
 def test_only_expected_regions_changed(self):
  changed={i for i,(a,b) in enumerate(zip(self.base,self.rom)) if a!=b}
  allowed=set(range(0x3c8a,0x3c8d))|set(range(0x7fdc,0x7fe0))|set(range(0x82200,0x8222e))|set(range(0x86a7a,0x86eb1))
  self.assertTrue(changed<=allowed)
 def test_clone_identical_except_internal_call_banks(self):
  clone=self.rom[0x86a7a:0x86eb1];original=self.base[0x6a7a:0x6eb1]
  self.assertEqual([i for i,(a,b) in enumerate(zip(original,clone)) if a!=b],sorted(site-0xea7a+3 for site in INTERNAL_CALLS))
  for site,target in INTERNAL_CALLS.items():self.assertEqual(clone[site-0xea7a:site-0xea7a+4],bytes([0x22])+((0x900000|target).to_bytes(3,'little')))
 def test_stage_guard_and_fallback(self):
  wrapper=self.rom[0x82200:0x8222e]
  self.assertEqual(wrapper[:11],bytes.fromhex('08c22048a586c90600d01d'))
  self.assertEqual(wrapper[-6:],bytes.fromhex('68285c7aea00'))
  self.assertIn(bytes.fromhex('227aea90'),wrapper)
 def test_refuses_wrong_baseline(self):
  bad=bytearray(self.base);bad[0]^=1
  with self.assertRaises(AssertionError):patch(bad)
  with self.assertRaises(AssertionError):patch(self.base+b'\xff')
if __name__=='__main__':unittest.main()

