"""ROM-free guard tests plus optional owner-ROM structural/reproducibility checks."""
import hashlib,importlib.util,os,unittest
from pathlib import Path
from build_revision import build
class RevisionTests(unittest.TestCase):
 def synthetic(self):
  r=bytearray(b'\xff'*0x100000);r[0x21024:0x21029]=bytes.fromhex('a90b008546');r[0x2864:0x2867]=bytes.fromhex('ad8a1f');r[0xebe98:0xebe9c]=bytes.fromhex('22a89000');return bytes(r)
 def test_guard_each_original_instruction(self):
  for off in [0x2864,0x21024,0xebe98]:
   r=bytearray(self.synthetic());r[off]^=1
   with self.assertRaises(ValueError):build(bytes(r),lambda b,c:b)
 def test_guard_free_space(self):
  for off in [0x7f6d,0x7fa0,0x7fb3]:
   r=bytearray(self.synthetic());r[off]=0
   with self.assertRaises(ValueError):build(bytes(r),lambda b,c:b)
 def test_byte_io_and_nonoverlap(self):
  s=self.synthetic();f=build(s,lambda b,c:b);c=build(s,lambda b,c:b,True)
  self.assertEqual(f[0x7fa0:0x7fb3],bytes.fromhex('a90b008546e220a9008f0d4200c220a90b006b'))
  self.assertEqual(f[0x7f6d:0x7f7b],bytes.fromhex('08e220a9018f0d420028ad8a1f60'))
  self.assertEqual(f[0x7f80:0x7fa0],s[0x7f80:0x7fa0]);self.assertEqual(f[0x7fbe:0x7fdc],s[0x7fbe:0x7fdc]);self.assertEqual(f[0x7fb3:0x7fbe],bytes.fromhex('08e2209c0d42285ca89000'));self.assertEqual(f[0xebe98:0xebe9c],bytes.fromhex('22b3ff00'))
  self.assertEqual(c[0x7f71],0);self.assertEqual(f[0x7f71],1)
  for r in [f,c]:self.assertEqual(sum(r)&65535,int.from_bytes(r[0x7fde:0x7fe0],'little'))
 def test_actual_owner_source_optional(self):
  source=os.environ.get('CONTRA_SOURCE_ROM');builder=os.environ.get('CONTRA_BASE_BUILDER')
  if not source or not builder:self.skipTest('Owner ROM is not distributed')
  spec=importlib.util.spec_from_file_location('base',builder);base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
  s=Path(source).read_bytes();before=hashlib.sha256(s).hexdigest();f=build(s,base.build);c=build(s,base.build,True)
  self.assertEqual(before,base.SOURCE_SHA256);self.assertEqual(hashlib.sha256(f).hexdigest(),'21f82f897bfbd977ee51ccc5b1d657dd892c41c181a1849b1882aa49bc469617');self.assertEqual(hashlib.sha256(c).hexdigest(),'68d93d157ad73846f67fb7a13f3b5c5aaacaa0b0d46a684c8fabda52d89a5f3a')
  self.assertEqual(f[0xdbe:0xdc2],s[0xdbe:0xdc2]);self.assertEqual(f[0x691b:0x6b7f],s[0x691b:0x6b7f]);self.assertEqual(Path(source).read_bytes(),s)
  allowed=set(range(0x2864,0x2867))|set(range(0x21024,0x21029))|set(range(0x7f6d,0x7f7b))|set(range(0x7fa0,0x7fbe))|set(range(0xebe98,0xebe9c))|set(range(0x7fdc,0x7fe0));v=base.build(s)
  self.assertTrue(all(i in allowed for i,(x,y) in enumerate(zip(v,f)) if x!=y))
if __name__=='__main__':unittest.main()
