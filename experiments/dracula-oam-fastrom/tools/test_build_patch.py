import unittest,hashlib
from pathlib import Path
from build_patch import build,SOURCE_SHA256
class BuildTests(unittest.TestCase):
 def test_rejects_other_revision(self):
  with self.assertRaises(ValueError):build(bytes(0x100000))
 def test_rejects_short(self):
  with self.assertRaises(ValueError):build(b'')
 def test_private_source_if_present(self):
  p=Path(__file__).resolve().parents[1]/'private/original.sfc'
  if not p.exists():self.skipTest('Private source is not distributed')
  b=p.read_bytes();f=build(b);c=build(b,True)
  self.assertEqual(len(f),len(b));self.assertEqual(hashlib.sha256(b).hexdigest(),SOURCE_SHA256)
  self.assertEqual(sum(x!=y for x,y in zip(b,f)),25)
  self.assertEqual(f[0xd9f:0xf94],b[0xd9f:0xf94])
  self.assertEqual(int.from_bytes(f[0x7fde:0x7fe0],'little'),sum(f)&65535)
  self.assertEqual(hashlib.sha256(f).hexdigest(),'dca37ba8e803c6e0ece19712417fc9e24c09e8246f8a9fdc2995ca699a16c130')
  self.assertEqual(hashlib.sha256(c).hexdigest(),'b1c7eef8e810a4a4011854e3f83490056ac583029e5cb60f85599f77ed103c1e')
if __name__=='__main__':unittest.main()
