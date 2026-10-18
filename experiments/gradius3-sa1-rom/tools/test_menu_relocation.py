#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Static menu relocation regression tests; no emulator or runtime claims."""
import copy
import hashlib
import json
import os
from pathlib import Path
import unittest
from build_coldboot_resident import build

ROOT = Path(__file__).resolve().parents[1]
def load(name):
    return json.loads((ROOT / 'source' / name).read_text())
def off(pc):
    return (pc >> 16) * 0x8000 + (pc & 0x7fff)
REVIEW = load('menu-reviewed-sites.json')

def verify_source(source):
    for site in REVIEW['review']['expected_sites']:
        expected = bytes.fromhex(site['expected_hex'])
        at = off(site['pc'])
        if source[at:at + len(expected)] != expected:
            raise AssertionError(f"Source instruction mismatch at {site['pc']:06X}")

def verify_candidate(rom):
    for site in REVIEW['review']['expected_sites']:
        original = bytes.fromhex(site['expected_hex'])
        replacement = bytes.fromhex(site['replacement_hex'])
        for base in (0x100000, 0x200000):
            expected = original if base == 0x100000 and site['kind'] == 'long_control' else replacement
            at = base + off(site['pc'])
            if rom[at:at + len(expected)] != expected:
                raise AssertionError(f"Relocation mismatch at {site['pc']:06X}, base {base:06X}")

class MenuRelocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = os.getenv('SFC_OWNER_SOURCE')
        cls.source = Path(path).read_bytes() if path else None
        cls.inventory = load('stage6-resident-sites.json')
        cls.expanded = load('coldboot-expanded-sites.json')
        cls.low = load('coldboot-low-long-sites.json')
        if cls.source is not None:
            cls.rom, _ = build(cls.source, cls.inventory, cls.expanded, cls.low)

    def require_source(self):
        if self.source is None:
            self.skipTest('Set SFC_OWNER_SOURCE to the private matching source ROM')

    def test_review_is_typed_unique_and_complete(self):
        sites = REVIEW['review']['expected_sites']
        self.assertEqual(len(sites), 106)
        self.assertEqual(len({s['pc'] for s in sites}), len(sites))
        for kind in ('low_absolute', 'long_wram', 'indirect_jump', 'long_control'):
            self.assertEqual(REVIEW[kind], sorted(set(REVIEW[kind])))
            self.assertEqual(REVIEW[kind], sorted(s['pc'] for s in sites if s['kind'] == kind))
            self.assertTrue(set(REVIEW[kind]) <= set(self.inventory[kind]) | set(self.expanded.get(kind, [])))
        for site in sites:
            b = bytes.fromhex(site['expected_hex'])
            self.assertEqual(b[0], site['opcode'])
            operand = int.from_bytes(b[1:], 'little')
            self.assertEqual(operand, site['operand'])
            delta = 0x200000 if site['kind'] == 'long_control' else 0x6000
            self.assertEqual(bytes.fromhex(site['replacement_hex']), b[:1] + (operand + delta).to_bytes(len(b)-1, 'little'))

    def test_all_review_source_instructions(self):
        self.require_source()
        self.assertEqual(hashlib.sha256(self.source).hexdigest(), REVIEW['review']['source_sha256'])
        verify_source(self.source)

    def test_all_review_candidate_instructions(self):
        self.require_source()
        verify_candidate(self.rom)

    def test_corrupted_source_instruction_is_rejected(self):
        self.require_source()
        broken = bytearray(self.source)
        broken[off(0xc606) + 1] ^= 1
        with self.assertRaisesRegex(AssertionError, '00C606'):
            verify_source(broken)

    def test_missing_inventory_site_is_detected(self):
        self.require_source()
        inventory = copy.deepcopy(self.inventory)
        expanded = copy.deepcopy(self.expanded)
        for item in (inventory, expanded):
            item['indirect_jump'] = [pc for pc in item['indirect_jump'] if pc != 0xc606]
        broken, _ = build(self.source, inventory, expanded, self.low)
        with self.assertRaisesRegex(AssertionError, '00C606'):
            verify_candidate(broken)

    def test_rom_tables_are_preserved(self):
        self.require_source()
        for start, end in ((0xc21c, 0xc222), (0xc364, 0xc36a), (0xc415, 0xc41f), (0xc609, 0xc60f), (0x01a2a3, 0x01a3f3)):
            for base in (0x100000, 0x200000):
                self.assertEqual(self.rom[base+off(start):base+off(end)], self.source[off(start):off(end)])
        # Indexed descriptor operands must stay ROM, including text readers.
        for pc in (0xc424, 0xc43b, 0xc492, 0xc4a5, 0xc646, 0xc665, 0xc742, 0xc768, 0xc7a1, 0xc7af, 0xc859, 0x96d7, 0x96ec):
            for base in (0x100000, 0x200000):
                self.assertEqual(self.rom[base+off(pc):base+off(pc)+3], self.source[off(pc):off(pc)+3], hex(pc))

    def test_logical_object_and_text_arguments_preserved(self):
        self.require_source()
        # Logical object offsets and ROM pointers are deliberately not +6000.
        for pc in (0xc36f, 0xc37b, 0xc476, 0xc5ef, 0xc5f2, 0xc6ef, 0xc795, 0xc7be, 0xc258, 0xc789, 0x9d6b):
            for base in (0x100000, 0x200000):
                self.assertEqual(self.rom[base+off(pc):base+off(pc)+3], self.source[off(pc):off(pc)+3], hex(pc))

    def test_existing_menu_ram_constructors_preserved(self):
        self.require_source()
        for pc, original, expected in ((0x9995, 'a0 00 1f', 'a0 00 7f'), (0x9946, 'a0 00 1f', 'a0 00 7f'), (0xc8fd, 'a9 7e 00', 'a9 40 00'), (0x9ddf, '54 7e 04', '54 40 04'), (0xc24f, '54 00 00', '54 40 40'), (0xc243, '8f 00 15 00', '8f 00 15 40')):
            b = bytes.fromhex(original)
            self.assertEqual(self.source[off(pc):off(pc)+len(b)], b)
            for base in (0x100000, 0x200000):
                self.assertEqual(self.rom[base+off(pc):base+off(pc)+len(b)], bytes.fromhex(expected), hex(pc))

if __name__ == '__main__':
    unittest.main()
