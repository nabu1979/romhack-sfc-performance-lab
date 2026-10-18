"""Owner-source static checks for the positive-CE stage-successor fix."""
import hashlib
import json
import os
from pathlib import Path
import unittest

from build_coldboot_resident import build

ROOT = Path(__file__).resolve().parents[1]
LOW = [0xBFC4, 0xBFC7, 0xBFCA, 0xBFD0, 0xBFD3, 0xBFD6, 0xBFD9, 0xBFDF, 0xC003]
CALLS = [0xBFC0, 0xBFE6, 0xBFFD]


def offset(pc):
    return (pc >> 16) * 0x8000 + (pc & 0x7FFF)


class TransitionRelocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        def read(name):
            return json.loads((ROOT / 'source' / name).read_text())
        cls.review = read('transition-reviewed-sites.json')
        cls.expanded = read('coldboot-expanded-sites.json')
        path = os.getenv('SFC_OWNER_SOURCE')
        cls.source = Path(path).read_bytes() if path else None
        if cls.source is not None:
            cls.rom, _ = build(cls.source, read('stage6-resident-sites.json'),
                               cls.expanded, read('coldboot-low-long-sites.json'))

    def require_source(self):
        if self.source is None:
            self.skipTest('Matching private source required via SFC_OWNER_SOURCE')

    def test_review_has_exact_typed_scope(self):
        self.assertEqual(self.review['low_absolute'], LOW)
        self.assertEqual(self.review['long_control'], CALLS)
        self.assertEqual(self.review['long_wram'], [])
        self.assertEqual(self.review['indirect_jump'], [])
        self.assertEqual(len(self.review['review']['sites']), 12)

    def test_release_inventory_contains_all_twelve_sites(self):
        for kind in ['low_absolute', 'long_control']:
            for pc in self.review[kind]:
                with self.subTest(kind=kind, pc=f'{pc:06X}'):
                    self.assertIn(pc, self.expanded[kind])

    def test_expected_source_and_all_twelve_replacements(self):
        self.require_source()
        self.assertEqual(hashlib.sha256(self.source).hexdigest(),
                         self.review['review']['source_sha256'])
        for row in self.review['review']['sites']:
            pc = row['pc']
            at = offset(pc)
            expected = bytes.fromhex(row['expected_hex'])
            replacement = bytes.fromhex(row['replacement_hex'])
            with self.subTest(pc=row['pc_hex']):
                self.assertEqual(self.source[at:at + len(expected)], expected)
                for base in [0x100000, 0x200000]:
                    want = expected if row['kind'] == 'long_control' and base == 0x100000 else replacement
                    self.assertEqual(self.rom[base + at:base + at + len(want)], want)

    def test_successor_table_and_rom_reads_unchanged(self):
        self.require_source()
        start, end = offset(0x01A1A0), offset(0x01A1BE)
        table = self.source[start:end]
        self.assertEqual([int.from_bytes(table[i:i+2], 'little') for i in range(0,20,2)],
                         [1,2,3,5,7,6,4,8,9,0])
        for base in [0, 0x100000, 0x200000]:
            self.assertEqual(self.rom[base + start:base + end], table)
        for pc in [0xBFBB, 0xBF81, 0xBF96, 0xBFA3, 0xBFA8, 0xBFAD,
                   0xE78E, 0xE794, 0xE79A, 0xE7A1, 0xF75D]:
            at = offset(pc)
            for base in [0x100000, 0x200000]:
                with self.subTest(pc=f'{pc:06X}', base=base):
                    self.assertEqual(self.rom[base + at:base + at + 3], self.source[at:at + 3])


if __name__ == '__main__':
    unittest.main()
