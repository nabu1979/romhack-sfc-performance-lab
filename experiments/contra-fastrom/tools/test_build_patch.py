import hashlib,unittest
from pathlib import Path
from build_patch import build,SOURCE_SHA256,CALLS
class BuildTests(unittest.TestCase):
 def test_rejects_short(self):
  with self.assertRaises(ValueError):build(b'')
 def test_rejects_other_revision(self):
  with self.assertRaises(ValueError):build(bytes(0x100000))
 def test_private_source_if_present(self):
  p=Path(__file__).resolve().parents[1]/'private/original.sfc'
  if not p.exists():self.skipTest('Owner ROM not distributed')
  b=p.read_bytes();f=build(b);c=build(b,True)
  self.assertEqual(hashlib.sha256(b).hexdigest(),SOURCE_SHA256)
  self.assertEqual(len(f),len(b));self.assertEqual(sum(x!=y for x,y in zip(b,f)),44)
  self.assertEqual(f[0x691b:0x6b7f],b[0x691b:0x6b7f])
  self.assertEqual(f[0x6a63:0x6a67],bytes.fromhex('22bfea00'))
  for off,t in CALLS.items():self.assertEqual(f[off:off+4],bytes([0x22,t&255,t>>8,0x80]))
  allowed=set([0x7fd5,*range(0x7fdc,0x7fe0),*range(0x15,0x18),*range(0xb6,0xb9),*range(0x7f80,0x7f8d),*range(0x7f90,0x7f9d),*(i+3 for i in CALLS)])
  self.assertTrue(all(i in allowed for i,(x,y) in enumerate(zip(b,f)) if x!=y))
  self.assertEqual([i for i,(x,y) in enumerate(zip(f,c)) if x!=y],[0x7f85,0x7f95,0x7fdc,0x7fde])
  for v in [f,c]:
   checksum=int.from_bytes(v[0x7fde:0x7fe0],'little');self.assertEqual(checksum,sum(v)&65535);self.assertEqual(checksum^int.from_bytes(v[0x7fdc:0x7fde],'little'),65535)
  self.assertEqual(hashlib.sha256(f).hexdigest(),'d39cd7fa8a5f89f2f65a7b6adf7fcbede07549de2cf6399e0852cf80a1a531e0')
  self.assertEqual(hashlib.sha256(c).hexdigest(),'bf3e41e69434e0dfaf8df636da6aeb3289a7241d4ec75f5dd6060e2cd3261b35')
if __name__=='__main__':unittest.main()
