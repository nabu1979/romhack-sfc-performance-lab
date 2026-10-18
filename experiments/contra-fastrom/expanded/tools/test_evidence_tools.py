import hashlib,unittest
from materialize_inputs import decode
from package_v02 import make_ips,apply_ips
class EvidenceTests(unittest.TestCase):
 def test_controller_runs(self):
  raw=b'1 16384\n2 16384\n5 0\n';self.assertEqual(decode({'runs':[[1,3,16384],[5,6,0]],'sha256':hashlib.sha256(raw).hexdigest()}),raw)
 def test_fixture_rows(self):
  raw=b'0 2310 2 384 65535\n';self.assertEqual(decode({'rows':[[0,2310,2,384,65535]],'sha256':hashlib.sha256(raw).hexdigest()}),raw)
 def test_empty_input(self):self.assertEqual(decode({'runs':[],'sha256':hashlib.sha256(b'').hexdigest()}),b'')
 def test_corrupt_input_rejected(self):
  with self.assertRaises(ValueError):decode({'runs':[[1,3,4]],'sha256':'0'*64})
 def test_ips_roundtrip(self):
  a=bytes(range(256))*8;b=bytearray(a);b[7:21]=b'\xff'*14;b[700]=1;self.assertEqual(apply_ips(a,make_ips(a,b)),bytes(b))
 def test_ips_bad_header_rejected(self):
  with self.assertRaises(ValueError):apply_ips(b'abc',b'wrong')
 def test_ips_out_of_range_rejected(self):
  with self.assertRaises(ValueError):apply_ips(b'abc',b'PATCH\0\0\x03\0\x01ZEOF')
if __name__=='__main__':unittest.main()
