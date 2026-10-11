# SPDX-License-Identifier: GPL-3.0-only
import unittest
from verify_cases import expected_return_pc,valid_return
class NativeReturn(unittest.TestCase):
 def setUp(self):
  self.raw=bytearray(0x20000);self.raw[0x101:0x104]=bytes([255,255,0x42]);self.r=[0,0,0,0x100,0,0,0,0]
 def test_rts_keeps_pbr_wrap(self):self.assertEqual(expected_return_pc(self.raw,self.r,2,0x7e1234),0x7e0000)
 def test_rtl_uses_saved_pbr(self):self.assertEqual(expected_return_pc(self.raw,self.r,3,0x7e1234),0x420000)
 def test_reject_wrong_pc_even_with_right_sp(self):
  e=self.r.copy();e[3]+=2;self.assertFalse(valid_return(dict(entry=self.r,exit=e,return_pc=0),self.raw,2,0x7e1234))
 def test_reject_wrong_sp_even_with_right_pc(self):
  e=self.r.copy();e[3]+=3;self.assertFalse(valid_return(dict(entry=self.r,exit=e,return_pc=0x7e0000),self.raw,2,0x7e1234))
 def test_good(self):
  e=self.r.copy();e[3]+=2;self.assertTrue(valid_return(dict(entry=self.r,exit=e,return_pc=0x7e0000),self.raw,2,0x7e1234))
 def test_non_low_ram_frame_rejected(self):
  self.r[3]=0x1ffe;self.assertRaises(ValueError,expected_return_pc,self.raw,self.r,3,0x7e1234)
if __name__=='__main__':unittest.main()
