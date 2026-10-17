# SPDX-License-Identifier: GPL-3.0-only
import unittest
from build_patch import build, checksum
class PatchTest(unittest.TestCase):
    def test_wrong_revision_rejected(self):
        for n in [0,0x100000,0x100200]:
            with self.assertRaises(ValueError):build(bytes(n))
    def test_checksum(self):
        r=bytearray(0x100000);checksum(r)
        c=int.from_bytes(r[0x7fde:0x7fe0],'little')
        self.assertEqual(sum(r)&65535,c)
        self.assertEqual(c^int.from_bytes(r[0x7fdc:0x7fde],'little'),65535)
    def test_checksum_idempotent(self):
        r=bytearray(0x100000);checksum(r);before=bytes(r);checksum(r)
        self.assertEqual(before,r)
if __name__=='__main__':unittest.main()


