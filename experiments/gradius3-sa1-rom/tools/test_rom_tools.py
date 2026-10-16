# SPDX-License-Identifier: GPL-3.0-only
import hashlib,os,struct,unittest
from pathlib import Path
from build_rom import build,ROM_SHA
from audit_oam_graph import audit_rom,audit_block,audit_transform
from bps_patch import create,apply,number
class BpsTests(unittest.TestCase):
 def test_synthetic_roundtrip(self):
  source=bytes(range(256))*4;target=source[:7]+b'new!'+source[11:]+bytes([255])*500+source[12:50]
  patch,_=create(source,target,copies=[(12,len(target)-38,38)]);self.assertEqual(apply(source,patch),target)
 def test_wrong_input_rejected(self):
  p,_=create(b'abc',b'abcdef')
  with self.assertRaises(AssertionError):apply(b'abd',p)
 def test_corrupted_patch_rejected(self):
  p,_=create(b'abc',b'abcdef');p=bytearray(p);p[8]^=1
  with self.assertRaises(AssertionError):apply(b'abc',p)
 def test_empty_roundtrip(self):
  p,_=create(b'',b'');self.assertEqual(apply(b'',p),b'')
@unittest.skipUnless(os.getenv('SFC_SOURCE_ROM'),'requires owner-provided verified ROM')
class RomTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.source=Path(os.environ['SFC_SOURCE_ROM']).read_bytes()
 def test_complete_graph_and_transform(self):
  r,m=build(self.source);a=audit_transform(self.source,r);self.assertEqual(a['instruction_sites'],314);self.assertEqual(a['modified_block_bytes'],28)
 def test_determinism_header_and_unchanged_source(self):
  a,_=build(self.source);b,_=build(self.source);self.assertEqual(a,b);self.assertEqual(hashlib.sha256(self.source).hexdigest(),ROM_SHA);self.assertEqual(a[0x7fd5:0x7fd9],bytes([0x23,0x34,0x0a,7]));c,k=struct.unpack('<HH',a[0x7fdc:0x7fe0]);self.assertEqual(c^k,65535);self.assertEqual(sum(a)&65535,k)
 def test_graph_rejects_corrupt_internal_call(self):
  b=bytearray(self.source[0xef1:0x1197]);b[0x23:0x26]=b'\0\0\0'
  with self.assertRaises(AssertionError):audit_block(b)
 def test_graph_rejects_wrong_width(self):
  b=bytearray(self.source[0xef1:0x1197]);b[0xf]=0x30
  with self.assertRaises(AssertionError):audit_block(b)
 def test_unreviewed_transform_rejected(self):
  b,_=build(self.source);b[0x81004]^=1
  with self.assertRaises(AssertionError):audit_transform(self.source,b)
 def test_patch_roundtrip(self):
  target,_=build(self.source);p,s=create(self.source,target,copies=[(0xef1,0x81000,678)]);self.assertEqual(apply(self.source,p),target);self.assertEqual(s['source_copy_bytes'],650)
 def test_unknown_source_rejected(self):
  b=bytearray(self.source);b[9000]^=1
  with self.assertRaises(AssertionError):build(b)
if __name__=='__main__':unittest.main()

