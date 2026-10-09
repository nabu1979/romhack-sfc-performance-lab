# SPDX-License-Identifier: GPL-3.0-only
import unittest
from make_fixture import generate
class Fixtures(unittest.TestCase):
 def test_grid(self):
  for kind in ['mvn','dma','sa1','sa1dma']:
   for n in [1,16,64,256,544,576,1024]:
    a,m=generate(kind,n);self.assertEqual(len(a),32768);self.assertEqual(a[0x7ffc:0x7ffe],b'\x00\x80');self.assertLess(m['cpu_program_bytes'],1024)
 def test_empty_handshake(self):
  _,m=generate('sa1',0);self.assertEqual(m['n'],0)
 def test_unequal_dma(self):
  _,m=generate('dma',576);self.assertEqual(m['n_return'],544)
 def test_determinism(self):self.assertEqual(generate('sa1',576,'iram','bwram'),generate('sa1',576,'iram','bwram'))
 def test_bounds(self):
  for n in [0,1025]:
   with self.assertRaises(AssertionError):generate('mvn',n)
 def test_mvn_operand_order_db(self):
  rom,_=generate('mvn',16);self.assertIn(bytes([0x54,0,0x7e,0xe2,0x20,0x4b,0xab]),rom);self.assertIn(bytes([0x54,0x7e,0,0xe2,0x20,0x4b,0xab]),rom)
if __name__=='__main__':unittest.main()
